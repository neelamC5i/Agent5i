"""
Upload service — blob storage, document synthesis, and session management.

Provides:
  - Blob I/O: upload_to_blob, download_from_blob, delete_doc_blob
  - Synthesis: synthesize parsed documents into a single blueprint
  - UploadService: Django-level session & document lifecycle

Uploaded files are stored as blobs named
``planner/<user_id>/<session_id>/<doc_id>.<ext>`` in the Azure Blob Storage
container configured by ``AZURE_STORAGE_CONTAINER_NAME``. The value persisted
in ``UploadedDocument.file_path`` is exactly that blob name, so it is portable
across processes and restarts and needs no remapping.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction
from django.utils import timezone as dj_timezone
from rest_framework.exceptions import NotFound, ValidationError
from planner.models import (
    Conversation,
    ParseJob,
    UploadedDocument,
    UploadIdempotencyKey,
    UploadSession,
)
from planner.services.chat_graph import DEFAULT_DOMAIN, SUPPORTED_DOMAINS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

UPLOAD_MAX_FILES_PER_REQUEST = 10
UPLOAD_MAX_FILES_PER_SESSION = 20

MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB

# How long an upload idempotency key stays useful. Retries of the same upload
# realistically happen within minutes; after this window the row is dead weight,
# so we periodically purge to keep the table from growing without bound.
IDEMPOTENCY_KEY_TTL_DAYS = getattr(
    settings, "PLANNER_IDEMPOTENCY_KEY_TTL_DAYS", 7
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_SAFE_EXT = re.compile(r"^[A-Za-z0-9]{0,16}$")


def purge_expired_idempotency_keys(ttl_days: int = IDEMPOTENCY_KEY_TTL_DAYS) -> int:
    """Delete idempotency keys older than ``ttl_days``. Returns rows removed.

    Idempotency keys never expired, so the table grew unbounded. Call this
    periodically (e.g. from the parse-worker startup sweep) to reclaim space.
    """
    cutoff = dj_timezone.now() - timedelta(days=ttl_days)
    deleted, _ = UploadIdempotencyKey.objects.filter(created_at__lt=cutoff).delete()
    if deleted:
        logger.info("purged %d expired upload idempotency key(s)", deleted)
    return deleted


# ---------------------------------------------------------------------------
# Azure Blob Storage layer
# ---------------------------------------------------------------------------


def _get_container_client():
    """Return the Azure Blob container client for planner uploads.

    Reuses the same credentials and container as user_files.azure_storage.
    """
    from user_files.azure_storage import _container_client
    return _container_client()


def _blob_name(user_id: str, session_id: str, doc_id: str, extension: Optional[str] = None) -> str:
    """Return the blob name 'planner/<user_id>/<session_id>/<doc_id>.<ext>'.

    This is the value stored in ``UploadedDocument.file_path`` and is used
    verbatim for download/exists/delete.
    """
    # Validate components to prevent path traversal or injection
    if not user_id or not _SAFE_ID.match(str(user_id)):
        raise ValueError(f"invalid user_id: must match {_SAFE_ID.pattern}")
    if not session_id or not _SAFE_ID.match(str(session_id)):
        raise ValueError(f"invalid session_id: must match {_SAFE_ID.pattern}")
    if not doc_id or not _SAFE_ID.match(str(doc_id)):
        raise ValueError(f"invalid doc_id: must match {_SAFE_ID.pattern}")
    ext = (extension or "").lstrip(".").lower()
    if ext and not _SAFE_EXT.match(ext):
        raise ValueError(f"invalid extension: {extension!r}")

    leaf = f"{session_id}/{doc_id}.{ext}" if ext else f"{session_id}/{doc_id}"
    return f"planner/{user_id}/{leaf}"


def upload_to_blob(user_id: str, session_id: str, doc_id: str, extension: Optional[str], content: bytes) -> str:
    """Upload file content to Azure Blob Storage and return the blob name.

    The blob name is the portable key persisted on the document; it survives
    across processes and restarts and needs no remapping.
    """
    name = _blob_name(user_id, session_id, doc_id, extension)
    container = _get_container_client()
    container.upload_blob(name=name, data=content, overwrite=True)
    logger.info(
        "upload_blob_completed blob_name=%s session_id=%s document_id=%s size_bytes=%d",
        name, session_id, doc_id, len(content),
    )
    return name


def download_from_blob(blob_name: str) -> Optional[bytes]:
    """Download a blob's content. Returns None if the blob does not exist."""
    from azure.core.exceptions import ResourceNotFoundError

    container = _get_container_client()
    try:
        blob = container.get_blob_client(blob_name)
        return blob.download_blob().readall()
    except ResourceNotFoundError:
        logger.warning("upload_blob_not_found operation=download blob_name=%s", blob_name)
        return None


def download_for_parsing(blob_name: str) -> Path:
    """Download a stored artifact to a fresh OS temp file for parsing.

    The caller owns the returned path and must delete it once parsing is done.
    Raises ``FileNotFoundError`` for missing blobs.
    """
    from azure.core.exceptions import ResourceNotFoundError

    container = _get_container_client()
    suffix = Path(blob_name).suffix
    fd = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp_path = Path(fd.name)
    try:
        logger.debug("upload_blob_download_started blob_name=%s", blob_name)
        blob = container.get_blob_client(blob_name)
        downloader = blob.download_blob()
        downloader.readinto(fd)
    except ResourceNotFoundError as exc:
        fd.close()
        tmp_path.unlink(missing_ok=True)
        logger.warning("upload_blob_not_found operation=parse_download blob_name=%s", blob_name)
        raise FileNotFoundError(f"blob not found: {blob_name}") from exc
    except Exception:
        fd.close()
        tmp_path.unlink(missing_ok=True)
        logger.exception("upload_blob_download_failed blob_name=%s", blob_name)
        raise
    else:
        fd.close()
        logger.debug("upload_blob_download_completed blob_name=%s", blob_name)
        return tmp_path


def delete_doc_blob(blob_name: str) -> None:
    """Best-effort delete of a stored blob. Never raises into the API path."""
    from azure.core.exceptions import ResourceNotFoundError

    if not blob_name:
        return
    container = _get_container_client()
    try:
        container.delete_blob(blob_name)
    except ResourceNotFoundError:
        logger.debug("upload_blob_delete_skipped reason=not_found blob_name=%s", blob_name)
    except Exception:
        logger.warning("upload_blob_delete_failed blob_name=%s", blob_name, exc_info=True)
    else:
        logger.info("upload_blob_deleted blob_name=%s", blob_name)


# ---------------------------------------------------------------------------
# Document Synthesis
# ---------------------------------------------------------------------------


def synthesize(documents: List[Dict[str, Any]], domain: str = "") -> Dict[str, Any]:
    """Merge one or more parsed document ``extracted`` payloads into a single
    canonical AS-IS blueprint.

    Thin back-compat wrapper that delegates to
    ``upload_pipeline.synthesizer.synthesize`` so there is a single merge
    implementation (lifecycle bookends, canonical node shape, prompt-injection
    denylist). Each item in ``documents`` is an ``UploadedDocument.extracted``
    dict with top-level ``nodes``/``edges``/``unclear``/``source``/
    ``process_name``/``swimlanes`` keys (the legacy ``{"blueprint": ...}``
    wrapper is unwrapped for callers that still pass it).
    """
    from planner.services.upload_pipeline.synthesizer import synthesize as _synthesize

    extracted = [d.get("blueprint", d) if isinstance(d, dict) else d for d in (documents or [])]
    return _synthesize(extracted, domain or None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_hash_like_filename(filename: str) -> bool:
    """Check if filename looks like a hash or UUID."""
    base = Path(filename).stem.strip()
    if not base:
        return False
    if re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
        base,
    ):
        return True
    cleaned = re.sub(r"[\s_-]+", "", base)
    return bool(len(cleaned) >= 12 and re.fullmatch(r"[0-9a-fA-F]+", cleaned))


def _build_seed_message(
    blueprint: Dict[str, Any],
    parsed_docs: List["UploadedDocument"],
    questions: List[str],
) -> str:
    """Build the first assistant message shown in chat after synthesis.

    Mirrors the OLD upload_pipeline.session_synthesis._build_seed_message: it
    summarizes what was extracted into the AS-IS blueprint and surfaces the
    first clarifying question, or — when extraction yielded no nodes —
    explains per file what went wrong and invites the user to describe the
    process.
    """
    from planner.services.upload_pipeline.synthesizer import unclear_text

    nodes = blueprint.get("nodes") or []
    edges = blueprint.get("edges") or []
    file_lines = "\n".join(
        f"- {d.filename} ({d.doc_type})" for d in parsed_docs
    )

    if not nodes:
        parts = [
            f"I tried to import your {len(parsed_docs)} document(s) but couldn't "
            "extract a process map automatically:",
            "",
            file_lines,
            "",
        ]
        per_file_notes: List[str] = []
        for doc in parsed_docs:
            extracted = doc.extracted if isinstance(doc.extracted, dict) else {}
            unclear = extracted.get("unclear") or []
            notes = [unclear_text(u) for u in unclear]
            notes = [n for n in notes if n]
            if notes:
                per_file_notes.append(f"- **{doc.filename}**: " + "; ".join(notes))
        if per_file_notes:
            parts.append("**What went wrong:**")
            parts.extend(per_file_notes)
            parts.append("")
        parts.append(
            "No problem — let's build the AS-IS together. Could you describe "
            "the first step in this process?"
        )
        return "\n".join(parts)

    swimlanes = sorted({n.get("swimlane") for n in nodes if n.get("swimlane")})
    parts = [
        f"I've imported your {len(parsed_docs)} document(s) into an AS-IS blueprint:",
        "",
        file_lines,
        "",
        f"**What I extracted:** {len(nodes)} steps, {len(edges)} connections"
        + (
            f", {len(swimlanes)} swimlane(s) ({', '.join(swimlanes)})"
            if swimlanes
            else ""
        )
        + ".",
    ]

    if questions:
        parts.append("")
        parts.append(
            "Before we move on, I have a few clarifying questions to make sure "
            "I got everything right:"
        )
        parts.append("")
        parts.append(f"**1.** {questions[0]}")
    else:
        parts.append("")
        parts.append(
            "The blueprint looks complete. If anything looks off you can keep "
            "editing it here, or click **Enhance the process map** to continue."
        )

    return "\n".join(parts)


def _classify_doc_type(filename: str, mime_type: str) -> str:
    """Classify the document type from filename/mime."""
    ext = Path(filename).suffix.lower()
    type_map = {
        ".pdf": "pdf",
        ".png": "image",
        ".jpg": "image",
        ".jpeg": "image",
        ".gif": "image",
        ".webp": "image",
        ".bpmn": "bpmn",
        # Many BPMN tools export with a generic .xml extension; route it to the
        # (content-based) BPMN parser, which returns empty cleanly if the XML
        # isn't BPMN. Matches the OLD dispatcher's _EXT_MAP ("xml": "bpmn").
        ".xml": "bpmn",
        ".vsdx": "vsdx",
    }
    if ext in type_map:
        return type_map[ext]
    if ext == ".csv":
        return "celonis_csv"
    if ext in (".xlsx", ".xls"):
        return "celonis_xlsx"
    if ext == ".json":
        return "celonis_json"
    # Fallback on mime (for browsers that drop the extension). Mirrors the OLD
    # dispatcher.classify mime branch.
    m = (mime_type or "").lower()
    if m:
        if "pdf" in m:
            return "pdf"
        if m.startswith("image/"):
            return "image"
        if "bpmn" in m or m in ("application/xml", "text/xml"):
            return "bpmn"
        if "visio" in m or m.endswith("vnd.ms-visio.drawing"):
            return "vsdx"
        if m == "text/csv":
            return "celonis_csv"
        if m == "application/json":
            return "celonis_json"
        if "spreadsheetml" in m:
            return "celonis_xlsx"
    return "pdf"  # default


# ---------------------------------------------------------------------------
# Service class
# ---------------------------------------------------------------------------


class UploadService:
    """Manages upload sessions and document lifecycle."""

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    @staticmethod
    def create_session(user, domain: str = "") -> UploadSession:
        """Create a new upload session."""
        if domain and domain not in SUPPORTED_DOMAINS:
            raise ValidationError(f"Invalid domain: {domain}")
        session = UploadSession.objects.create(user=user, domain=domain or "")
        logger.info(
            "upload_session_created session_id=%s user_id=%s domain=%s",
            session.id, user.id, session.domain or DEFAULT_DOMAIN,
        )
        return session

    @staticmethod
    def get_session(session_id, user) -> UploadSession:
        """Get session by ID scoped to user."""
        try:
            return UploadSession.objects.get(id=session_id, user=user)
        except UploadSession.DoesNotExist:
            raise NotFound("Upload session not found")

    # ------------------------------------------------------------------
    # File upload
    # ------------------------------------------------------------------

    @classmethod
    def upload_files(
        cls,
        session: UploadSession,
        user,
        files: List[UploadedFile],
        domain: str = "",
        idempotency_key: str = "",
    ) -> List[UploadedDocument]:
        """
        Upload one or more files into a session.
        Creates UploadedDocument and ParseJob rows for each file.
        """
        existing_count = session.documents.count()
        logger.info(
            "upload_files_started session_id=%s user_id=%s file_count=%d existing_count=%d idempotent=%s",
            session.id, user.id, len(files), existing_count, bool(idempotency_key),
        )

        if len(files) > UPLOAD_MAX_FILES_PER_REQUEST:
            raise ValidationError(
                f"Too many files. Maximum is {UPLOAD_MAX_FILES_PER_REQUEST} per request."
            )
        if existing_count + len(files) > UPLOAD_MAX_FILES_PER_SESSION:
            raise ValidationError(
                f"Too many files in session. Maximum is {UPLOAD_MAX_FILES_PER_SESSION}."
            )

        # Resolve domain
        if domain and domain not in SUPPORTED_DOMAINS:
            raise ValidationError(f"Invalid domain: {domain}")
        if session.domain and domain and domain != session.domain:
            raise ValidationError(
                f"Domain mismatch. Session domain is '{session.domain}'."
            )
        if not session.domain and domain:
            session.domain = domain
            session.save(update_fields=["domain", "updated_at"])

        documents = []
        for file in files:
            # Reject oversize files before reading/hashing so a large upload
            # can't tie up memory or the parser. Mirrors the OLD backend's
            # per-file size guard (api/upload.py returned HTTP 413).
            if file.size and file.size > MAX_FILE_BYTES:
                raise ValidationError(
                    f"File '{file.name}' exceeds the "
                    f"{MAX_FILE_BYTES // (1024 * 1024)} MB limit."
                )

            # Compute SHA-256
            hasher = hashlib.sha256()
            for chunk in file.chunks():
                hasher.update(chunk)
            content_sha256 = hasher.hexdigest()
            file.seek(0)

            # Scope the idempotency key per file so a single request carrying
            # several files (which all share one Idempotency-Key header) does
            # not collapse to the first file. A true retry of the same request
            # replays identical (key, content) pairs and still dedupes.
            effective_key = f"{idempotency_key}:{content_sha256}" if idempotency_key else ""

            # Idempotency check
            if effective_key:
                existing = UploadIdempotencyKey.objects.filter(
                    user=user, session=session, key=effective_key
                ).first()
                if existing:
                    doc = UploadedDocument.objects.filter(id=existing.doc_id).first()
                    if doc:
                        logger.info(
                            "upload_file_deduplicated session_id=%s document_id=%s reason=idempotency_key",
                            session.id, doc.id,
                        )
                        documents.append(doc)
                        continue

            # Duplicate content check
            dup = session.documents.filter(content_sha256=content_sha256).first()
            if dup:
                logger.info(
                    "upload_file_deduplicated session_id=%s document_id=%s reason=content_hash",
                    session.id, dup.id,
                )
                documents.append(dup)
                continue

            # Determine doc type
            mime_type = getattr(file, "content_type", "") or ""
            doc_type = _classify_doc_type(file.name, mime_type)

            # Read file content
            file_content = file.read()
            file.seek(0)

            # Determine extension for blob naming
            ext = Path(file.name).suffix.lstrip(".").lower() if file.name else ""

            # Create doc first to get doc.id for the blob name
            doc = UploadedDocument.objects.create(
                session=session,
                user=user,
                filename=file.name,
                mime_type=mime_type,
                size_bytes=file.size,
                file_path="",  # will be set after upload
                content_sha256=content_sha256,
                doc_type=doc_type,
                status="queued",
            )

            # Upload to Azure Blob Storage
            blob_name = upload_to_blob(
                user_id=str(user.id),
                session_id=str(session.id),
                doc_id=str(doc.id),
                extension=ext,
                content=file_content,
            )
            # The blob name is the portable key persisted on the document; it
            # survives across processes and restarts and needs no remapping.
            doc.file_path = blob_name
            doc.save(update_fields=["file_path"])

            # Create parse job
            ParseJob.objects.create(
                document=doc,
                session=session,
                user=user,
                status="pending",
            )
            logger.info(
                "upload_document_queued session_id=%s document_id=%s doc_type=%s size_bytes=%s",
                session.id, doc.id, doc_type, file.size,
            )

            # Record idempotency. Two identical retries can race past the
            # .first() check above and both create a doc; the unique constraint
            # on (user, session, key) lets exactly one win here. The loser
            # discards its just-created doc/parse job and returns the winner's
            # doc, so a retry never yields a duplicate.
            if effective_key:
                try:
                    with transaction.atomic():
                        UploadIdempotencyKey.objects.create(
                            user=user,
                            session=session,
                            key=effective_key,
                            doc_id=doc.id,
                        )
                except IntegrityError:
                    winner = UploadIdempotencyKey.objects.filter(
                        user=user, session=session, key=effective_key
                    ).first()
                    # Best-effort cleanup of this request's losing duplicate.
                    losing_doc_id = doc.id
                    doc.delete()  # cascades to its ParseJob
                    logger.warning(
                        "upload_idempotency_race_resolved session_id=%s losing_document_id=%s winner_document_id=%s",
                        session.id, losing_doc_id, winner.doc_id if winner else None,
                    )
                    winner_doc = (
                        UploadedDocument.objects.filter(id=winner.doc_id).first()
                        if winner else None
                    )
                    if winner_doc:
                        documents.append(winner_doc)
                    continue

            documents.append(doc)

        # Update session status
        if session.status == "pending":
            previous_status = session.status
            session.status = "parsing"
            session.save(update_fields=["status", "updated_at"])
            logger.info(
                "upload_session_status_changed session_id=%s from_status=%s to_status=%s",
                session.id, previous_status, session.status,
            )

        # Kick off background parsing of the newly created ParseJob rows. The
        # source ran an async worker loop for this; here we drain the queue on a
        # daemon thread so the upload response returns immediately and the client
        # polls session status until it reaches "ready_to_synthesize".
        from planner.services.parse_worker import dispatch_session_parsing
        dispatch_session_parsing(session)

        logger.info(
            "upload_files_completed session_id=%s returned_document_count=%d",
            session.id, len(documents),
        )

        return documents

    # ------------------------------------------------------------------
    # Delete document
    # ------------------------------------------------------------------

    @staticmethod
    def delete_document(session: UploadSession, doc_id, user) -> None:
        """Remove a queued/failed doc from a session."""
        try:
            doc = UploadedDocument.objects.get(
                id=doc_id, session=session, user=user
            )
        except UploadedDocument.DoesNotExist:
            raise NotFound("Document not found")

        if doc.status not in ("queued", "failed"):
            logger.warning(
                "upload_document_delete_rejected session_id=%s document_id=%s status=%s",
                session.id, doc.id, doc.status,
            )
            raise ValidationError(
                "Can only delete documents in 'queued' or 'failed' status."
            )
        delete_doc_blob(doc.file_path)
        doc.delete()
        logger.info(
            "upload_document_deleted session_id=%s document_id=%s user_id=%s",
            session.id, doc_id, user.id,
        )

    # ------------------------------------------------------------------
    # Synthesis trigger
    # ------------------------------------------------------------------

    @classmethod
    def synthesize_session(cls, session: UploadSession, user) -> dict:
        """
        Trigger synthesis for a session once all docs are parsed.
        Returns synthesis result metadata.
        """
        # Check all docs are parsed or failed
        docs = session.documents.all()
        logger.info(
            "upload_synthesis_started session_id=%s user_id=%s document_count=%d domain=%s",
            session.id, user.id, docs.count(), session.domain or DEFAULT_DOMAIN,
        )
        if not docs.exists():
            raise ValidationError("No documents in session")

        pending = docs.filter(status__in=["queued", "parsing"])
        if pending.exists():
            raise ValidationError(
                "Cannot synthesize: documents still being parsed."
            )

        parsed_docs = docs.filter(status="parsed")
        if not parsed_docs.exists():
            raise ValidationError("No successfully parsed documents to synthesize.")

        # Collect parsed blueprints from documents
        parsed_blueprints = []
        for doc in parsed_docs:
            if doc.extracted and isinstance(doc.extracted, dict):
                parsed_blueprints.append(doc.extracted)

        # Run synthesis via the upload_pipeline synthesizer so the output carries
        # lifecycle bookends + the canonical node shape (type/kind/swimlane/
        # decision_point). parsed_blueprints are each a doc.extracted dict whose
        # top-level keys (nodes/edges/unclear/source/process_name/swimlanes)
        # match what the synthesizer expects.
        from planner.services.upload_pipeline.synthesizer import (
            collect_unclear_notes,
            synthesize as synthesize_blueprint,
        )
        from planner.services.upload_pipeline.gap_detector import detect_gaps

        merged_blueprint = synthesize_blueprint(
            parsed_blueprints, session.domain or DEFAULT_DOMAIN
        )

        # Derive clarifying questions from the merged blueprint + parser-flagged
        # unclear notes. These seed the chat refinement loop's upload-discovery
        # queue (consumed by response_generator via pending_clarifications).
        unclear_notes = collect_unclear_notes(parsed_blueprints)
        questions = detect_gaps(merged_blueprint, unclear_notes)

        # Create a conversation seeded with the synthesized blueprint. We do NOT
        # pass an initial_message — that would persist a bogus "user" turn. The
        # session begins with an assistant seed message describing what was
        # extracted (mirrors the OLD session_synthesis flow), added below.
        from planner.services.conversation_manager import ConversationManager

        conversation = ConversationManager.create_conversation(
            user=user,
            domain=session.domain or DEFAULT_DOMAIN,
            initial_message=None,
        )

        # Seed the first assistant message so the chat opens with a summary of
        # the imported blueprint and the first clarifying question.
        seed_message = _build_seed_message(merged_blueprint, list(parsed_docs), questions)
        ConversationManager.add_message(conversation, "assistant", seed_message)
        if merged_blueprint.get("name"):
            ConversationManager.rename_conversation(
                conversation, str(merged_blueprint["name"])[:50]
            )

        # Seed conversation state with the blueprint
        from planner.services.chat_graph.state import init_conversation_state

        cs = init_conversation_state(session.domain or DEFAULT_DOMAIN)
        cs["current_blueprint"] = merged_blueprint
        cs["blueprint_generated"] = True
        cs["upload_discovery_active"] = True
        cs["phase"] = "refinement"

        # Seed the clarification queue consumed by the chat response_generator's
        # upload-discovery branch. ``pending_clarifications`` is the FIFO list it
        # pops from; ``clarify_question`` mirrors the first question for any
        # consumer that reads the single-question slot.
        cs["pending_clarifications"] = questions
        cs["clarify_question"] = questions[0] if questions else None

        # Seed the tracker from the synthesized artifacts so the buckets show a
        # meaningful baseline (and the Reimagine gate can unlock) the moment the
        # user lands on /chat, instead of starting at 0% / 0% / 0%. Runs the
        # async scorer the same way ReimaginationService runs its graph from the
        # sync Django view path. On failure the seeder returns an empty tracker.
        from planner.services.chat_graph.tracker_seeder import (
            seed_tracker_from_synthesis,
        )
        from planner.services.chat_graph.state import new_empty_tracker

        # Crash-isolate seeding (mirrors the OLD session_synthesis try/except):
        # an LLM/scoring failure must NOT abort synthesis. If we let it
        # propagate, the gating block below and the blueprint/state persistence
        # never run, leaving the conversation without can_reimagine — which the
        # client then defaults to an *enabled* Enhance button. Falling back to
        # an empty (0%) tracker keeps the gate locked, which is the safe default.
        seeded_tracker, seeded_pct = new_empty_tracker(), 0.0
        loop = asyncio.new_event_loop()
        try:
            seeded_tracker, seeded_pct = loop.run_until_complete(
                seed_tracker_from_synthesis(
                    blueprint=merged_blueprint,
                    extracted_payloads=parsed_blueprints,
                    domain=session.domain or DEFAULT_DOMAIN,
                )
            )
        except Exception:
            logger.exception(
                "[upload] tracker seeding failed for session=%s; falling back "
                "to empty tracker (Enhance gate stays locked)",
                session.id,
            )
        finally:
            loop.close()

        cs["tracker"] = seeded_tracker
        cs["completion_percentage"] = seeded_pct

        # Persist the gating flags into conversation_state so the conversation-
        # detail load (which returns conversation_state verbatim) drives the
        # Enhance / Regenerate buttons correctly on first landing — before any
        # chat turn refreshes them. The OLD backend persisted these via
        # output_node._refresh_completion; synthesis here must seed them too,
        # otherwise the client has no can_reimagine value and may default the
        # Enhance button to enabled even though the buckets are below 50%.
        from planner.services.chat_graph.state import (
            compute_generation_gating,
            compute_reimagine_gating,
        )

        gen_gating = compute_generation_gating(cs)
        reimagine_gating = compute_reimagine_gating(cs)
        cs["can_generate"] = gen_gating["can_generate"]
        cs["blocking_reason"] = gen_gating.get("blocking_reason")
        cs["can_reimagine"] = reimagine_gating["can_reimagine"]
        cs["reimagine_blocking_reason"] = reimagine_gating.get("reimagine_blocking_reason")
        # If buckets seeded below threshold, stay in upload-discovery so replies
        # drive tracker scoring + dimension-targeted questions (mirrors OLD
        # session_synthesis). Recompute rather than trusting the hard-coded True
        # above, so a richly-seeded upload can skip discovery immediately.
        cs["upload_discovery_active"] = not reimagine_gating["can_reimagine"]

        # Persist the blueprint to the model field (not just conversation_state).
        # ConversationDetailSerializer / ConversationSummarySerializer expose the
        # top-level current_blueprint / has_blueprint from this column — the
        # frontend reads it to decide whether to render the process map vs. a
        # bare chat screen. update_state only writes conversation_state, so
        # without this the map never appears after "Build". This also flips
        # conversation_state's blueprint flags via update_blueprint, after which
        # we layer the synthesis state on top.
        conversation = ConversationManager.update_blueprint(
            conversation, merged_blueprint
        )
        ConversationManager.update_state(conversation, cs)

        session.conversation = conversation
        session.status = "synthesized"
        session.synthesized_at = dj_timezone.now()
        session.save(update_fields=[
            "conversation", "status", "synthesized_at", "updated_at",
        ])

        # NOTE: blueprint-embedding ingestion is intentionally not enqueued. The
        # source's vector-index writer (AzureSearchManager.upsert_chunks) and its
        # reader (search_workflows) were both dropped during migration — nothing in
        # this codebase consumes embedded blueprints, so an EmbeddingJob would only
        # accumulate "pending" rows with no drainer. The EmbeddingJob model is kept
        # (no schema change) in case ingestion is reintroduced later.

        node_count = len(merged_blueprint.get("nodes", []))
        edge_count = len(merged_blueprint.get("edges", []))

        logger.info(
            "upload_synthesis_completed session_id=%s conversation_id=%s node_count=%d edge_count=%d clarification_count=%d completion_percentage=%.1f can_reimagine=%s",
            session.id, conversation.id, node_count, edge_count, len(questions),
            seeded_pct, reimagine_gating["can_reimagine"],
        )

        return {
            "session_id": str(session.id),
            "conversation_id": str(conversation.id),
            "blueprint_node_count": node_count,
            "blueprint_edge_count": edge_count,
            "clarifications_pending": len(questions),
            "first_clarification": questions[0] if questions else None,
        }
