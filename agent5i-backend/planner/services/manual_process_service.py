"""
Manual Process Service.

Manages versioned process maps (DEFAULT/WORKING) with immutability rules.
Migrated from FastAPI/SQLAlchemy to Django ORM.
"""

import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from django.db.models import QuerySet
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from planner.models import ManualProcessVersion

logger = logging.getLogger(__name__)


def _generate_chart_id() -> str:
    return f"chart_{uuid.uuid4().hex[:12]}"


def _generate_process_id() -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_suffix = uuid.uuid4().hex[:6]
    return f"{timestamp}_{unique_suffix}"


class ManualProcessService:
    """Service layer for manual-editor process CRUD."""

    # ------------------------------------------------------------------
    # Retrieve
    # ------------------------------------------------------------------

    # ``user`` is required on every read: these methods are reachable from
    # request handlers, and a missing owner filter would return another user's
    # process maps (IDOR). Callers must always pass the authenticated user.

    @staticmethod
    def get_by_id(process_id: str, user) -> Optional[ManualProcessVersion]:
        return ManualProcessVersion.objects.filter(
            id=process_id, user=user
        ).first()

    @staticmethod
    def get_default_by_chart_id(chart_id: str, user) -> Optional[ManualProcessVersion]:
        return ManualProcessVersion.objects.filter(
            chart_id=chart_id, process_type="DEFAULT", user=user
        ).first()

    @staticmethod
    def get_chart_domain(chart_id: str, user) -> Optional[str]:
        qs = ManualProcessVersion.objects.filter(chart_id=chart_id, user=user)
        domains = set(qs.values_list("domain", flat=True).distinct())
        domains.discard("")
        if len(domains) > 1:
            logger.error(
                "Data corruption: chart_id=%s has multiple domains=%s",
                chart_id,
                domains,
            )
            raise ValidationError(
                f"Data corruption: chart {chart_id} has conflicting domains {sorted(domains)}"
            )
        return next(iter(domains), None)

    @staticmethod
    def list_for_user(user) -> QuerySet:
        return (
            ManualProcessVersion.objects.filter(user=user)
            .order_by("-created_at")
        )

    # ------------------------------------------------------------------
    # Mutate
    # ------------------------------------------------------------------

    @staticmethod
    def _check_immutability(process: ManualProcessVersion) -> None:
        # Immutability rules intentionally removed: users must be able to edit
        # any process, revert to the AI-generated DEFAULT, and keep editing the
        # result. The DEFAULT baseline is preserved by *forking* a new WORKING
        # version on edit/revert (see manual_update / revert_to_default), not by
        # blocking writes. Kept as a no-op so existing call sites stay valid.
        return None

    @classmethod
    def create_default(
        cls,
        user,
        name: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        domain: str,
        description: str = "",
        generated_by: str = "LLM",
        conversation_id=None,
    ) -> ManualProcessVersion:
        """Create a DEFAULT (immutable AI-generated) process."""
        from planner.models import Conversation

        conversation = None
        if conversation_id:
            try:
                conversation = Conversation.objects.get(id=conversation_id, user=user)
            except Conversation.DoesNotExist:
                logger.warning(
                    "manual_process_conversation_not_found operation=create_default conversation_id=%s user_id=%s",
                    conversation_id, user.id,
                )

        process = ManualProcessVersion(
            id=_generate_process_id(),
            user=user,
            chart_id=_generate_chart_id(),
            process_type="DEFAULT",
            name=name,
            description=description or "AI-generated process map",
            domain=domain,
            nodes=nodes,
            edges=edges,
            created_by_name=user.username,
            immutable=True,
            generated_by=generated_by,
            edit_metadata={},
            conversation=conversation,
        )
        process.save()
        logger.info(
            "manual_process_created process_id=%s chart_id=%s process_type=DEFAULT user_id=%s domain=%s nodes=%d edges=%d",
            process.id, process.chart_id, user.id, domain, len(nodes), len(edges),
        )
        return process

    @classmethod
    def create_working(
        cls,
        user,
        name: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        domain: str,
        description: str = "",
        chart_id: str = "",
        derived_from_id: str = "",
        edit_metadata: Optional[Dict[str, Any]] = None,
        conversation_id=None,
    ) -> ManualProcessVersion:
        """Create a new WORKING process version."""
        from planner.models import Conversation

        derived_from = None
        if derived_from_id:
            derived_from = cls.get_by_id(derived_from_id, user=user)
            if not derived_from:
                logger.warning(
                    "manual_process_create_rejected reason=derived_process_not_found derived_from_id=%s user_id=%s",
                    derived_from_id, user.id,
                )
                raise NotFound("Derived process not found")

        conversation = None
        if conversation_id:
            try:
                conversation = Conversation.objects.get(id=conversation_id, user=user)
            except Conversation.DoesNotExist:
                logger.warning(
                    "manual_process_conversation_not_found operation=create_working conversation_id=%s user_id=%s",
                    conversation_id, user.id,
                )

        process = ManualProcessVersion(
            id=_generate_process_id(),
            user=user,
            chart_id=chart_id or _generate_chart_id(),
            process_type="WORKING",
            name=name,
            description=description or "User-created process",
            domain=domain,
            nodes=nodes,
            edges=edges,
            created_by_name=user.username,
            edit_metadata=edit_metadata or {},
            derived_from=derived_from,
            previous_version=None,
            immutable=False,
            generated_by=None,
            conversation=conversation,
        )
        process.save()
        logger.info(
            "manual_process_created process_id=%s chart_id=%s process_type=WORKING user_id=%s domain=%s nodes=%d edges=%d",
            process.id, process.chart_id, user.id, domain, len(nodes), len(edges),
        )
        return process

    @classmethod
    def manual_update(
        cls,
        user,
        process_id: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        edit_metadata: Optional[Dict[str, Any]] = None,
    ) -> ManualProcessVersion:
        """
        Create a new WORKING version from an existing process.

        Editing always forks a new WORKING row rather than mutating in place.
        This preserves the AI-generated DEFAULT baseline (so revert stays
        possible) without locking anything as immutable, so the user can keep
        editing repeatedly.
        """
        source = cls.get_by_id(process_id, user=user)
        if not source:
            logger.warning(
                "manual_process_update_rejected reason=process_not_found process_id=%s user_id=%s",
                process_id, user.id,
            )
            raise NotFound("Process not found")

        if not source.domain:
            logger.error(
                "manual_process_update_rejected reason=missing_domain process_id=%s chart_id=%s user_id=%s",
                source.id, source.chart_id, user.id,
            )
            raise ValidationError(
                "Stored process is missing domain - data corruption. Contact support."
            )

        # Always keep a pointer back to the original AI baseline so the user can
        # revert to it after any number of edits. If the source is itself the
        # DEFAULT, it IS the baseline; otherwise inherit the source's pointer.
        if source.process_type == "DEFAULT":
            baseline = source
        else:
            baseline = source.derived_from or source

        # Create new editable WORKING version
        process = ManualProcessVersion(
            id=_generate_process_id(),
            user=user,
            chart_id=source.chart_id,
            process_type="WORKING",
            name=source.name or "Updated Process",
            description=f"Updated version of {process_id}",
            domain=source.domain,
            nodes=nodes,
            edges=edges,
            edited_by_user=user,
            edited_by_name=user.username,
            edit_metadata=edit_metadata or {},
            derived_from=baseline,
            previous_version=source,
            immutable=False,
            generated_by=None,
            conversation=source.conversation,
        )
        process.save()
        logger.info(
            "manual_process_version_created process_id=%s previous_version_id=%s baseline_id=%s chart_id=%s user_id=%s nodes=%d edges=%d",
            process.id, source.id, baseline.id, process.chart_id, user.id, len(nodes), len(edges),
        )
        return process

    @classmethod
    def revert_to_default(
        cls,
        user,
        chart_id: str,
        revert_reason: str = "",
    ) -> ManualProcessVersion:
        """
        Revert a chart to its DEFAULT version.

        Creates a NEW editable WORKING version seeded from the AI-generated
        DEFAULT (the DEFAULT itself is never returned or mutated, so it remains
        the permanent baseline). The user can immediately edit the result, and
        because `derived_from` still points at the DEFAULT, they can revert
        again later.
        """
        default = cls.get_default_by_chart_id(chart_id, user=user)
        if not default:
            logger.warning(
                "manual_process_revert_rejected reason=default_not_found chart_id=%s user_id=%s",
                chart_id, user.id,
            )
            raise NotFound(f"No DEFAULT process found for chart {chart_id}")

        process = ManualProcessVersion(
            id=_generate_process_id(),
            user=user,
            chart_id=chart_id,
            process_type="WORKING",
            name=default.name or "Reverted Process",
            description=f"Reverted to DEFAULT from chart {chart_id}",
            domain=default.domain,
            nodes=default.nodes or [],
            edges=default.edges or [],
            created_by_name=user.username,
            edit_metadata={
                "revert_reason": revert_reason,
                "reverted_from_default": default.id,
            },
            derived_from=default,
            previous_version=None,
            immutable=False,
            generated_by=None,
            conversation=default.conversation,
        )
        process.save()
        logger.info(
            "manual_process_reverted process_id=%s default_id=%s chart_id=%s user_id=%s",
            process.id, default.id, chart_id, user.id,
        )
        return process

    @classmethod
    def delete_process(cls, process_id: str, user=None) -> bool:
        """Delete a WORKING process (DEFAULT cannot be deleted)."""
        process = cls.get_by_id(process_id, user=user)
        if not process:
            raise NotFound("Process not found")
        # The DEFAULT is the permanent AI baseline that revert depends on, so it
        # still can't be deleted. WORKING versions are freely deletable.
        if process.process_type == "DEFAULT":
            logger.warning(
                "manual_process_delete_rejected reason=default_process process_id=%s user_id=%s",
                process.id, user.id,
            )
            raise PermissionDenied("Cannot delete DEFAULT process.")
        chart_id = process.chart_id
        process.delete()
        logger.info(
            "manual_process_deleted process_id=%s chart_id=%s user_id=%s",
            process_id, chart_id, user.id,
        )
        return True
