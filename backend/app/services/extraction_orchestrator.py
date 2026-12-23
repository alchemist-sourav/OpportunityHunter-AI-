from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.exceptions import DiscoveryJobNotFoundError
from app.database.engine import session_with_user_context
from app.models.discovery_models import DiscoveryJob
from app.models.opportunity_models import Opportunity, OpportunitySource
from app.scrapers.deduplication_service import (
    DuplicateDetector,
    generate_fingerprint,
)
from app.scrapers.extraction_service import ExtractionService

logger = logging.getLogger(__name__)


class ExtractionOrchestrator:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        extraction_service: ExtractionService | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.extraction_service = extraction_service or ExtractionService()

    def extract_from_job(
        self,
        job_id: str,
        user_id: str,
        result_indices: list[int] | None = None,
    ) -> dict[str, Any]:
        with session_with_user_context() as session:
            job = session.get(DiscoveryJob, job_id)
            if not job:
                raise DiscoveryJobNotFoundError()
            if job.user_id != user_id:
                raise DiscoveryJobNotFoundError()

            if job.status != "completed":
                return {
                    "created": [],
                    "updated": [],
                    "skipped": [],
                    "errors": ["Job is not completed"],
                }

            results = job.results or []
            if result_indices is not None:
                selected = [results[i] for i in result_indices if 0 <= i < len(results)]
            else:
                selected = results

            created = []
            updated = []
            skipped = []
            errors = []

            for idx, result in enumerate(selected):
                try:
                    outcome = self._process_result(
                        session=session,
                        job=job,
                        user_id=user_id,
                        result=result,
                        result_index=idx,
                    )
                    if outcome["status"] == "created":
                        created.append(outcome["id"])
                    elif outcome["status"] == "updated":
                        updated.append(outcome["id"])
                    elif outcome["status"] == "skipped":
                        skipped.append(
                            {
                                "index": idx,
                                "url": outcome.get("url"),
                                "reason": outcome.get("reason", "duplicate"),
                                "opportunity_id": outcome.get("id"),
                            }
                        )
                except Exception as e:
                    session.rollback()
                    logger.exception(
                        "extraction_failed job_id=%s index=%d", job_id, idx
                    )
                    errors.append(f"Result {idx}: {e!s}")

            return {
                "created": created,
                "updated": updated,
                "skipped": skipped,
                "errors": errors,
            }

    def _process_result(
        self,
        session: Session,
        job: DiscoveryJob,
        user_id: str,
        result: dict[str, Any],
        result_index: int,
    ) -> dict[str, Any]:
        url = result.get("url")
        if not url:
            return {"status": "skipped", "reason": "missing_url", "url": url}

        title = result.get("title")
        markdown = result.get("snippet", "")
        metadata = {
            "sourceURL": url,
            "url": url,
            "title": title,
        }

        extraction_result = self.extraction_service.extract(url, markdown, metadata)

        detector = DuplicateDetector(session)
        duplicate = detector.check_and_register(
            extraction_result.title,
            extraction_result.company_name,
            url,
        )
        existing = duplicate[0] if duplicate is not None else None

        raw_content = (
            result.get("markdown", "")
            + result.get("title", "")
            + str(result.get("status_code", ""))
        )
        content_hash = hashlib.sha256(raw_content.encode("utf-8")).hexdigest()[:64]
        source_domain = result.get("domain") or urlparse(url).netloc

        if existing:
            detector.register_source(
                opportunity_id=existing.id,
                discovery_job_id=job.id,
                user_id=user_id,
                source_url=url,
                raw_content_hash=content_hash,
            )
            session.commit()
            logger.info(
                "opportunity_exists_registered_source opp_id=%s source=%s",
                existing.id,
                url[:120],
            )
            return {
                "status": "skipped",
                "reason": "duplicate",
                "id": existing.id,
                "url": url,
            }

        opportunity_id = str(uuid.uuid4())
        now = datetime.now(UTC)
        opportunity = Opportunity(
            id=opportunity_id,
            fingerprint=generate_fingerprint(
                extraction_result.title,
                extraction_result.company_name,
                url,
            ),
            title=extraction_result.title,
            company_name=extraction_result.company_name,
            description=extraction_result.description,
            opportunity_type=extraction_result.opportunity_type,
            required_skills=extraction_result.required_skills,
            experience_level=extraction_result.experience_level,
            location=extraction_result.location,
            remote_preference=extraction_result.remote_preference,
            salary_min=extraction_result.salary_min,
            salary_max=extraction_result.salary_max,
            salary_currency=extraction_result.salary_currency,
            application_url=extraction_result.application_url,
            source_url=url,
            source_domain=source_domain,
            application_deadline=extraction_result.application_deadline,
            employment_type=extraction_result.employment_type,
            extracted_at=now,
            created_at=now,
            updated_at=now,
        )

        session.add(opportunity)
        session.flush()

        source = OpportunitySource(
            opportunity_id=opportunity_id,
            discovery_job_id=job.id,
            user_id=user_id,
            source_url=url,
            source_domain=source_domain,
            raw_content_hash=content_hash,
        )
        session.add(source)
        session.commit()

        logger.info(
            "opportunity_created id=%s title=%s",
            opportunity_id,
            extraction_result.title[:80] if extraction_result.title else "unknown",
        )
        return {"status": "created", "id": opportunity_id}

    def extract_batch(
        self,
        job_ids: list[str],
        user_id: str,
    ) -> dict[str, dict[str, Any]]:
        results = {}
        for job_id in job_ids:
            try:
                results[job_id] = self.extract_from_job(job_id, user_id)
            except Exception as e:
                logger.exception("batch_extraction_failed job_id=%s", job_id)
                results[job_id] = {"error": str(e)}
        return results
