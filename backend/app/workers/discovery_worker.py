"""Durable discovery worker for OpportunityHunter AI.

This is an independent process (not part of the FastAPI application) that
claims pending discovery jobs from PostgreSQL and executes them through the
existing discovery orchestrator. Job coordination uses PostgreSQL
``SELECT ... FOR UPDATE SKIP LOCKED`` with claim-generation fencing — no
Celery, RabbitMQ, Kafka, or Redis-based job ownership is required.

Multiple worker processes can run simultaneously; each process uses a unique
``worker_id`` and PostgreSQL advisory locking guarantees that no two workers
process the same active claim generation.

Usage::

    python -m app.workers.discovery_worker --worker-id worker-1
"""

from __future__ import annotations

import argparse
import logging
import signal
import threading
import time
import uuid

from app.core.config import get_settings
from app.database.engine import (
    get_session_factory,
    reset_user_context,
    set_user_context,
)
from app.models.discovery_models import DiscoveryJob
from app.services import discovery_orchestrator

logger = logging.getLogger(__name__)

# Reuse the orchestrator's heartbeat interval so lease refreshes match the
# claim TTL configured in discovery_orchestrator.
HEARTBEAT_INTERVAL = discovery_orchestrator.HEARTBEAT_INTERVAL


class DiscoveryWorker:
    """Claim and execute discovery jobs from PostgreSQL.

    The worker loop is:

    1. Open a short-lived session and call :func:`claim_job` to atomically
       claim the oldest eligible pending/retry_wait job.
    2. If a job is claimed, start an independent heartbeat thread that
       refreshes the claim lease while the job executes.
    3. Call :func:`execute_job` to run the discovery extraction. The
       orchestrator handles retries, cancellation, and fenced state
       transitions; it also releases the claim when finished.
    4. Stop the heartbeat thread and loop back to step 1.

    On shutdown (SIGTERM/SIGINT) the worker stops claiming new jobs and
    waits for the in-flight job (if any) to finish within a grace period.
    """

    def __init__(
        self,
        worker_id: str | None = None,
        poll_interval: int | None = None,
        concurrency: int | None = None,
        shutdown_grace: int | None = None,
    ) -> None:
        settings = get_settings()
        self.worker_id = (
            worker_id
            or settings.discovery_worker_id
            or f"worker-{uuid.uuid4().hex[:8]}"
        )
        self.poll_interval = poll_interval or settings.discovery_poll_interval_seconds
        # Only sequential (concurrency=1) execution is supported. Multiple
        # worker *processes* provide parallelism via PostgreSQL SKIP LOCKED;
        # within a single process, claiming one job at a time keeps the
        # claim/execute/heartbeat lifecycle simple and fencing-correct.
        requested_concurrency = concurrency or settings.discovery_worker_concurrency
        if requested_concurrency and requested_concurrency > 1:
            logger.warning(
                "discovery_worker_concurrency=%s is not supported; using 1",
                requested_concurrency,
            )
        self.concurrency = 1
        self.shutdown_grace = shutdown_grace or settings.discovery_shutdown_grace_seconds

        self._shutdown = threading.Event()
        self._session_factory = get_session_factory()
        self._current_job_id: str | None = None
        self._job_lock = threading.Lock()

    # ── public lifecycle ──────────────────────────────────────────

    def start(self) -> None:
        """Run the worker loop until shutdown is requested."""
        logger.info(
            "worker_started worker_id=%s poll_interval=%ss concurrency=%s grace=%ss",
            self.worker_id,
            self.poll_interval,
            self.concurrency,
            self.shutdown_grace,
        )

        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, self._handle_signal)

        try:
            while not self._shutdown.is_set():
                try:
                    self._process_one_cycle()
                except Exception:
                    # A single job must never crash the worker process.
                    # Log the failure and continue polling; the job's claim
                    # lease will expire (TTL=600s) and another worker can
                    # re-claim it. Fencing prevents stale results.
                    logger.exception("worker_cycle_failed worker_id=%s", self.worker_id)
                # Sleep between poll cycles; return early if shutdown was set.
                if not self._shutdown.wait(self.poll_interval):
                    continue
                break
        finally:
            self._await_active_job()

    def _handle_signal(self, signum, frame) -> None:  # type: ignore[no-untyped-def]
        logger.info(
            "worker_signal_received signal=%s worker_id=%s", signum, self.worker_id
        )
        self._shutdown.set()

    # ── single claim / execute cycle ──────────────────────────────

    def _process_one_cycle(self) -> None:
        """Claim one eligible job and execute it with heartbeat maintenance."""
        if self._shutdown.is_set():
            return

        # ── Claim phase ───────────────────────────────────────────
        # claim_job commits and returns a running job, or None when nothing
        # is eligible. The session is short-lived and closed immediately.
        session = self._session_factory()
        try:
            job = discovery_orchestrator.claim_job(session, self.worker_id)
        finally:
            session.close()

        if job is None:
            return  # No eligible job; the caller sleeps before the next poll.

        user_id = job.user_id
        job_id = job.id

        logger.info(
            "worker_executing job_id=%s worker_id=%s user_id=%s attempt=%s/%s",
            job_id,
            self.worker_id,
            user_id,
            job.attempt_count,
            job.max_attempts,
        )

        with self._job_lock:
            self._current_job_id = job_id

        try:
            self._execute_with_heartbeat(job, user_id)
        finally:
            with self._job_lock:
                self._current_job_id = None

    def _execute_with_heartbeat(self, job: DiscoveryJob, user_id: str) -> None:
        """Execute a claimed job while a heartbeat thread maintains its lease."""
        job_id = job.id
        stop_heartbeat = threading.Event()

        def heartbeat_loop() -> None:
            """Refresh the claim lease while the job executes.

            Each iteration opens its own session, establishes RLS user
            context, refreshes the lease via :func:`heart_beat`, then closes
            the session and resets context. Heartbeat failure is logged but
            does not stop execution — the lease will expire and another
            worker may re-claim, which fencing prevents from corrupting
            results.
            """
            set_user_context(user_id)
            try:
                while not stop_heartbeat.is_set():
                    if stop_heartbeat.wait(timeout=HEARTBEAT_INTERVAL):
                        break
                    if self._shutdown.is_set():
                        break
                    try:
                        hb_session = self._session_factory()
                        try:
                            fresh_job = hb_session.get(DiscoveryJob, job_id)
                            if fresh_job is None:
                                logger.warning(
                                    "heartbeat_job_not_found job_id=%s worker_id=%s",
                                    job_id,
                                    self.worker_id,
                                )
                                break
                            discovery_orchestrator.heart_beat(
                                hb_session, fresh_job, self.worker_id
                            )
                        finally:
                            hb_session.close()
                        reset_user_context()
                    except Exception:
                        # Heartbeat failure is non-fatal: lease expiry triggers
                        # safe re-claim by another worker; fencing blocks stale
                        # workers from overwriting results.
                        logger.exception(
                            "heartbeat_failed job_id=%s worker_id=%s",
                            job_id,
                            self.worker_id,
                        )
                        reset_user_context()
            finally:
                reset_user_context()

        heartbeat_thread = threading.Thread(
            target=heartbeat_loop,
            name=f"hb-{job_id}",
            daemon=True,
        )
        heartbeat_thread.start()

        try:
            # Execution phase: use a fresh session so the claim made in a
            # previous (closed) session does not interfere.
            exec_session = self._session_factory()
            try:
                set_user_context(user_id)
                try:
                    fresh_job = exec_session.get(DiscoveryJob, job_id)
                    if fresh_job is None:
                        logger.error(
                            "execute_job_not_found job_id=%s worker_id=%s",
                            job_id,
                            self.worker_id,
                        )
                        return
                    discovery_orchestrator.execute_job(
                        exec_session, fresh_job, self.worker_id
                    )
                finally:
                    reset_user_context()
            finally:
                exec_session.close()
        finally:
            stop_heartbeat.set()
            heartbeat_thread.join(timeout=10)

    # ── shutdown ──────────────────────────────────────────────────

    def _await_active_job(self) -> None:
        """Wait for the in-flight job (if any) to finish within grace period."""
        logger.info(
            "worker_shutdown_started worker_id=%s grace_seconds=%s",
            self.worker_id,
            self.shutdown_grace,
        )
        deadline = time.monotonic() + self.shutdown_grace
        while True:
            with self._job_lock:
                active = self._current_job_id is not None
            if not active:
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.warning(
                    "worker_shutdown_grace_expired worker_id=%s active_job=%s",
                    self.worker_id,
                    self._current_job_id,
                )
                break
            time.sleep(min(1.0, remaining))
        logger.info("worker_shutdown_complete worker_id=%s", self.worker_id)


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for the discovery worker."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="OpportunityHunter AI discovery worker (M3 durable jobs)"
    )
    parser.add_argument(
        "--worker-id",
        help="Unique worker identifier (auto-generated if omitted)",
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        help="Seconds between job-poll cycles",
    )
    parser.add_argument(
        "--shutdown-grace",
        type=int,
        help="Seconds to wait for an in-flight job on shutdown",
    )
    args = parser.parse_args(argv)

    worker = DiscoveryWorker(
        worker_id=args.worker_id,
        poll_interval=args.poll_interval,
        shutdown_grace=args.shutdown_grace,
    )
    worker.start()


if __name__ == "__main__":
    main()
