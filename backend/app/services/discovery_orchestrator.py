from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    DiscoveryCancellationNotAllowedError,
    DiscoveryConcurrencyLimitError,
    DiscoveryJobNotFoundError,
    DiscoveryJobStaleError,
    DiscoveryQuotaExceededError,
)
from app.models.discovery_models import DiscoveryJob
from app.schemas.discovery import DiscoverySearchRequest
from app.scrapers.discovery_service import run_discovery_job

logger = logging.getLogger(__name__)

# ── Lease configuration ───────────────────────────────────────────────────
# Workers refresh the lease every HEARTBEAT_INTERVAL seconds.
# The lease TTL must exceed the maximum expected job duration (max_wait_seconds=300).
CLAIM_TTL_SECONDS = 600  # 10 minutes — double max_wait_seconds of 300
HEARTBEAT_INTERVAL = 30  # seconds between lease refreshes

# Exponential backoff base delays (seconds): attempt 1→2 = 1s, 2→3 = 2s, 3→4 = 4s, …
_RETRY_BASE_DELAY = 1
_MAX_RETRY_DELAY = 60  # cap backoff at 60s
_RETRY_JITTER_FACTOR = 0.1  # 10% jitter


# ── Job lifecycle states ──────────────────────────────────────────────────
PENDING_STATUSES = ("pending", "retry_wait")
ACTIVE_STATUSES = ("pending", "running", "retry_wait")
COMPLETED_STATUSES = ("completed",)
FAILED_STATUSES = ("failed",)
CANCELLED_STATUSES = ("cancelled",)


def job_to_response(job: DiscoveryJob) -> dict[str, object]:
    """Serialize a DiscoveryJob to the public API response shape."""
    return {
        "id": job.id,
        "user_id": job.user_id,
        "category": job.category,
        "keywords": job.keywords,
        "skills": job.skills or [],
        "locations": job.locations or [],
        "remote_preference": job.remote_preference,
        "experience_level": job.experience_level,
        "max_results": job.max_results,
        "source_domains": job.source_domains or [],
        "status": job.status,
        "cancel_requested": job.cancel_requested,
        "total_pages": job.total_pages,
        "completed_pages": job.completed_pages,
        "result_count": job.result_count,
        "credits_used": job.credits_used,
        "error_message": job.error_message or job.last_error,
        "results": job.results or [],
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "completed_at": job.completed_at,
    }


# ── Atomic job claiming ───────────────────────────────────────────────────
def claim_job(session: Session, worker_id: str) -> DiscoveryJob | None:
    """Atomically claim a pending job using SELECT FOR UPDATE SKIP LOCKED.

    Uses a monotonically increasing claim_generation (fencing token) so that
    a worker that re-reads the job after a heartbeat can detect if its claim
    has been superseded by another worker.

    Additionally, a job with `cancel_requested=True` will not be claimed.

    Returns the claimed job, or None if no pending job is available.
    The caller must commit() after modifying the job.
    """
    row = session.execute(
        select(DiscoveryJob)
        .where(
            # Accept pending jobs or retry_wait jobs that are due
            DiscoveryJob.status.in_(PENDING_STATUSES),
            # Reject jobs that have been cancellation-requested
            DiscoveryJob.cancel_requested.is_(False),
            # Retry jobs only once their backoff window has elapsed
            (
                (DiscoveryJob.next_retry_at.is_(None))
                | (DiscoveryJob.next_retry_at <= func.now())
            ),
            # No active claim, or lease expired
            (
                (DiscoveryJob.claimed_by.is_(None))
                | (DiscoveryJob.claim_expires_at < func.now())
            ),
        )
        .order_by(DiscoveryJob.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).first()

    if row is None:
        return None

    job = row[0]
    now = datetime.now(UTC)

    # Increment fencing token on each successful claim
    job.claim_generation += 1
    job.claimed_by = worker_id
    job.claim_expires_at = now + timedelta(seconds=CLAIM_TTL_SECONDS)
    job.status = "running"
    job.started_at = now
    job.next_retry_at = None
    # Each claim starts one execution attempt.
    job.attempt_count += 1

    logger.info(
        "job_claimed job_id=%s worker_id=%s generation=%s attempt=%s",
        job.id,
        worker_id,
        job.claim_generation,
        job.attempt_count,
    )

    session.commit()

    return job


def release_claim(session: Session, job: DiscoveryJob, worker_id: str) -> None:
    """Release a job claim.

    After release, the job status is left as-is (completed/failed/cancelled)
    unless the caller wants to set it back to 'pending' for re-claiming.
    The claim fields (claimed_by, claim_expires_at) are cleared so another
    worker can claim it. claim_generation is preserved monotonicly so that
    older executions cannot become valid again.
    """
    if job.claimed_by != worker_id:
        logger.warning(
            "release_claim_mismatch job_id=%s expected_worker=%s actual_claim=%s",
            job.id,
            worker_id,
            job.claimed_by,
        )
        return

    fresh_job = (
        session.query(DiscoveryJob)
        .filter(DiscoveryJob.id == job.id)
        .with_for_update()
        .one_or_none()
    )
    if (
        fresh_job is None
        or fresh_job.claimed_by != worker_id
        or fresh_job.claim_generation != job.claim_generation
    ):
        logger.warning(
            "release_claim_stale job_id=%s worker_id=%s expected_gen=%s",
            job.id,
            worker_id,
            job.claim_generation,
        )
        return

    fresh_job.claimed_by = None
    fresh_job.claim_expires_at = None
    job.claimed_by = None
    job.claim_expires_at = None
    # Do NOT reset claim_generation to zero — preserve monotonic counter


def _validate_job_fencing(
    session: Session, job_id: str, worker_id: str, expected_gen: int
) -> DiscoveryJob:
    """Database-level fencing validation.

    Re-reads the job from the database with a SELECT FOR UPDATE lock and
    validates that the job is still claimed by this worker with the expected
    claim generation and an unexpired lease.  Raises DiscoveryJobStaleError
    if another worker has re-claimed the job or the lease has expired.

    Returns the freshly-read DiscoveryJob if validation passes.
    """
    fresh_job = session.query(DiscoveryJob).filter(
        DiscoveryJob.id == job_id
    ).with_for_update().one_or_none()

    if fresh_job is None:
        raise DiscoveryJobNotFoundError()

    if fresh_job.claimed_by != worker_id:
        raise DiscoveryJobStaleError(
            f"Job {job_id} is not claimed by worker {worker_id} "
            f"(claimed_by={fresh_job.claimed_by}); another worker has re-claimed it."
        )

    if fresh_job.claim_generation != expected_gen:
        raise DiscoveryJobStaleError(
            f"Job {job_id} claim_generation changed from {expected_gen} "
            f"to {fresh_job.claim_generation}; another worker has superseded the claim."
        )

    if fresh_job.claim_expires_at is not None and fresh_job.claim_expires_at <= datetime.now(UTC):
        raise DiscoveryJobStaleError(
            f"Job {job_id} lease has expired at {fresh_job.claim_expires_at}; "
            "re-claim the job before executing."
        )

    return fresh_job


# ── Job lifecycle operations ──────────────────────────────────────────────
def create_job(
    session: Session, user_id: str, request: DiscoverySearchRequest
) -> DiscoveryJob:
    """Create a new discovery job and initialise it with quota checks."""
    settings = get_settings()

    # Inline quota checks (originally _count_active / _count_created_today)
    active_count = int(
        session.scalar(
            select(func.count())
            .select_from(DiscoveryJob)
            .where(
                DiscoveryJob.user_id == user_id,
                DiscoveryJob.status.in_(ACTIVE_STATUSES),
            )
        )
        or 0
    )
    if active_count >= settings.discovery_max_concurrent_jobs:
        raise DiscoveryConcurrencyLimitError()

    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    created_today_count = int(
        session.scalar(
            select(func.count())
            .select_from(DiscoveryJob)
            .where(
                DiscoveryJob.user_id == user_id,
                DiscoveryJob.created_at >= today,
            )
        )
        or 0
    )
    if created_today_count >= settings.discovery_daily_quota:
        raise DiscoveryQuotaExceededError()

    job = DiscoveryJob(
        id=str(uuid.uuid4()),
        user_id=user_id,
        category=request.category.value,
        keywords=request.keywords,
        skills=request.skills,
        locations=request.locations,
        remote_preference=request.remote_preference.value,
        experience_level=request.experience_level.value
        if request.experience_level
        else None,
        max_results=request.max_results,
        source_domains=request.source_domains,
        status="pending",
        cancel_requested=False,
        attempt_count=0,
        max_attempts=settings.discovery_max_retries,
        next_retry_at=None,
        claimed_by=None,
        claim_expires_at=None,
        claim_generation=0,
        last_error=None,
        results=[],
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def get_job(session: Session, user_id: str, job_id: str) -> DiscoveryJob:
    job = session.scalar(
        select(DiscoveryJob).where(
            DiscoveryJob.id == job_id, DiscoveryJob.user_id == user_id
        )
    )
    if job is None:
        raise DiscoveryJobNotFoundError()
    return job


def list_jobs(
    session: Session, user_id: str, limit: int = 20, offset: int = 0
) -> tuple[list[DiscoveryJob], int]:
    total = int(
        session.scalar(
            select(func.count()).select_from(DiscoveryJob).where(
                DiscoveryJob.user_id == user_id
            )
        )
        or 0
    )
    jobs = list(
        session.scalars(
            select(DiscoveryJob)
            .where(DiscoveryJob.user_id == user_id)
            .order_by(DiscoveryJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return jobs, total


def cancel_job(session: Session, user_id: str, job_id: str) -> DiscoveryJob:
    """Coordinate cancellation through PostgreSQL.

    Marks the job as cancelled. A running worker should check
    cancel_requested on its next loop iteration and exit gracefully.
    """
    job = get_job(session, user_id, job_id)
    if job.status not in ACTIVE_STATUSES:
        raise DiscoveryCancellationNotAllowedError()
    job.cancel_requested = True
    if job.status in PENDING_STATUSES:
        # Nothing is executing yet, so cancel immediately.
        job.status = "cancelled"
        job.completed_at = datetime.now(UTC)
        job.claim_generation += 1
        job.claimed_by = None
        job.claim_expires_at = None
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def heart_beat(session: Session, job: DiscoveryJob, worker_id: str) -> bool:
    """Refresh the claim lease for a running job.

    Returns True if the lease was successfully refreshed.
    Returns False if the claim was lost (another worker re-claimed it).
    """
    if job.claimed_by != worker_id:
        logger.warning(
            "heartbeat_lost job_id=%s claimed_by=%s expected=%s",
            job.id,
            job.claimed_by,
            worker_id,
        )
        return False

    fresh_job = (
        session.query(DiscoveryJob)
        .filter(DiscoveryJob.id == job.id)
        .with_for_update()
        .one_or_none()
    )
    if (
        fresh_job is None
        or fresh_job.claimed_by != worker_id
        or fresh_job.claim_generation != job.claim_generation
        or fresh_job.status != "running"
    ):
        logger.warning(
            "heartbeat_lost job_id=%s worker_id=%s expected_gen=%s",
            job.id,
            worker_id,
            job.claim_generation,
        )
        return False

    now = datetime.now(UTC)
    if fresh_job.claim_expires_at is not None and fresh_job.claim_expires_at <= now:
        logger.warning("heartbeat_lost job_id=%s reason=lease_expired", job.id)
        return False

    fresh_job.claim_expires_at = now + timedelta(seconds=CLAIM_TTL_SECONDS)
    job.claim_expires_at = fresh_job.claim_expires_at
    session.add(fresh_job)
    session.flush()
    session.commit()
    return True


def _retry_delay_seconds(attempt_number: int, time_func=None) -> float:
    """Exponential backoff with jitter: 1s, 2s, 4s, , capped at 60s.
    The returned delay is guaranteed to be <= MAX_RETRY_DELAY (60s).
    Jitter is a fraction of the remaining headroom so that delay + jitter <= 60.
    """
    import time as _time

    if time_func is None:
        time_func = _time.time

    delay = min(2 ** (attempt_number - 1), _MAX_RETRY_DELAY)
    headroom = _MAX_RETRY_DELAY - delay

    if headroom <= 0:
        return float(delay)

    # Use headroom for jitter range so that delay + jitter <= MAX_RETRY_DELAY
    jitter_int = int(time_func() * 1000) % max(1, int(headroom * 1000))
    jitter = jitter_int / 1000.0

    return delay + jitter


def _classify_error(error: Exception) -> str:
    """Classify an error as 'retryable' or 'permanent'."""
    # Import here to avoid circular imports at module level
    from app.core.exceptions import DiscoveryTimeoutError
    from app.scrapers.discovery_service import (
        FirecrawlAuthError,
        FirecrawlError,
        FirecrawlRateLimitError,
    )

    # Auth errors are never retryable — bad key, wrong credentials
    if isinstance(error, FirecrawlAuthError):
        return "permanent"

    # Rate limits are retryable after backoff
    if isinstance(error, FirecrawlRateLimitError):
        return "retryable"

    # Timeouts are retryable
    if isinstance(error, (TimeoutError, DiscoveryTimeoutError)):
        return "retryable"

    # General Firecrawl errors (network, server-side) are retryable
    if isinstance(error, FirecrawlError):
        return "retryable"

    # Connection/network errors are retryable
    if isinstance(error, (ConnectionError, OSError)):
        return "retryable"

    # Everything else is permanent
    return "permanent"


def execute_job(
    session: Session,
    job: DiscoveryJob,
    worker_id: str,
) -> dict:
    """Execute a discovery job that has already been claimed by this worker.

    This function does NOT claim the job — the caller must have already called
    claim_job(). It runs discovery, handles retries for retryable errors, and
    always commits the resulting job state with the claim released.

    Validation: the job must still be claimed by this worker and the lease
    must not have expired. A stale worker whose lease has been superseded by
    another worker will be rejected here, preventing result overwrite.
    """
    expected_generation = job.claim_generation
    job = _validate_job_fencing(session, job.id, worker_id, expected_generation)

    def _summary() -> dict:
        return {
            "job_id": job.id,
            "status": job.status,
            "attempt_count": job.attempt_count,
            "max_attempts": job.max_attempts,
            "next_retry_at": job.next_retry_at,
            "error_message": job.last_error or job.error_message,
        }

    def _finalize(status: str, *, error: str | None = None, completed: bool = True) -> dict:
        job.status = status
        if error is not None:
            job.last_error = error
        if completed:
            job.completed_at = datetime.now(UTC)
        job.claim_generation += 1
        job.claimed_by = None
        job.claim_expires_at = None
        session.commit()
        return _summary()

    if job.cancel_requested:
        logger.warning(
            "job_cancelled_before_execution job_id=%s worker_id=%s",
            job.id,
            worker_id,
        )
        return _finalize("cancelled")

    try:
        run_discovery_job(job_id=job.id, session=session)
    except Exception as exc:  # noqa: BLE001 - worker boundary classifies all job failures
        error_kind = _classify_error(exc)
        try:
            session.rollback()
        except Exception:
            logger.exception(
                "discovery_session_rollback_failed job_id=%s worker_id=%s",
                job.id,
                worker_id,
            )
            raise

        fresh = session.get(DiscoveryJob, job.id)
        if fresh is None:
            raise DiscoveryJobNotFoundError()
        if fresh.claimed_by != worker_id or fresh.claim_generation != expected_generation:
            raise DiscoveryJobStaleError(
                f"Job {job.id} claim was superseded before failure could be recorded."
            )
        job = fresh

        if error_kind == "retryable" and job.attempt_count < job.max_attempts:
            job.status = "retry_wait"
            job.next_retry_at = datetime.now(UTC) + timedelta(
                seconds=_retry_delay_seconds(job.attempt_count)
            )
            job.last_error = str(exc)
            job.claimed_by = None
            job.claim_expires_at = None
            job.claim_generation += 1
            session.commit()
            logger.warning(
                "job_retry_scheduled job_id=%s attempt_count=%s/%s next_retry_at=%s",
                job.id,
                job.attempt_count,
                job.max_attempts,
                job.next_retry_at,
            )
            return _summary()

        if error_kind == "retryable":
            logger.error(
                "job_exhausted_retries job_id=%s attempt_count=%s max_attempts=%s error=%s",
                job.id,
                job.attempt_count,
                job.max_attempts,
                str(exc)[:200],
            )
        else:
            logger.error(
                "job_permanent_failure job_id=%s error=%s",
                job.id,
                str(exc),
            )
        return _finalize("failed", error=str(exc))

    session.refresh(job)

    # Fencing: another worker may have re-claimed this job if the lease
    # expired during execution (heartbeat failure). Reject any attempt to
    # overwrite a newer claim generation.
    if job.claimed_by != worker_id or job.claim_generation != expected_generation:
        raise DiscoveryJobStaleError(
            f"Job {job.id} claim was superseded during execution by another worker."
        )

    if job.cancel_requested or job.status == "cancelled":
        logger.info("job_cancelled job_id=%s worker_id=%s", job.id, worker_id)
        return _finalize("cancelled")

    if job.status == "completed":
        job.completed_at = job.completed_at or datetime.now(UTC)
        job.last_error = None
        job.claim_generation += 1
        job.claimed_by = None
        job.claim_expires_at = None
        session.commit()
        logger.info(
            "job_succeeded job_id=%s attempt_count=%s",
            job.id,
            job.attempt_count,
        )
        return _summary()

    if job.status == "failed":
        if job.completed_at is None:
            job.completed_at = datetime.now(UTC)
        job.claim_generation += 1
        job.claimed_by = None
        job.claim_expires_at = None
        session.commit()
        return _summary()

    return _finalize(
        "failed",
        error=job.last_error or "Discovery job ended in an unexpected state.",
    )