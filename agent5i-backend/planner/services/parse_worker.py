"""
Background driver for the ParseJob outbox queue.

The source codebase ran an async worker loop (FastAPI startup task) to drain the
parse-job queue. That driver was not migrated. This module restores it for the
Django/ASGI app using daemon threads — the same pattern already used by
``suggestion_service._spawn_background_refresh`` and ``gunicorn.conf.py``.

Flow:
    UploadService.upload_files creates ParseJob rows (status="pending") and calls
    ``dispatch_session_parsing(session)``, which spawns a daemon thread that
    drains the session's pending jobs. ``sweep_stalled_and_pending`` runs once at
    app startup (planner.apps) to recover jobs left behind by a worker restart.

Multi-worker safety: there are 3 uvicorn workers. ``claim_next_parse_job`` uses
``select_for_update(skip_locked=True)`` (PostgreSQL) so concurrent claimers never
grab the same job.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta
from typing import Optional, Set

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone as dj_timezone

from planner.models import ParseJob, UploadSession
from planner.services.file_parsers import run_parse_job

logger = logging.getLogger(__name__)

# A job stuck "in_progress" longer than this is assumed dead (its worker/thread
# died mid-run) and is requeued on the next startup sweep. Configurable because
# a large PDF can legitimately parse for 15-20 min through the Azure VLM
# pipeline; the old fixed 10 min requeued such jobs mid-flight, restarting them.
STALLED_AFTER_MINUTES = getattr(
    settings, "PLANNER_PARSE_STALLED_AFTER_MINUTES", 30
)

# Upper bound on how long a drain thread will sleep waiting for a transient
# retry's backoff window to elapse. The startup sweep is only-at-startup, so the
# dispatch thread must itself wait out the backoff or a deferred retry would sit
# until the next restart. Bounded so a long-capped backoff (5 min) can't pin a
# thread indefinitely; anything past this is left for the next dispatch/sweep.
PARSE_RETRY_MAX_WAIT_SECONDS = getattr(
    settings, "PLANNER_PARSE_RETRY_MAX_WAIT_SECONDS", 60
)


# ---------------------------------------------------------------------------
# Claiming
# ---------------------------------------------------------------------------


def claim_next_parse_job(session_id=None) -> Optional[ParseJob]:
    """Atomically claim the oldest pending ParseJob and mark it in_progress.

    Returns the claimed job (status already set to "in_progress", attempts
    incremented) or None if nothing is claimable. ``select_for_update(
    skip_locked=True)`` makes this safe across concurrent workers/threads.
    """
    now = dj_timezone.now()
    with transaction.atomic():
        qs = (
            ParseJob.objects.select_for_update(skip_locked=True)
            .filter(status="pending")
            # A job requeued after a transient failure carries a next_retry_at in
            # the future; skip it until its backoff window has elapsed. NULL means
            # immediately claimable (first attempt or never-retried).
            .filter(Q(next_retry_at__isnull=True) | Q(next_retry_at__lte=now))
            .order_by("created_at")
        )
        if session_id is not None:
            qs = qs.filter(session_id=session_id)
        job = qs.first()
        if job is None:
            return None
        job.attempts += 1
        job.status = "in_progress"
        job.next_retry_at = None
        job.save(update_fields=["attempts", "status", "next_retry_at", "updated_at"])
        logger.info(
            "parse_job_claimed job_id=%s session_id=%s document_id=%s attempt=%d",
            job.id, job.session_id, job.document_id, job.attempts,
        )
        return job


# ---------------------------------------------------------------------------
# Draining
# ---------------------------------------------------------------------------


def _seconds_until_next_retry(session_id=None) -> Optional[float]:
    """Seconds until the soonest deferred pending job becomes claimable.

    Returns None if no pending job is waiting on a future next_retry_at (i.e.
    the queue is genuinely drained). Used to decide whether the drain loop
    should wait out a retry backoff instead of exiting.
    """
    qs = ParseJob.objects.filter(status="pending", next_retry_at__isnull=False)
    if session_id is not None:
        qs = qs.filter(session_id=session_id)
    soonest = qs.order_by("next_retry_at").values_list("next_retry_at", flat=True).first()
    if soonest is None:
        return None
    return (soonest - dj_timezone.now()).total_seconds()


def drain_pending_jobs(session_id=None) -> int:
    """Claim and process pending jobs until none remain claimable.

    Rolls up the status of every session touched. Returns the number of jobs
    processed. Each job's own errors are handled inside ``run_parse_job``; an
    unexpected failure here is logged and breaks the loop so we don't spin.
    """
    processed = 0
    touched_sessions: Set = set()
    while True:
        job = claim_next_parse_job(session_id)
        if job is None:
            # Nothing claimable right now. A job may merely be deferred by retry
            # backoff — wait out a short window and retry rather than exiting and
            # leaving it stranded until the next restart sweep.
            wait = _seconds_until_next_retry(session_id)
            if wait is not None and wait <= PARSE_RETRY_MAX_WAIT_SECONDS:
                logger.debug(
                    "parse_queue_waiting_for_retry session_id=%s wait_seconds=%.2f",
                    session_id, max(wait, 0.1),
                )
                time.sleep(max(wait, 0.1))
                continue
            break
        touched_sessions.add(job.session_id)
        try:
            run_parse_job(job)
        except Exception:
            # run_parse_job handles its own failure paths; reaching here means
            # something unexpected. Don't let it wedge the loop.
            logger.exception("drain_pending_jobs: run_parse_job crashed job=%s", job.id)
            break
        processed += 1

    for sid in touched_sessions:
        try:
            session = UploadSession.objects.get(id=sid)
        except UploadSession.DoesNotExist:
            continue
        rollup_session_status(session)

    logger.info(
        "parse_queue_drain_completed session_id=%s processed_count=%d touched_session_count=%d",
        session_id, processed, len(touched_sessions),
    )
    return processed


# ---------------------------------------------------------------------------
# Dispatch (called from the upload request path)
# ---------------------------------------------------------------------------


def dispatch_session_parsing(session: UploadSession) -> None:
    """Spawn a daemon thread that drains the session's pending parse jobs.

    Mirrors ``suggestion_service._spawn_background_refresh``: the thread closes
    its thread-local DB connection on exit so background work doesn't leak
    connections.
    """
    session_id = session.id
    logger.info("parse_dispatch_started session_id=%s", session_id)

    def _runner():
        try:
            drain_pending_jobs(session_id)
        except Exception:
            logger.exception("parse dispatch thread failed for session=%s", session_id)
        finally:
            connection.close()

    threading.Thread(target=_runner, name=f"parse-{session_id}", daemon=True).start()


# ---------------------------------------------------------------------------
# Session status rollup
# ---------------------------------------------------------------------------


def rollup_session_status(session: UploadSession) -> None:
    """Advance session status based on its documents' parse outcomes.

    Lifecycle: parsing → ready_to_synthesize (some doc parsed) | failed (all failed).
    Leaves the session untouched while any doc is still queued/parsing, or once it
    has already moved past parsing (synthesized, etc.).
    """
    if session.status not in ("pending", "parsing"):
        return

    statuses = list(session.documents.values_list("status", flat=True))
    if not statuses:
        return
    if any(s in ("queued", "parsing") for s in statuses):
        return  # still in flight

    new_status = "ready_to_synthesize" if any(s == "parsed" for s in statuses) else "failed"
    if session.status != new_status:
        previous_status = session.status
        session.status = new_status
        session.save(update_fields=["status", "updated_at"])
        logger.info(
            "upload_session_status_changed session_id=%s from_status=%s to_status=%s document_count=%d",
            session.id, previous_status, new_status, len(statuses),
        )


# ---------------------------------------------------------------------------
# Startup recovery
# ---------------------------------------------------------------------------


def sweep_stalled_and_pending() -> None:
    """Recover orphaned jobs after a restart, then drain everything pending.

    1. Requeue jobs stuck "in_progress" past STALLED_AFTER_MINUTES (their thread
       died mid-run).
    2. Drain all pending jobs (covers requeued retries and jobs whose dispatch
       thread never ran because the worker died right after upload).
    3. Purge expired upload idempotency keys so that table doesn't grow forever.
    """
    logger.info(
        "parse_startup_sweep_started stalled_after_minutes=%d",
        STALLED_AFTER_MINUTES,
    )
    cutoff = dj_timezone.now() - timedelta(minutes=STALLED_AFTER_MINUTES)
    stalled = ParseJob.objects.filter(status="in_progress", updated_at__lt=cutoff)
    requeued = stalled.update(
        status="pending", last_error_kind="transient", updated_at=dj_timezone.now()
    )
    if requeued:
        logger.warning("startup sweep requeued %d stalled parse job(s)", requeued)

    # Reclaim space from idempotency keys whose retry window has long passed.
    try:
        from planner.services.upload_service import purge_expired_idempotency_keys

        purge_expired_idempotency_keys()
    except Exception:
        logger.exception("startup sweep: idempotency key purge failed")

    processed = drain_pending_jobs()
    if processed:
        logger.info("startup sweep drained %d pending parse job(s)", processed)
    logger.info(
        "parse_startup_sweep_completed requeued_count=%d processed_count=%d",
        requeued, processed,
    )
