from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.application_models import UserApplication
from app.repositories.application_repository import ApplicationRepository


def _status_value(status: object | None) -> str | None:
    if status is None:
        return None
    value = getattr(status, "value", status)
    if value is None:
        return None
    normalized = str(value).strip().lower()
    return normalized or None


class ApplicationService:
    """Service layer for application tracking."""

    def save_opportunity(
        self,
        session: Session,
        user_id: str,
        opportunity_id: str,
        status: str | None = None,
        notes: str | None = None,
        deadline: datetime | None = None,
    ) -> UserApplication:
        """Save an opportunity to a user's application tracker.

        If an application already exists for this user and opportunity,
        it is updated; otherwise a new application is created.
        """
        repo = ApplicationRepository(session)
        normalized_status = _status_value(status)
        existing = repo.get_by_user_and_opportunity(user_id, opportunity_id)
        if existing:
            return repo.update(
                existing,
                status=normalized_status or existing.status,
                notes=notes,
                deadline=deadline,
            )
        return repo.create(
            user_id,
            opportunity_id,
            status=normalized_status or "interested",
            notes=notes,
            deadline=deadline,
        )

    def get_user_applications(
        self,
        session: Session,
        user_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, object]:
        """List applications with pagination and filters for a user."""
        repo = ApplicationRepository(session)
        normalized_status = _status_value(status)
        items = repo.get_by_user(
            user_id, status=normalized_status, limit=limit, offset=offset
        )
        count_stmt = (
            select(func.count())
            .select_from(UserApplication)
            .where(UserApplication.user_id == user_id)
        )
        if normalized_status:
            count_stmt = count_stmt.where(
                UserApplication.status == normalized_status
            )
        total = session.scalar(count_stmt) or 0
        return {"total": total, "items": items, "limit": limit, "offset": offset}

    def get_application(
        self, session: Session, user_id: str, application_id: str
    ) -> UserApplication | None:
        """Get a specific application, ensuring ownership."""
        repo = ApplicationRepository(session)
        application = repo.get_by_id(application_id)
        if not application or application.user_id != user_id:
            return None
        return application

    def update_application(
        self,
        session: Session,
        user_id: str,
        application_id: str,
        status: str | None = None,
        notes: str | None = None,
        deadline: datetime | None = None,
    ) -> UserApplication | None:
        """Update an application status and/or notes."""
        repo = ApplicationRepository(session)
        application = repo.get_by_id(application_id)
        if not application or application.user_id != user_id:
            return None
        return repo.update(
            application,
            status=_status_value(status),
            notes=notes,
            deadline=deadline,
        )

    def delete_application(
        self, session: Session, user_id: str, application_id: str
    ) -> bool:
        """Delete an application."""
        repo = ApplicationRepository(session)
        application = repo.get_by_id(application_id)
        if not application or application.user_id != user_id:
            return False
        repo.delete(application)
        return True
