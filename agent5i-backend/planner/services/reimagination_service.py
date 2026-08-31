"""
Reimagination (Agent Recommendation) service.

Takes an AS-IS process blueprint and produces an enhanced TO-BE version
using the multi-agent LangGraph pipeline.
"""

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from rest_framework.exceptions import ValidationError

from planner.models import Conversation
from planner.services.chat_graph import DEFAULT_DOMAIN, SUPPORTED_DOMAINS
from planner.services.conversation_manager import ConversationManager
# Use the shared sizing policy (mirrors OLD api/agent_recommendation.py importing
# from services.reimagination.size_policy) so the skeletal-output threshold is
# consistent with the pipeline's own large-process handling.
from planner.services.reimagination.size_policy import get_min_expected_node_count

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class ReimaginationService:
    """Orchestrates the reimagination (enhancement) of process blueprints."""

    @classmethod
    def enhance_process(
        cls,
        user,
        process_id: str,
        name: str,
        version: int,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        domain: str,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run the reimagination pipeline on the given process.

        Returns the structured enhanced workflow output.
        """
        if not nodes or not edges:
            raise ValidationError("Nodes and edges are required")

        if domain not in SUPPORTED_DOMAINS:
            raise ValidationError(f"Invalid domain: {domain}")

        started_at = time.monotonic()
        logger.info(
            "reimagination_started process_id=%s user_id=%s conversation_id=%s domain=%s node_count=%d edge_count=%d",
            process_id, user.id, conversation_id, domain, len(nodes), len(edges),
        )

        asis_process = {
            "id": process_id,
            "name": name,
            "version": version,
            "nodes": nodes,
            "edges": edges,
        }

        # Run the LangGraph reimagination pipeline
        from planner.services.reimagination.graph import get_reimagination_graph  # noqa: E501

        graph = get_reimagination_graph()
        input_state = {
            "asis_process": asis_process,
            "domain": domain,
            "user_id": str(user.id),
        }

        try:
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(graph.ainvoke(input_state))
            finally:
                loop.close()

            enhanced_output = result.get("final_output") or result.get("draft")

            if not enhanced_output or not enhanced_output.get("nodes"):
                error = result.get("error", "Enhancement produced empty output")
                raise ValidationError(f"Reimagination failed: {error}")

        except ValidationError:
            raise
        except Exception as exc:
            logger.exception(
                "reimagination_failed process_id=%s user_id=%s conversation_id=%s duration_ms=%d",
                process_id, user.id, conversation_id,
                int((time.monotonic() - started_at) * 1000),
            )
            raise ValidationError(f"Reimagination pipeline error: {exc}")

        # Validate output size
        node_count = len(enhanced_output.get("nodes", []))
        asis_node_count = len(nodes)
        min_expected = get_min_expected_node_count(asis_node_count)

        if node_count == 0:
            raise ValidationError("Enhancement returned empty nodes. Please retry.")

        if node_count < min_expected:
            logger.warning(
                "Enhanced output small: %d nodes vs %d AS-IS for %s",
                node_count, asis_node_count, process_id,
            )

        # Persist reimagined blueprint if conversation_id provided. Without
        # persistence the enhanced map is transient and never surfaces in
        # Project Logs after reload — so a missing/absent conversation_id is a
        # real visibility bug, logged loudly rather than silently dropped.
        if conversation_id:
            try:
                conversation = Conversation.objects.get(id=conversation_id, user=user)
                if conversation.reimagined_blueprint and conversation.last_reimagined_at:
                    logger.info(
                        "Reimagined blueprint already persisted for %s; skipping duplicate",
                        conversation_id,
                    )
                else:
                    ConversationManager.update_reimagined_blueprint(
                        conversation, enhanced_output
                    )
                    logger.info(
                        "Reimagined blueprint persisted for conversation %s",
                        conversation_id,
                    )
            except Conversation.DoesNotExist:
                logger.error(
                    "Conversation %s not found for reimagination persistence — "
                    "reimagined map will NOT appear in Project Logs",
                    conversation_id,
                )
                # Surface the failure to the caller so the frontend can warn
                # the user that this enhanced map will be lost on reload.
                enhanced_output["_persistence_failed"] = True
        else:
            logger.error(
                "Reimagination ran without conversation_id (process=%s) — "
                "reimagined map will NOT be persisted to Project Logs",
                process_id,
            )
            enhanced_output["_persistence_failed"] = True

        logger.info(
            "reimagination_completed process_id=%s user_id=%s conversation_id=%s duration_ms=%d node_count=%d edge_count=%d persistence_failed=%s",
            process_id, user.id, conversation_id,
            int((time.monotonic() - started_at) * 1000),
            len(enhanced_output.get("nodes") or []),
            len(enhanced_output.get("edges") or []),
            bool(enhanced_output.get("_persistence_failed")),
        )
        return enhanced_output
