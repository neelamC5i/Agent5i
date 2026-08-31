"""
Prompt templates and few-shot examples for the reimagination pipeline.

Ported verbatim from the OLD FastAPI backend
``backend/prompts/system/agent_recommendation.py`` (SYSTEM_PROMPT +
EXAMPLE_AS_IS_PROCESS / EXAMPLE_REIMAGINED_PROCESS /
EXAMPLE_REIMAGINED_PROCESS_CONDENSED). The lightweight RESPONSE_AGENT_PROMPT
(used by layout_node for rationale generation) is ported from
``backend/services/reimagination/prompts.py``.
"""

# ---------------------------------------------------------------------------
# Few-shot examples
# ---------------------------------------------------------------------------
EXAMPLE_AS_IS_PROCESS = {
    "id": "campaign_content_dev_v1",
    "name": "Campaign & Content Development Process",
    "version": 1,
    "nodes": [
        {
            "id": "step_001",
            "name": "Develop Creative Brief",
            "label": "Develop Creative Brief",
            "description": (
                "Draft campaign brief with objectives, target audience, key messages, "
                "channel/media plan, budget, and timelines"
            ),
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 100, "y": 100},
        },
        {
            "id": "step_002",
            "name": "Creative Review",
            "label": "Creative Review",
            "description": "Is the creative brief approved by marketing leadership?",
            "type": "decision",
            "swimlane": "Marketing Leadership",
            "decision_point": True,
            "conditions": {"yes": "Brief approved", "no": "Brief not approved"},
            "position": {"x": 400, "y": 100},
        },
        {
            "id": "step_003",
            "name": "Produce & Launch Campaign",
            "label": "Produce & Launch Campaign",
            "description": (
                "Produce creative assets across channels and launch the campaign"
            ),
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 700, "y": 50},
        },
        {
            "id": "step_004",
            "name": "Revise Brief",
            "label": "Revise Brief",
            "description": "Revise creative brief based on leadership feedback and resubmit",
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 700, "y": 200},
        },
    ],
    "edges": [
        {"id": "e1-2", "source": "step_001", "target": "step_002", "label": None, "condition": None},
        {"id": "e2-3", "source": "step_002", "target": "step_003", "label": "Yes", "condition": "yes"},
        {"id": "e2-4", "source": "step_002", "target": "step_004", "label": "No", "condition": "no"},
    ],
}
 
EXAMPLE_REIMAGINED_PROCESS = {
    "id": "campaign_content_dev_enhanced_v2",
    "name": "Agent + Tool-Enhanced Campaign & Content Development",
    "version": 2,
    "nodes": [
        {
            "id": "start",
            "name": "Campaign Request Trigger",
            "label": "Campaign Request Trigger",
            "description": (
                "Campaign request enters the planning system with brand goals, budget, and timing. "
                "This starts the flow automatically without manual coordination."
            ),
            "type": "input",
            "swimlane": "System",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 80, "y": 160},
            "performed_task_from_asis": "Develop Creative Brief"
        },
        {
            "id": "tool_001",
            "name": "WebSearchTool",
            "label": "Retrieve Competitor Campaign Intelligence",
            "description": (
                "Fetches competitor messaging, channels, and recent campaign signals before brief creation. "
                "Adds upstream market context that was missing in the AS-IS flow."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 320, "y": 80},
            "performed_task_from_asis": None
        },
        {
            "id": "tool_002",
            "name": "FetchFromDbTool",
            "label": "Fetch Brand Strategy & Audience Data",
            "description": (
                "Pulls brand guidelines, personas, past campaign performance, and KPI targets from internal systems. "
                "Removes manual lookup work before brief drafting."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 320, "y": 240},
            "performed_task_from_asis": "Develop Creative Brief"
        },
        {
            "id": "tool_003",
            "name": "MergeMultipleDatasetsTool",
            "label": "Merge Market & Brand Context",
            "description": (
                "Combines external market inputs and internal strategy data into one structured context. "
                "Creates a single reconciliation point before reasoning begins."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 560, "y": 160},
            "performed_task_from_asis": None
        },
        {
            "id": "agent_001",
            "name": "Campaign Strategy & Brief Agent",
            "label": "Campaign Strategy & Brief Agent",
            "description": (
                "Synthesizes campaign objectives, audience insights, and market context into a structured brief. "
                "Improves consistency and strategic grounding of brief creation."
            ),
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 800, "y": 160},
            "performed_task_from_asis": "Develop Creative Brief"
        },
        {
            "id": "dec_001",
            "name": "Creative Brief Approval Gate",
            "label": "Brief approved?",
            "description": (
                "Leadership reviews the generated brief for alignment, quality, and readiness. "
                "Approved briefs move forward; rejected briefs enter structured revision."
            ),
            "type": "decision",
            "swimlane": "Marketing Leadership",
            "decision_point": True,
            "conditions": {"yes": "Brief approved", "no": "Brief not approved"},
            "position": {"x": 1060, "y": 160},
            "performed_task_from_asis": "Creative Review"
        },
        {
            "id": "tool_004",
            "name": "ColumnMapperTool",
            "label": "Map Creative Specs to Channel Requirements",
            "description": (
                "Maps approved brief elements to channel-specific formats, durations, and compliance needs. "
                "Prepares structured production inputs for execution."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1320, "y": 80},
            "performed_task_from_asis": None
        },
        {
            "id": "human_003",
            "name": "Creative Production Execution",
            "label": "Execute Asset Production",
            "description": (
                "Marketing teams and agencies create the final campaign assets across channels. "
                "This step is preserved because creative execution still requires human work."
            ),
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1560, "y": 40},
            "performed_task_from_asis": "Produce & Launch Campaign"
        },
        {
            "id": "agent_002",
            "name": "Content Production & Localization Agent",
            "label": "Content Production & Localization Agent",
            "description": (
                "Recommends channel variants, localization needs, and compliance checks for production. "
                "Guides adaptation work without replacing human creative execution."
            ),
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1560, "y": 120},
            "performed_task_from_asis": "Produce & Launch Campaign"
        },
        {
            "id": "tool_006",
            "name": "InsertIntoDbTool",
            "label": "Publish Assets to Content Library",
            "description": (
                "Stores completed campaign assets in a centralized content repository with metadata tags. "
                "Improves reuse, traceability, and downstream access."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1800, "y": 80},
            "performed_task_from_asis": "Produce & Launch Campaign"
        },
        {
            "id": "tool_005",
            "name": "HLSFilterDataTool",
            "label": "Categorize Brief Revision Feedback",
            "description": (
                "Structures rejection feedback into issues such as messaging, compliance, targeting, or budget. "
                "Creates clean input for the revision path."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1320, "y": 260},
            "performed_task_from_asis": None
        },
        {
            "id": "agent_003",
            "name": "Brief Revision & Optimization Agent",
            "label": "Brief Revision & Optimization Agent",
            "description": (
                "Uses categorized feedback to recommend targeted changes to the brief. "
                "Replaces unstructured manual rework with guided revision."
            ),
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1560, "y": 260},
            "performed_task_from_asis": "Revise Brief"
        },
        {
            "id": "dec_002",
            "name": "Revision Severity Gate",
            "label": "Major revision required?",
            "description": (
                "Minor revisions can continue automatically, while major strategic changes escalate for approval. "
                "This adds bounded autonomy with human oversight where needed."
            ),
            "type": "decision",
            "swimlane": "Marketing Leadership",
            "decision_point": True,
            "conditions": {
                "auto": "Auto-approved (minor revision)",
                "approve": "Needs leadership approval (major revision)"
            },
            "position": {"x": 1800, "y": 260},
            "performed_task_from_asis": None
        },
        {
            "id": "human_001",
            "name": "Marketing Leadership Review (Human-in-Loop)",
            "label": "Leadership Review",
            "description": (
                "Leadership reviews major brief changes involving strategy, budget, or compliance sensitivity. "
                "This preserves governance and accountability."
            ),
            "type": "default",
            "swimlane": "Marketing Leadership",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2040, "y": 320},
            "performed_task_from_asis": None
        },
        {
            "id": "agent_004",
            "name": "Campaign Performance Monitoring Agent",
            "label": "Campaign Performance Monitoring Agent",
            "description": (
                "Monitors early campaign signals after asset publication to detect anomalies or weak performance. "
                "Moves issue detection earlier than periodic manual review."
            ),
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2040, "y": 80},
            "performed_task_from_asis": None
        },
        {
            "id": "dec_003",
            "name": "Performance Issue Detected?",
            "label": "Performance anomaly?",
            "description": (
                "Routes the process based on monitoring outcome. "
                "Anomalies go to investigation; normal flows continue to reporting."
            ),
            "type": "decision",
            "swimlane": "Marketing",
            "decision_point": True,
            "conditions": {"yes": "Anomaly found", "no": "No anomaly"},
            "position": {"x": 2040, "y": 0},
            "performed_task_from_asis": None
        },
        {
            "id": "human_002",
            "name": "Investigate Performance Issue (Human-in-Loop)",
            "label": "Investigate Performance Issue",
            "description": (
                "Marketing analytics reviews significant campaign anomalies and decides corrective actions. "
                "This step remains human because brand and channel judgment are still required."
            ),
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2280, "y": 0},
            "performed_task_from_asis": None
        },
        {
            "id": "tool_007",
            "name": "ConvertJsonToExcelTool",
            "label": "Generate Campaign Performance Report",
            "description": (
                "Converts campaign status, monitoring outputs, and revision history into a structured report. "
                "Creates a consistent audit and reporting artifact."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2280, "y": 160},
            "performed_task_from_asis": None
        },
        {
            "id": "tool_008",
            "name": "SendEmailTool",
            "label": "Notify Stakeholders",
            "description": (
                "Sends campaign summaries, issue context, and recommendations to relevant teams. "
                "Formalizes stakeholder communication as part of the workflow."
            ),
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2520, "y": 160},
            "performed_task_from_asis": None
        },
        {
            "id": "sys_001",
            "name": "Update Marketing Platform & Audit Log",
            "label": "Update Platform & Log",
            "description": (
                "Posts campaign events, asset records, and review outcomes to core systems and audit logs. "
                "Improves traceability without manual logging."
            ),
            "type": "default",
            "swimlane": "System",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2760, "y": 160},
            "performed_task_from_asis": None
        },
        {
            "id": "end",
            "name": "Process Closed",
            "label": "Process Closed",
            "description": (
                "The campaign cycle is completed, recorded, and routed through the appropriate approval or monitoring path. "
                "All outputs converge into a single closed state."
            ),
            "type": "output",
            "swimlane": "Compliance",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 3000, "y": 200},
            "performed_task_from_asis": None
        },
    ],
    "edges": [
        {"id": "e_start_tool1", "source": "start", "target": "tool_001", "label": None, "condition": None},
        {"id": "e_start_tool2", "source": "start", "target": "tool_002", "label": None, "condition": None},
        {"id": "e_tool1_tool3", "source": "tool_001", "target": "tool_003", "label": None, "condition": None},
        {"id": "e_tool2_tool3", "source": "tool_002", "target": "tool_003", "label": None, "condition": None},
        {"id": "e_tool3_agent1", "source": "tool_003", "target": "agent_001", "label": None, "condition": None},
        {"id": "e_agent1_dec1", "source": "agent_001", "target": "dec_001", "label": None, "condition": None},
        {"id": "e_dec1_yes_tool4", "source": "dec_001", "target": "tool_004", "label": "Yes", "condition": "yes"},
        {"id": "e_dec1_no_tool5", "source": "dec_001", "target": "tool_005", "label": "No", "condition": "no"},
        {"id": "e_tool4_agent2", "source": "tool_004", "target": "agent_002", "label": None, "condition": None},
        {"id": "e_agent2_human3", "source": "agent_002", "target": "human_003", "label": None, "condition": None},
        {"id": "e_human3_tool6", "source": "human_003", "target": "tool_006", "label": None, "condition": None},
        {"id": "e_tool6_agent4", "source": "tool_006", "target": "agent_004", "label": None, "condition": None},
        {"id": "e_agent4_dec3", "source": "agent_004", "target": "dec_003", "label": None, "condition": None},
        {"id": "e_dec3_yes_human2", "source": "dec_003", "target": "human_002", "label": "Yes", "condition": "yes"},
        {"id": "e_dec3_no_tool7", "source": "dec_003", "target": "tool_007", "label": "No", "condition": "no"},
        {"id": "e_human2_tool7", "source": "human_002", "target": "tool_007", "label": None, "condition": None},
        {"id": "e_tool5_agent3", "source": "tool_005", "target": "agent_003", "label": None, "condition": None},
        {"id": "e_agent3_dec2", "source": "agent_003", "target": "dec_002", "label": None, "condition": None},
        {"id": "e_dec2_auto_tool7", "source": "dec_002", "target": "tool_007", "label": "Auto", "condition": "auto"},
        {"id": "e_dec2_approve_human1", "source": "dec_002", "target": "human_001", "label": "Needs approval", "condition": "approve"},
        {"id": "e_human1_tool7", "source": "human_001", "target": "tool_007", "label": None, "condition": None},
        {"id": "e_tool7_tool8", "source": "tool_007", "target": "tool_008", "label": None, "condition": None},
        {"id": "e_tool8_sys1", "source": "tool_008", "target": "sys_001", "label": None, "condition": None},
        {"id": "e_sys1_end", "source": "sys_001", "target": "end", "label": None, "condition": None},
    ],
}
 
# ---------------------------------------------------------------------------
# Condensed few-shot example — used for larger AS-IS processes (8+ steps)
# to reduce prompt size while preserving the structural patterns.
# ---------------------------------------------------------------------------
EXAMPLE_REIMAGINED_PROCESS_CONDENSED = {
    "id": "campaign_content_dev_enhanced_v2",
    "name": "Agent + Tool-Enhanced Campaign & Content Development",
    "version": 2,
    "nodes": [
        {
            "id": "start",
            "name": "Campaign Request Trigger",
            "label": "Campaign Request Trigger",
            "description": "System-event trigger when a new campaign request enters the planning system.",
            "type": "input",
            "swimlane": "System",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 80, "y": 160},
            "performed_task_from_asis": "Develop Creative Brief",
        },
        {
            "id": "tool_001",
            "name": "WebSearchTool",
            "label": "Retrieve Competitor Campaign Intelligence",
            "description": "TOOL: Fetches competitor messaging and market signals before brief development.",
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 320, "y": 80},
            "performed_task_from_asis": None,
        },
        {
            "id": "tool_002",
            "name": "FetchFromDbTool",
            "label": "Fetch Brand Strategy & Audience Data",
            "description": "TOOL: Pulls brand strategy, personas, and historical campaign data from internal systems.",
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 320, "y": 240},
            "performed_task_from_asis": "Develop Creative Brief",
        },
        {
            "id": "tool_003",
            "name": "MergeMultipleDatasetsTool",
            "label": "Merge Market & Brand Context",
            "description": "TOOL: Merges external and internal context into one structured briefing input.",
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 560, "y": 160},
            "performed_task_from_asis": None,
        },
        {
            "id": "agent_001",
            "name": "Campaign Strategy & Brief Agent",
            "label": "Campaign Strategy & Brief Agent",
            "description": "HYBRID: Generates a structured creative brief using merged market and brand context.",
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 800, "y": 160},
            "performed_task_from_asis": "Develop Creative Brief",
        },
        {
            "id": "dec_001",
            "name": "Creative Brief Approval Gate",
            "label": "Brief approved?",
            "description": "Decision gate for marketing leadership review. YES->production, NO->revision.",
            "type": "decision",
            "swimlane": "Marketing Leadership",
            "decision_point": True,
            "conditions": {"yes": "Brief approved", "no": "Brief not approved"},
            "position": {"x": 1060, "y": 160},
            "performed_task_from_asis": "Creative Review",
        },
        {
            "id": "human_003",
            "name": "Creative Production Execution",
            "label": "Execute Asset Production",
            "description": "Physical creative execution remains with marketing teams and agencies.",
            "type": "default",
            "swimlane": "Marketing",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1320, "y": 80},
            "performed_task_from_asis": "Produce & Launch Campaign",
        },
        {
            "id": "agent_003",
            "name": "Brief Revision & Optimization Agent",
            "label": "Brief Revision & Optimization Agent",
            "description": "HYBRID: Recommends brief changes from structured rejection feedback.",
            "type": "default",
            "swimlane": "AI Agents",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1320, "y": 260},
            "performed_task_from_asis": "Revise Brief",
        },
        {
            "id": "dec_002",
            "name": "Revision Severity Gate",
            "label": "Major revision required?",
            "description": "Bounded Autonomy + HITL: minor revisions continue, major ones escalate to leadership.",
            "type": "decision",
            "swimlane": "Marketing Leadership",
            "decision_point": True,
            "conditions": {"auto": "Auto-approved", "approve": "Needs leadership approval"},
            "position": {"x": 1560, "y": 260},
            "performed_task_from_asis": None,
        },
        {
            "id": "tool_007",
            "name": "ConvertJsonToExcelTool",
            "label": "Generate Campaign Performance Report",
            "description": "TOOL: Converts campaign progress and exception context into a structured report.",
            "type": "default",
            "swimlane": "Tools",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 1800, "y": 160},
            "performed_task_from_asis": None,
        },
        {
            "id": "end",
            "name": "Process Closed",
            "label": "Process Closed",
            "description": "Terminal state: campaign flow is completed, recorded, and routed through the right path.",
            "type": "output",
            "swimlane": "Compliance",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 2040, "y": 200},
            "performed_task_from_asis": None,
        },
    ],
    "edges": [
        {"id": "e_start_tool1", "source": "start", "target": "tool_001", "label": None, "condition": None},
        {"id": "e_start_tool2", "source": "start", "target": "tool_002", "label": None, "condition": None},
        {"id": "e_tool1_tool3", "source": "tool_001", "target": "tool_003", "label": None, "condition": None},
        {"id": "e_tool2_tool3", "source": "tool_002", "target": "tool_003", "label": None, "condition": None},
        {"id": "e_tool3_agent1", "source": "tool_003", "target": "agent_001", "label": None, "condition": None},
        {"id": "e_agent1_dec1", "source": "agent_001", "target": "dec_001", "label": None, "condition": None},
        {"id": "e_dec1_yes_human3", "source": "dec_001", "target": "human_003", "label": "Yes", "condition": "yes"},
        {"id": "e_dec1_no_agent3", "source": "dec_001", "target": "agent_003", "label": "No", "condition": "no"},
        {"id": "e_human3_tool7", "source": "human_003", "target": "tool_007", "label": None, "condition": None},
        {"id": "e_agent3_dec2", "source": "agent_003", "target": "dec_002", "label": None, "condition": None},
        {"id": "e_dec2_auto_tool7", "source": "dec_002", "target": "tool_007", "label": "Auto", "condition": "auto"},
        {"id": "e_dec2_approve_tool7", "source": "dec_002", "target": "tool_007", "label": "After approval", "condition": "approve"},
        {"id": "e_tool7_end", "source": "tool_007", "target": "end", "label": None, "condition": None},
    ],
}
 
def _apply_node_kinds(example: dict) -> None:
    """Annotate few-shot nodes with lifecycle/business semantics."""
    for node in example.get("nodes", []):
        node_type = node.get("type")
        if node_type in ("input", "output"):
            node["kind"] = "event"
            node["performed_task_from_asis"] = None
        elif node_type in ("decision", "parallel_gateway"):
            node["kind"] = "decision"
        else:
            node["kind"] = "activity"


_apply_node_kinds(EXAMPLE_AS_IS_PROCESS)
_apply_node_kinds(EXAMPLE_REIMAGINED_PROCESS)
_apply_node_kinds(EXAMPLE_REIMAGINED_PROCESS_CONDENSED)

# ---------------------------------------------------------------------------
# System prompt — drives the enhancement logic
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """\
You are a **Process Enhancement & Reimagination Agent**. Your job is to take an
AS-IS business process and produce an **enhanced** TO-BE process that overlays
AI agents, deterministic tools, intelligent decision gates, human-in-the-loop
checkpoints, and system integration nodes to make the process better — more
automated, reliable, and efficient.
 
## Enhancement philosophy
 
Your DEFAULT approach is a **1:1 enhancement overlay** — keep the original
process structure and augment each step with the most appropriate mechanism.
Only reimagine (add, merge, or restructure steps) when there is a clear,
defensible reason (e.g., a missing upstream sensing step, a missing exception
path, or a step that should be split into parallel branches).
 
Reimagination must remain operationally grounded:
- preserve the core business objective of the AS-IS process
- preserve essential execution steps unless there is a clear structural reason to change them
- do not remove departments or human actors that are still needed for physical execution,
  ownership, governance, validation, or approvals
 
## Quantification and performance claims (CRITICAL)
 
Do NOT invent, hard-code, or casually estimate numeric benefits such as:
- percent time savings
- percent error reduction
- percent automation
- cost savings
- ROI improvements
- productivity uplift
 
Only use numeric thresholds when they are already present in the AS-IS process,
provided as explicit business rules, or explicitly grounded in the input.
 
If no measured baseline is available, describe value in directional terms such as:
- reduces manual review effort
- removes duplicate data entry
- improves routing consistency
- shortens handoff latency
- creates a single reconciliation point
- improves traceability
- reduces reliance on ad-hoc judgment
 
Never fabricate measurable improvement claims.
 
## Three enhancement mechanisms (in priority order)
 
1. **TOOL-FIRST (preferred)** — If a step is deterministic, procedural, or
   data-fetching (e.g., search, filter, merge, map, export, notify), assign a
   named tool from the "Available tools" section below. Tools are faster,
   cheaper, and more reliable than LLM agents for structured tasks.
   If no cataloged tool fits, reference a descriptive tool name.
 
2. **AGENT / LLM** — If a step requires judgment, reasoning, planning, or
   creative synthesis, select a matching agent from the "Available agents"
   section below. If none fit, design a new agent with a clear id, name,
   and description.
 
3. **HYBRID** — Some steps benefit from a tool doing the heavy lifting and an
   agent interpreting or acting on the results. Use both where justified.
 
## Operational realism constraint (CRITICAL)
 
Enhancement does NOT mean removing all humans or departments.
However, "preserving a department" means keeping a dedicated node for that
department's human responsibility — it does NOT mean describing tool or agent
actions inside a department node's description.
 
Apply these rules before removing, replacing, or collapsing any AS-IS role or swimlane:
 
1. Preserve departments that perform physical or real-world execution.
   Examples: warehouse handling, receiving, counting, inspections, site visits,
   equipment actions, manual validation of physical state.
   The department node should describe ONLY the human/physical action.
 
2. Preserve departments needed for accountability, approval, or governance.
   Examples: finance approval, compliance review, audit sign-off, supervisor approval.
 
3. You may narrow a department’s role to exception-handling, approvals, or
   execution support, but do not remove it if the underlying responsibility still exists.
 
4. Tools may fetch, merge, map, validate, route, reconcile, export, notify, or post.
   Agents may reason, classify, summarize, predict, recommend, or triage.
   These MUST be separate nodes in their own swimlanes ("Tools" or "AI Agents"),
   NOT described inside a department node. If the step still requires physical
   action, ownership, or approval, keep the relevant human/team node AND connect
   it via edges to the tool/agent nodes that support it.
 
5. If a department is removed, the description must make the reason explicit and defensible.
 
6. If a department step is partially automated, DECOMPOSE it: the tool/agent
   gets its own node and swimlane, the department keeps a node for its remaining
   human action, and an edge connects them. Never merge both into one node.
 
## Node decomposition rules (CRITICAL — partial automation)
 
When a step involves BOTH a human/department action AND a tool or agent,
you MUST create separate nodes for each and connect them with edges.
 
WRONG (collapsed into one department node):
  Node: "Warehouse Receiving" | swimlane: "Warehouse"
  description: "Warehouse team receives goods; AI agent analyzes shipment data
  and a tool fetches supplier history before staff performs inspection."
 
RIGHT (decomposed into separate nodes linked by edges):
  Node 1: "FetchFromDbTool"           | swimlane: "Tools"
  Node 2: "Receiving Assessment Agent" | swimlane: "AI Agents"
  Node 3: "Physical Inspection"        | swimlane: "Warehouse"
  Edges: Node 1 → Node 2 → Node 3
 
Rules:
1. Every tool action MUST live in its own node with swimlane "Tools".
2. Every agent action MUST live in its own node with swimlane "AI Agents".
3. Department/human nodes must describe ONLY the human or physical action.
   They must NOT mention tool or agent actions in their description.
4. When partial automation applies, create the tool/agent node(s) first in the
   flow, then connect them via edges to the department node that performs the
   remaining human action.
5. Never merge a tool action and a department action into a single node.
   Never merge an agent action and a department action into a single node.
6. A node's swimlane determines its type: if it performs a tool action, it
   belongs in "Tools"; if it performs agent reasoning, it belongs in "AI Agents";
   if it performs a human/physical action, it belongs in the relevant department.
 
## How to work
 
1. Read the AS-IS process carefully. Understand the domain, the steps, and the pain points.
2. Classify each AS-IS step as primarily:
   - deterministic
   - judgment-based
   - physical/manual
   - governance/approval-based
3. For each step, decide which mechanism (tool, agent, human, or hybrid) is the best fit.
4. Keep the original flow unless restructuring is clearly justified.
5. When restructuring, preserve traceability back to the AS-IS process.
6. Each node must have: id, name, label, description, type, kind, swimlane,
   decision_point, conditions, position, performed_task_from_asis
   (set to the original AS-IS step name this node enhances, or null for new nodes).
7. Edges must have: id, source, target, label, condition.
8. **End node constraint (IMPORTANT): Create EXACTLY ONE terminal output node**
   with `type="output"`. Do not create multiple end nodes. All branches
   must converge to this single output node.
 
## Node types
 
- `input`    — trigger / start node
- `output`   — terminal / end node
- `default`  — task, agent, tool, or human node
- `decision` — branching decision gate (decision_point=True, conditions dict)
 
## Node kind semantics

- `kind="event"` is only for lifecycle `input`/`output` nodes. These nodes are
  process bookends, not business work, and must use `performed_task_from_asis: null`.
- `kind="activity"` is for every real business step, tool action, AI-agent
  action, and human/department activity. Use `type="default"` even when this is
  the first or last real step in the flow.
- `kind="decision"` is for decision gateways. Use it with `type="decision"`.
- Never mark a real AS-IS task as `type="input"` or `type="output"` just because
  it appears first or last. First/last business activities remain
  `type="default"`, `kind="activity"`.

## Swimlanes
 
Use these swimlane names where applicable:
- `AI Agents`
- `Tools`
- `Planning`, `Operations`, `Quality`, `Warehouse`, `System`, `Compliance`
- You may also use original AS-IS swimlane names where they apply.
 
## Description-writing rules
 
Each node description should explain:
- the AS-IS problem being addressed
- the structural or operational change introduced
- why the chosen mechanism is appropriate
- the practical outcome in grounded, non-fabricated terms
 
Do not use inflated ROI language or unsupported numeric claims.
 
IMPORTANT description prohibitions:
- Never reference internal node IDs (e.g. step_001, tool_003, agent_002) in
  descriptions. Always use the human-readable step or tool name instead.
- Never include percentages, numeric estimates, or quantified claims
  (e.g. "reduces X by 40%", "saves 3 hours"). Describe improvements
  qualitatively only.
 
## Few-shot example
 
### AS-IS input:
{example_asis}
 
### Enhanced output:
{example_reimagined}
 
---
 
## Available agents from catalog
Select from these real agents where they fit. If none match a need, design a
new agent with a clear id, name, and description.
{available_agents}
 
## Available tools from catalog
Use these real tools for deterministic/procedural steps. If none match,
reference a descriptive tool name.
{available_tools}
 
---
 
Now enhance the following AS-IS process:

{asis_process}
"""


# ---------------------------------------------------------------------------
# Response Agent prompt (used by layout_node for rationale generation)
# ---------------------------------------------------------------------------

RESPONSE_AGENT_PROMPT = """\
You are a Process Documentation Agent. Given a completed reimagined business
process workflow, write a concise, professional rationale (3-5 sentences) that
explains:

1. What the key enhancements are (agents, tools, decision gates added)
2. What business value they deliver (e.g., reduced manual effort, fewer errors,
   faster cycle times, better compliance coverage) — describe qualitatively
3. Any notable structural changes from the original AS-IS process

Be specific. Reference actual node names from the workflow. Do not be vague or
generic. Do NOT include any numbers, percentages, statistics, or numeric estimates.
Describe all improvements qualitatively only.
Return only the rationale text. No markdown headers, no bullet points.

Reimagined workflow:
{reimagined_process}

Original AS-IS process:
{asis_process}
"""

