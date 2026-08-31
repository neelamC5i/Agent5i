"""
Reimagination pipeline nodes — all 5 node functions in a single module.

Nodes:
  - example_node: catalog retrieval from vector search + few-shot selection (no LLM)
  - reimagination_node: LLM call to transform AS-IS → TO-BE
  - auto_repair_node: deterministic edge/orphan/swimlane repair (no LLM)
  - prompt_rule_validator_node: fabricated-metric scrub + structural checks (no LLM)
  - layout_node: topological positioning + rationale LLM call
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import re
from collections import defaultdict
from typing import Any, Dict, List, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError

from planner.services.llm import ainvoke_llm, build_chat_llm
from planner.services.reimagination import repair_helpers as r
from planner.services.reimagination.graph import ReimaginationState
from planner.services.reimagination.graph_utils import topological_levels
from planner.services.reimagination.prompts import (
    EXAMPLE_AS_IS_PROCESS,
    EXAMPLE_REIMAGINED_PROCESS,
    EXAMPLE_REIMAGINED_PROCESS_CONDENSED,
    RESPONSE_AGENT_PROMPT,
    SYSTEM_PROMPT,
)
from planner.services.reimagination.size_policy import (
    LARGE_PROCESS_TARGET_NODE_RANGE,
    MAX_ASIS_NODES_FOR_PROMPT,
    get_min_expected_node_count,
)
from planner.services.reimagination.validators import scrub_draft, scrub_text
from planner.services.vector_store import get_search_client

logger = logging.getLogger(__name__)


# ===========================================================================
# Module-level tunables (ported from OLD core/config.py settings.REIMAGINATION_*)
# ===========================================================================

# OLD: settings.REIMAGINATION_MAX_CATALOG_QUERIES (default 12)
REIMAGINATION_MAX_CATALOG_QUERIES = 12
# OLD: settings.REIMAGINATION_MAX_TOKENS (default 8192)
REIMAGINATION_MAX_TOKENS = 8192


# ===========================================================================
# Example (Catalog) Node
# ===========================================================================

_CATALOG_DESC_MAX_CHARS = 500
_HTML_TAG_RE = re.compile(r"<[^>]+>")

# Group up to N AS-IS step descriptions per vector-search query. Larger
# groups reduce query count but produce noisier embeddings; 2 is the
# empirical sweet spot.
_MAX_STEPS_PER_QUERY = 2

# Number of catalog hits requested per vector query.
_CATALOG_K_PER_QUERY = 5

# Switch to the condensed few-shot example when the AS-IS process has at
# least this many step nodes.
_CONDENSED_EXAMPLE_THRESHOLD = 8


def _build_domain_summary(asis_process: Dict[str, Any]) -> str:
    """Build a one-sentence, process-specific domain summary from the AS-IS process."""
    name = asis_process.get("name", "business process")
    node_names = [
        n.get("name", "")
        for n in asis_process.get("nodes", [])
        if n.get("type") not in ("input", "output") and n.get("name")
    ]
    if not node_names:
        return name

    total = len(node_names)
    if total <= 6:
        sample_names = node_names
    else:
        indices = [0, 1, total // 2, total // 2 + 1, total - 2, total - 1]
        seen: set = set()
        sample_names = []
        for idx in indices:
            if idx not in seen and idx < total:
                seen.add(idx)
                sample_names.append(node_names[idx])

    sample = ", ".join(sample_names)
    return f"{name} covering steps such as: {sample}."


def _build_search_queries(asis_process: Dict[str, Any]) -> List[str]:
    """Build multiple focused catalog queries from the AS-IS process steps.

    Restores the OLD backend's multi-query strategy: instead of one giant
    concatenated query (which produces a noisy, unfocused embedding and poor
    recall), group step descriptions into small batches (_MAX_STEPS_PER_QUERY)
    so each query targets a coherent slice of the process. Capped at
    REIMAGINATION_MAX_CATALOG_QUERIES so a huge process can't fan out unbounded.
    """
    nodes = asis_process.get("nodes", [])
    step_descriptions: List[str] = []
    for node in nodes:
        if isinstance(node, dict):
            # Skip lifecycle nodes; they don't map to catalog agents/tools.
            if node.get("type") in ("input", "output"):
                continue
            desc = node.get("description") or node.get("name") or ""
            if desc:
                step_descriptions.append(desc[:200])

    if not step_descriptions:
        return ["business process automation"]

    queries: List[str] = []
    for i in range(0, len(step_descriptions), _MAX_STEPS_PER_QUERY):
        group = step_descriptions[i:i + _MAX_STEPS_PER_QUERY]
        queries.append(" ; ".join(group))
        if len(queries) >= REIMAGINATION_MAX_CATALOG_QUERIES:
            break
    return queries


async def example_node(state: ReimaginationState) -> Dict[str, Any]:
    """Retrieve catalog items from vector search + select few-shot examples."""
    domain = state.domain or "Supply Chain"
    asis_process = state.asis_process or {}

    nodes = asis_process.get("nodes", [])
    queries = _build_search_queries(asis_process)

    # Count of real (non-lifecycle) AS-IS steps drives the few-shot variant.
    real_step_count = len(
        [
            n
            for n in nodes
            if isinstance(n, dict) and n.get("type") not in ("input", "output")
        ]
    )

    def _select_examples() -> List[Dict[str, Any]]:
        use_condensed = real_step_count >= _CONDENSED_EXAMPLE_THRESHOLD
        reimagined_example = (
            EXAMPLE_REIMAGINED_PROCESS_CONDENSED if use_condensed
            else EXAMPLE_REIMAGINED_PROCESS
        )
        logger.info(
            "example_node: using %s few-shot example (AS-IS has %d steps, threshold=%d)",
            "condensed" if use_condensed else "full",
            real_step_count,
            _CONDENSED_EXAMPLE_THRESHOLD,
        )
        return [
            {
                "asis": EXAMPLE_AS_IS_PROCESS,
                "reimagined": reimagined_example,
            }
        ]

    try:
        search_client = get_search_client()

        agents = []
        tools = []
        seen_ids = set()
        # Run each focused query and merge results, deduping by catalog id
        # across all queries so an item hit by several queries appears once.
        for query in queries:
            results = search_client.vector_search(
                domain=domain, query_text=query, top_k=_CATALOG_K_PER_QUERY
            )
            for item in results:
                item_id = item.get("id", "")
                if item_id and item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                entry = {
                    "id": item_id,
                    "name": item.get("name", ""),
                    "description": (item.get("description", "") or "")[:500],
                }
                # Classify by the curated catalog's metadata type, not keyword
                # heuristics — mirrors backend/.../example_node.py:120. The live
                # index stores plural type values ("tools"/"agents"); normalise
                # so both singular and plural classify correctly.
                item_type = (item.get("type") or "").strip().lower().rstrip("s")
                if item_type == "tool":
                    tools.append(entry)
                else:
                    agents.append(entry)

        domain_summary = _build_domain_summary(asis_process)

        logger.info(
            "example_node: found %d agents, %d tools for domain '%s'",
            len(agents), len(tools), domain,
        )

        return {
            "available_agents": agents,
            "available_tools": tools,
            "examples": _select_examples(),
            "domain_summary": domain_summary,
            "catalog_failed": False,
        }

    except Exception:
        logger.exception("example_node: catalog retrieval failed")
        return {
            "available_agents": [],
            "available_tools": [],
            "examples": _select_examples(),
            "domain_summary": _build_domain_summary(asis_process)
            or f"{domain} domain (catalog unavailable).",
            "catalog_failed": True,
        }


# ===========================================================================
# Reimagination Node
# ===========================================================================

# ---------------------------------------------------------------------------
# Structured output schema (ported from OLD reimagination_node.DraftWorkflow)
# ---------------------------------------------------------------------------


class _Position(BaseModel):
    x: int
    y: int


class _Node(BaseModel):
    id: str
    name: str
    label: str
    description: str
    type: Literal["input", "output", "default", "decision", "parallel_gateway"]
    kind: Optional[Literal["event", "activity", "decision", "subprocess"]] = None
    swimlane: str
    decision_point: bool
    conditions: Optional[Dict[str, str]] = None
    position: _Position
    performed_task_from_asis: Optional[str] = Field(default=None)


class _Edge(BaseModel):
    id: str
    source: str
    target: str
    label: Optional[str] = None
    condition: Optional[str] = None


class DraftWorkflow(BaseModel):
    id: str
    name: str
    version: int = Field(..., ge=1)
    nodes: List[_Node]
    edges: List[_Edge]
    rationale: str = ""


# ---------------------------------------------------------------------------
# Large-AS-IS digest helpers (ported verbatim from OLD reimagination_node)
# ---------------------------------------------------------------------------

_DIGEST_DESC_TRUNCATE_LEN = 160
_PHASE_CHUNK_SIZE = 10
_MAX_REIMAGINATION_ATTEMPTS = 2


def _condense_asis(asis_process: Dict[str, Any]) -> Dict[str, Any]:
    """Small maps pass through unchanged; large maps become a complete digest."""
    nodes = asis_process.get("nodes", [])
    if len(nodes) <= MAX_ASIS_NODES_FOR_PROMPT:
        return asis_process

    logger.warning(
        "AS-IS process has %d nodes (max %d) — building complete digest",
        len(nodes), MAX_ASIS_NODES_FOR_PROMPT,
    )
    digest = _build_large_asis_digest(asis_process)
    logger.info(
        "Large AS-IS digest built: %d nodes, %d edges, %d phase summaries",
        digest["original_node_count"],
        digest["original_edge_count"],
        len(digest["phase_summaries"]),
    )
    return digest


def _node_label(node: Dict[str, Any]) -> str:
    return str(node.get("name") or node.get("label") or node.get("id") or "").strip()


def _truncate_text(value: Any, limit: int = _DIGEST_DESC_TRUNCATE_LEN) -> str:
    text = str(value or "").replace("\r\n", " ").replace("\n", " ").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "..."


def _string_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return [str(value)]


def _extract_systems_and_tools(nodes: List[Dict[str, Any]]) -> List[str]:
    values: List[str] = []
    keys = ("system", "systems", "tool", "tools", "application", "applications")
    for node in nodes:
        for key in keys:
            for item in _string_list(node.get(key)):
                if item and item not in values:
                    values.append(item)
        lane = str(node.get("swimlane") or "").strip()
        if lane.lower() in {"system", "systems", "tools"}:
            label = _node_label(node)
            if label and label not in values:
                values.append(label)
    return values


def _build_adjacency(
    edges: List[Dict[str, Any]],
) -> tuple[Dict[str, List[Dict[str, Any]]], Dict[str, List[Dict[str, Any]]]]:
    incoming: Dict[str, List[Dict[str, Any]]] = {}
    outgoing: Dict[str, List[Dict[str, Any]]] = {}
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        src = str(edge.get("source") or "")
        tgt = str(edge.get("target") or "")
        if src:
            outgoing.setdefault(src, []).append(edge)
        if tgt:
            incoming.setdefault(tgt, []).append(edge)
    return incoming, outgoing


def _compact_node(node: Dict[str, Any]) -> Dict[str, Any]:
    compact = {
        "id": str(node.get("id") or ""),
        "name": _node_label(node),
        "type": node.get("type") or "default",
        "swimlane": node.get("swimlane"),
    }
    desc = node.get("description")
    if desc:
        compact["description"] = _truncate_text(desc)
    return compact


def _compact_edge(edge: Dict[str, Any]) -> Dict[str, Any]:
    compact = {
        "source": str(edge.get("source") or ""),
        "target": str(edge.get("target") or ""),
    }
    label = edge.get("label")
    condition = edge.get("condition")
    if label:
        compact["label"] = str(label)
    if condition:
        compact["condition"] = str(condition)
    return compact


def _decision_nodes(
    nodes: List[Dict[str, Any]],
    outgoing: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    decisions: List[Dict[str, Any]] = []
    for node in nodes:
        nid = str(node.get("id") or "")
        ntype = str(node.get("type") or "").lower()
        if not (node.get("decision_point") or ntype == "decision"):
            continue
        branches = []
        for edge in outgoing.get(nid, []):
            branches.append({
                "target": edge.get("target"),
                "label": str(edge.get("condition") or edge.get("label") or ""),
            })
        decisions.append({
            "id": nid,
            "name": _node_label(node),
            "swimlane": node.get("swimlane"),
            "branches": branches,
        })
    return decisions


def _structural_notes(
    nodes: List[Dict[str, Any]],
    incoming: Dict[str, List[Dict[str, Any]]],
    outgoing: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, List[str]]:
    orphan_nodes: List[str] = []
    dead_end_nodes: List[str] = []
    for node in nodes:
        nid = str(node.get("id") or "")
        ntype = str(node.get("type") or "").lower()
        if not nid:
            continue
        if ntype not in {"start", "input"} and not incoming.get(nid):
            orphan_nodes.append(nid)
        if ntype not in {"end", "output"} and not outgoing.get(nid):
            dead_end_nodes.append(nid)
    return {
        "orphan_nodes_without_incoming": orphan_nodes,
        "dead_end_nodes_without_outgoing": dead_end_nodes,
    }


def _phase_summaries(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    summaries: List[Dict[str, Any]] = []
    for idx in range(0, len(nodes), _PHASE_CHUNK_SIZE):
        chunk = nodes[idx : idx + _PHASE_CHUNK_SIZE]
        names = [_node_label(n) for n in chunk if _node_label(n)]
        swimlanes = []
        for node in chunk:
            lane = node.get("swimlane")
            if lane and lane not in swimlanes:
                swimlanes.append(lane)
        summaries.append({
            "phase": len(summaries) + 1,
            "node_ids": [str(n.get("id")) for n in chunk if n.get("id")],
            "summary": " -> ".join(names[:6]),
            "swimlanes": swimlanes,
        })
    return summaries


def _build_large_asis_digest(asis_process: Dict[str, Any]) -> Dict[str, Any]:
    nodes = [
        n for n in (asis_process.get("nodes") or [])
        if isinstance(n, dict) and n.get("id")
    ]
    edges = [
        e for e in (asis_process.get("edges") or [])
        if isinstance(e, dict)
    ]
    incoming, outgoing = _build_adjacency(edges)

    start_nodes = [
        _compact_node(n)
        for n in nodes
        if str(n.get("type") or "").lower() in {"start", "input"}
    ]
    end_nodes = [
        _compact_node(n)
        for n in nodes
        if str(n.get("type") or "").lower() in {"end", "output"}
    ]
    swimlanes = []
    for node in nodes:
        lane = node.get("swimlane")
        if lane and lane not in swimlanes:
            swimlanes.append(lane)

    return {
        "id": asis_process.get("id"),
        "name": asis_process.get("name") or "Large AS-IS Process",
        "version": asis_process.get("version"),
        "is_summarized_large_process": True,
        "summary_strategy": "complete_deterministic_digest",
        "original_node_count": len(asis_process.get("nodes") or []),
        "original_edge_count": len(asis_process.get("edges") or []),
        "digest_guidance": (
            "This digest represents the complete AS-IS process. The compact "
            "node_index and edge_index include every extractable original "
            "node and edge; do not assume omitted long descriptions mean "
            "missing process steps."
        ),
        "swimlanes": swimlanes,
        "systems_and_tools": _extract_systems_and_tools(nodes),
        "start_nodes": start_nodes,
        "end_nodes": end_nodes,
        "decision_nodes": _decision_nodes(nodes, outgoing),
        "structural_notes": _structural_notes(nodes, incoming, outgoing),
        "phase_summaries": _phase_summaries(nodes),
        "node_index": [_compact_node(n) for n in nodes],
        "edge_index": [_compact_edge(e) for e in edges],
    }


def _build_create_messages(
    asis_process: Dict[str, Any],
    examples: List[Dict[str, Any]],
    available_agents: List[Dict[str, Any]],
    available_tools: List[Dict[str, Any]],
    domain_summary: str,
) -> List:
    """Build the CREATE-mode message list using the canonical SYSTEM_PROMPT."""
    example = examples[0] if examples else {}
    prompt_asis = _condense_asis(asis_process)
    system_template, payload_template = SYSTEM_PROMPT.split("## Few-shot example", 1)
    formatted_payload = ("## Few-shot example" + payload_template).format(
        example_asis=json.dumps(example.get("asis", {}), indent=2),
        example_reimagined=json.dumps(example.get("reimagined", {}), indent=2),
        asis_process=json.dumps(prompt_asis, indent=2),
        available_agents=(
            json.dumps(available_agents, separators=(",", ":"))
            if available_agents
            else "None available."
        ),
        available_tools=(
            json.dumps(available_tools, separators=(",", ":"))
            if available_tools
            else "None available."
        ),
    )
    guard = (
        "\n\nIMPORTANT: You MUST always produce a complete JSON workflow. "
        "Never ask clarifying questions or return an error message. "
        "Never return a top-level `error` JSON object. "
        "Never ask for `CONTINUE`, continuation, multiple replies, or "
        "resubmission; fit the complete workflow in one response. "
        "If the AS-IS input has is_summarized_large_process=true, treat its "
        "node_index and edge_index as the complete source of truth for the "
        "original process; do not treat compact descriptions as missing "
        "steps. "
        "If the process is large, produce a complete compact enhanced graph "
        f"with {LARGE_PROCESS_TARGET_NODE_RANGE} nodes. Consolidate related "
        "AS-IS phases where needed while preserving traceability through "
        "performed_task_from_asis."
    )
    system_content = system_template.strip() + guard
    if domain_summary:
        system_content += f"\n\nDomain context: {domain_summary}"
    return [
        SystemMessage(content=system_content),
        HumanMessage(content=formatted_payload),
    ]


def _with_compact_retry_instruction(
    messages: List,
    reason: str,
    asis_node_count: int,
    min_expected: int,
) -> List:
    instruction = (
        "COMPACT SINGLE-RESPONSE WORKFLOW ONLY.\n"
        f"Previous attempt issue: {reason}\n"
        f"The AS-IS process has {asis_node_count} nodes. Return one valid "
        f"DraftWorkflow JSON object with {LARGE_PROCESS_TARGET_NODE_RANGE} "
        f"nodes and at least {min_expected} nodes. Do not return an error "
        "object, do not ask for CONTINUE, and do not split the answer across "
        "messages. Consolidate related phases, keep a single output node, and "
        "use performed_task_from_asis to preserve traceability."
    )
    return [*messages, HumanMessage(content=instruction)]


# ---------------------------------------------------------------------------
# Single LLM invocation (structured-output primary + json_mode fallback)
# ---------------------------------------------------------------------------


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or ""))
            else:
                parts.append(str(item))
        return "\n".join(part for part in parts if part)
    return str(content or "")


def _parse_json_object(text: str) -> Optional[Dict[str, Any]]:
    raw = (text or "").strip()
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            parsed = json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            return None
    return parsed if isinstance(parsed, dict) else None


async def _invoke_json_fallback(messages: List) -> Optional[DraftWorkflow]:
    fallback_llm = build_chat_llm(
        node_name="reimagination.create",
        max_tokens=REIMAGINATION_MAX_TOKENS,
        timeout=180,
        temperature=1.0,
    )
    json_llm = fallback_llm.bind(response_format={"type": "json_object"})
    response = await ainvoke_llm(json_llm, messages, base_llm=fallback_llm)
    raw_content = _content_to_text(getattr(response, "content", response))
    parsed = _parse_json_object(raw_content)
    if not parsed:
        logger.warning("json_mode fallback returned non-JSON content")
        return None
    if parsed.get("error"):
        logger.warning(
            "json_mode fallback returned error message instead of workflow: %s",
            str(parsed.get("error"))[:300],
        )
        return None
    try:
        return DraftWorkflow.model_validate(parsed)
    except ValidationError as exc:
        logger.warning("json_mode fallback returned invalid workflow: %s", exc)
        return None


async def _invoke_llm(messages: List) -> Optional[DraftWorkflow]:
    """Run one LLM attempt: structured output first, json_mode fallback second."""
    base_llm = build_chat_llm(
        node_name="reimagination.create",
        max_tokens=REIMAGINATION_MAX_TOKENS,
        timeout=150,
        temperature=1.0,
    )
    structured_llm = base_llm.with_structured_output(
        DraftWorkflow, method="function_calling"
    )

    result: Optional[DraftWorkflow] = None

    try:
        parsed = await ainvoke_llm(structured_llm, messages, base_llm=base_llm)
        if parsed and len(getattr(parsed, "nodes", None) or []) > 0:
            result = parsed
            logger.info(
                "LLM returned %d nodes, %d edges",
                len(result.nodes),
                len(result.edges or []),
            )
    except (KeyError, ValueError, TypeError):
        logger.warning("Primary LLM call produced unparseable output", exc_info=True)
    except Exception as exc:
        logger.warning("LLM call failed; will attempt json_mode fallback: %s", exc)
        await asyncio.sleep(3)

    if result is None or not getattr(result, "nodes", None):
        logger.warning("Trying json_mode fallback")
        try:
            result = await _invoke_json_fallback(messages)
        except Exception:
            logger.exception("json_mode fallback also failed")

    return result


async def reimagination_node(state: ReimaginationState) -> Dict[str, Any]:
    """LLM call to reimagine the AS-IS process (CREATE mode, with retry)."""
    asis_process = state.asis_process or {}
    if not asis_process.get("nodes"):
        logger.warning("reimagination_node: empty AS-IS process")
        return {"draft": None, "error": "Empty AS-IS process"}

    examples = state.examples or []
    available_agents = state.available_agents or []
    available_tools = state.available_tools or []
    domain_summary = state.domain_summary or ""

    logger.info("reimagination_node: CREATE mode — generating reimagined workflow")
    try:
        messages = _build_create_messages(
            asis_process, examples, available_agents, available_tools, domain_summary
        )
    except Exception:
        logger.exception("Failed to build prompt messages — aborting reimagination")
        return {
            "draft": None,
            "error": "Failed to build prompt (possible non-serialisable data in asis_process)",
        }

    asis_node_count = len(asis_process.get("nodes", []))
    min_expected = get_min_expected_node_count(asis_node_count)

    result: Optional[DraftWorkflow] = None

    for attempt in range(1, _MAX_REIMAGINATION_ATTEMPTS + 1):
        logger.info("LLM invocation attempt %d/%d", attempt, _MAX_REIMAGINATION_ATTEMPTS)
        try:
            result = await _invoke_llm(messages)
        except Exception:
            logger.exception("reimagination_node: LLM call failed")
            return {"draft": None, "error": "Reimagination LLM call failed"}

        if result is None or not getattr(result, "nodes", None):
            logger.warning("Attempt %d returned empty result", attempt)
            if attempt < _MAX_REIMAGINATION_ATTEMPTS:
                messages = _with_compact_retry_instruction(
                    messages,
                    "the model did not return a valid workflow",
                    asis_node_count,
                    min_expected,
                )
            result = None
            await asyncio.sleep(2 ** (attempt - 1))
            continue

        node_count = len(result.nodes)
        if node_count >= min_expected:
            break

        logger.warning(
            "Attempt %d produced skeletal output (%d nodes vs %d AS-IS) — %s",
            attempt, node_count, asis_node_count,
            "retrying" if attempt < _MAX_REIMAGINATION_ATTEMPTS else "accepting",
        )
        if attempt < _MAX_REIMAGINATION_ATTEMPTS:
            messages = _with_compact_retry_instruction(
                messages,
                f"the workflow had only {node_count} nodes",
                asis_node_count,
                min_expected,
            )
            result = None
            await asyncio.sleep(2 ** (attempt - 1))

    if result is None or not getattr(result, "nodes", None):
        logger.warning("reimagination_node: LLM produced empty draft")
        return {"draft": None, "error": "LLM returned empty workflow"}

    draft = result.model_dump()
    logger.info(
        "reimagination_node: produced %d nodes, %d edges",
        len(draft.get("nodes", [])),
        len(draft.get("edges", [])),
    )
    return {"draft": draft}


# ===========================================================================
# Auto-Repair Node
# ===========================================================================


def _remove_dangling_edges(nodes: List[Dict], edges: List[Dict]) -> tuple:
    node_ids = {n["id"] for n in nodes if n.get("id")}
    valid = []
    warnings = []
    for e in edges:
        if e.get("source") in node_ids and e.get("target") in node_ids:
            valid.append(e)
        else:
            warnings.append(f"Removed dangling edge: {e.get('source')} -> {e.get('target')}")
    return valid, warnings


def _connect_orphans(nodes: List[Dict], edges: List[Dict]) -> List[str]:
    """Connect nodes with no incoming edges (except first) to previous node."""
    if len(nodes) < 2:
        return []

    node_ids = [n["id"] for n in nodes if n.get("id")]
    targets = {e["target"] for e in edges if e.get("target")}
    warnings = []

    for i, nid in enumerate(node_ids):
        if i > 0 and nid not in targets:
            prev_id = node_ids[i - 1]
            edges.append({"source": prev_id, "target": nid, "label": "next"})
            warnings.append(f"Connected orphan node: {prev_id} -> {nid}")

    return warnings


async def auto_repair_node(state: ReimaginationState) -> Dict[str, Any]:
    """Deterministic repair of the reimagined draft (no LLM)."""
    asis_process = state.asis_process or {}
    draft = state.draft or {}

    # Deepcopy to avoid mutating the LangGraph state dicts in place — the
    # repair helpers below mutate node/edge dicts directly.
    nodes: List[Dict[str, Any]] = copy.deepcopy(draft.get("nodes", []))
    edges: List[Dict[str, Any]] = copy.deepcopy(draft.get("edges", []))

    if not nodes:
        logger.warning("auto_repair_node received empty draft, skipping repairs")
        return {
            "draft": draft,
            "repair_log": ["Skipped: empty draft from reimagination_node"],
            "error": state.error or "Empty draft — nothing to repair",
        }

    asis_nodes: List[Dict[str, Any]] = asis_process.get("nodes", [])
    all_warnings: List[str] = []

    try:
        all_warnings.extend(r.sanitize_node_ids(nodes))

        edges, w = r.remove_dangling_edges(nodes, edges)
        all_warnings.extend(w)

        edges, w = r.deduplicate_edges(edges)
        all_warnings.extend(w)

        all_warnings.extend(r.ensure_lifecycle_bookends(asis_nodes, nodes, edges))

        nodes, edges, w = r.merge_output_nodes(nodes, edges)
        all_warnings.extend(w)

        all_warnings.extend(
            r.ensure_agent_tool_swimlanes(
                nodes,
                edges,
                available_agents=state.available_agents or [],
                available_tools=state.available_tools or [],
            )
        )

        all_warnings.extend(r.connect_orphans(nodes, edges))

        all_warnings.extend(r.connect_dead_ends(nodes, edges))

        edges, w = r.deduplicate_edges(edges)
        all_warnings.extend(w)

        all_warnings.extend(r.fill_performed_task(asis_nodes, nodes))

        all_warnings.extend(r.sanitize_edge_ids(edges))
    except Exception:
        logger.exception(
            "Auto-repair pipeline failed — returning draft as-is with partial repairs"
        )
        all_warnings.append("REPAIR ABORTED: unexpected error during repair pipeline")

    repaired_draft = dict(draft)
    repaired_draft["nodes"] = nodes
    repaired_draft["edges"] = edges

    logger.info(
        "Auto-repair complete: %d nodes, %d edges, %d repairs applied",
        len(nodes),
        len(edges),
        len(all_warnings),
    )

    return {
        "draft": repaired_draft,
        "repair_log": all_warnings,
    }


# ===========================================================================
# Prompt Rule Validator Node
# ===========================================================================


async def prompt_rule_validator_node(state: ReimaginationState) -> Dict[str, Any]:
    """Strip fabricated metrics, then run structural rule checks."""
    draft = state.draft or {}
    nodes = draft.get("nodes", [])
    edges = draft.get("edges", [])
    repair_log = list(state.repair_log or [])

    if not nodes:
        return {"draft": draft, "repair_log": repair_log}

    # --- Fabricated-metric scrub (ported from OLD validators.py) ---
    drops = scrub_draft(draft)
    if drops:
        logger.warning(
            "event=prompt_rule_scrub component=reimagination drops=%d", len(drops),
        )
        repair_log.extend(f"scrub: {d}" for d in drops)

    # --- Structural rule checks (existing NEW behaviour, preserved) ---
    # Validate decision nodes have at least two outgoing branches. Previously
    # this insisted specifically on 'yes'/'no' labels, which wrongly flagged
    # legitimate approved/rejected, true/false, pass/fail (etc.) branches. A
    # decision is well-formed as long as it forks into >= 2 paths.
    for node in nodes:
        if node.get("decision_point") or node.get("type") == "decision":
            outgoing = [e for e in edges if e.get("source") == node.get("id")]
            labels = {(e.get("label") or "").lower() for e in outgoing}
            if len(outgoing) < 2:
                repair_log.append(
                    f"Decision node '{node.get('id')}' has fewer than 2 outgoing "
                    f"branches (found: {sorted(labels) or ['(none)']})"
                )

    # Validate no self-loops
    for edge in edges:
        if edge.get("source") == edge.get("target"):
            repair_log.append(
                f"Self-loop detected: {edge.get('source')} -> {edge.get('target')}"
            )

    return {"draft": draft, "repair_log": repair_log}


# ===========================================================================
# Layout Node
# ===========================================================================

_X_STEP = 280
_Y_STEP = 160
_X_ORIGIN = 80
_Y_ORIGIN = 80

_SWIMLANE_ORDER = [
    "System",
    "AI Agents",
    "Tools",
    "Operations",
    "Quality",
    "Warehouse",
    "Planning",
    "Compliance",
]


def _safe_int(value: Any, default: int = 0) -> int:
    """Convert a value to int, returning *default* on failure."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _topological_levels(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Dict[str, int]:
    """Assign topological levels via Kahn's algorithm (cycle-safe).

    Thin re-export of the shared implementation in graph_utils (also used by
    planner.services.orchestrator_export), kept under this name so existing
    callers in this module are unaffected.
    """
    return topological_levels(nodes, edges)


def _assign_positions(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Assign (x, y) positions based on topological level and swimlane."""
    levels = _topological_levels(nodes, edges)

    dynamic_lane_ranks: Dict[str, int] = {}
    next_rank = len(_SWIMLANE_ORDER)

    bucket: Dict[tuple, List[str]] = defaultdict(list)
    for node in nodes:
        nid = node.get("id", "")
        lvl = levels.get(nid, 0)
        lane = node.get("swimlane", "Operations")
        if lane in _SWIMLANE_ORDER:
            lane_rank = _SWIMLANE_ORDER.index(lane)
        elif lane in dynamic_lane_ranks:
            lane_rank = dynamic_lane_ranks[lane]
        else:
            lane_rank = next_rank
            dynamic_lane_ranks[lane] = next_rank
            next_rank += 1
        bucket[(lvl, lane_rank)].append(nid)

    max_bucket_size = max((len(nids) for nids in bucket.values()), default=1)
    lane_block = _Y_STEP * max(1, max_bucket_size)
    position_map: Dict[str, Dict[str, int]] = {}
    for (lvl, lane_rank), nids in bucket.items():
        x = _X_ORIGIN + lvl * _X_STEP
        for slot, nid in enumerate(nids):
            y = _Y_ORIGIN + lane_rank * lane_block + slot * _Y_STEP
            position_map[nid] = {"x": x, "y": y}

    updated_nodes = []
    for node in nodes:
        updated = dict(node)
        nid = node.get("id", "")
        if nid in position_map:
            updated["position"] = position_map[nid]
        elif "position" not in updated or not updated["position"]:
            updated["position"] = {"x": _X_ORIGIN, "y": _Y_ORIGIN}
        updated_nodes.append(updated)

    return updated_nodes


async def _generate_rationale(
    draft: Dict[str, Any],
    asis_process: Dict[str, Any],
    existing_rationale: Optional[str],
    catalog_failed: bool = False,
) -> str:
    """Generate a polished rationale using a lightweight async LLM call."""
    try:
        llm = build_chat_llm(
            node_name="reimagination.layout.rationale",
            max_tokens=512,
            timeout=30,
        )
        prompt = RESPONSE_AGENT_PROMPT.format(
            reimagined_process=json.dumps(draft, indent=2)[:6000],
            asis_process=json.dumps(asis_process, indent=2)[:3000],
        )
        response = await ainvoke_llm(llm, prompt)
        rationale = response.content if hasattr(response, "content") else str(response)
        if rationale and len(rationale.strip()) > 20:
            text = rationale.strip()
            text, drops = scrub_text(text, "final_output.rationale")
            if drops:
                logger.warning(
                    "event=prompt_rule_scrub component=reimagination.rationale drops=%d",
                    len(drops),
                )
            if catalog_failed:
                text += (
                    "\n\nNote: the agent/tool catalog was unavailable during "
                    "this enhancement; recommendations may be less specific "
                    "than usual."
                )
            return text
    except Exception:
        logger.warning("Rationale LLM call failed, using draft rationale", exc_info=True)

    fallback = existing_rationale or "Process enhanced with AI agents and deterministic tools."
    if catalog_failed:
        fallback += (
            " (Note: catalog lookup failed; agent/tool suggestions may be generic.)"
        )
    return fallback


async def layout_node(state: ReimaginationState) -> Dict[str, Any]:
    """Auto-layout positioning + rationale + final output assembly."""
    draft = state.draft or {}
    asis_process = state.asis_process or {}

    logger.info("Finalising workflow '%s'", draft.get("id"))

    nodes: List[Dict[str, Any]] = list(draft.get("nodes", []))
    edges: List[Dict[str, Any]] = list(draft.get("edges", []))

    if not nodes:
        # Return the same normalized shape as the happy path (rather than the
        # raw draft) so downstream consumers always see consistent keys.
        return {
            "final_output": {
                "id": draft.get("id", f"{asis_process.get('id', 'process')}_enhanced"),
                "name": draft.get("name", f"{asis_process.get('name', 'Process')} — Enhanced"),
                "version": _safe_int(draft.get("version"))
                or (_safe_int(asis_process.get("version"), 1) + 1),
                "nodes": [],
                "edges": [],
                "rationale": draft.get("rationale"),
            }
        }

    try:
        nodes = _assign_positions(nodes, edges)
    except Exception:
        logger.exception("Auto-layout failed — keeping existing positions from draft")
        for node in nodes:
            if "position" not in node or not node["position"]:
                node["position"] = {"x": _X_ORIGIN, "y": _Y_ORIGIN}

    existing_rationale: Optional[str] = draft.get("rationale")
    rationale = await _generate_rationale(
        draft, asis_process, existing_rationale, catalog_failed=bool(state.catalog_failed)
    )

    final_output: Dict[str, Any] = {
        "id": draft.get("id", f"{asis_process.get('id', 'process')}_enhanced"),
        "name": draft.get("name", f"{asis_process.get('name', 'Process')} — Enhanced"),
        "version": _safe_int(draft.get("version")) or (_safe_int(asis_process.get("version"), 1) + 1),
        "nodes": nodes,
        "edges": edges,
        "rationale": rationale,
    }

    logger.info("Finalised. nodes=%d, edges=%d", len(nodes), len(edges))

    return {"final_output": final_output}
