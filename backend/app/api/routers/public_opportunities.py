from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import String, cast, desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limiter import check_rate_limit
from app.database.engine import get_session
from app.models.opportunity_models import Opportunity
from app.schemas.opportunity import (
    OpportunityListItem,
    OpportunityListResponse,
    PublicOpportunityDetail,
)

router = APIRouter(prefix="/public", tags=["public_opportunities"])

# Rate limit settings from config
settings = get_settings()
ANON_RATE_LIMIT = settings.anon_rate_limit or 200
ANON_RATE_WINDOW = settings.anon_rate_limit_window or 60


def get_client_ip(request: Request) -> str:
    """Extract client IP from request.

    NOTE: Do NOT trust X-Forwarded-For without trusted proxy configuration.
    In production behind a reverse proxy, configure the proxy to set
    a trusted header, and here check against a known proxy IP list.
    """
    # Do not automatically trust X-Forwarded-For - that enables IP spoofing
    # Request client IP is the real source IP from the TCP connection
    return request.client.host if request.client else "unknown"


@router.get("/opportunities", response_model=OpportunityListResponse)
def public_list_opportunities(
    session: Annotated[Session, Depends(get_session)],
    request: Request,
    category: str | None = Query(
        default=None,
        description="Filter by opportunity type (internship, full_time_job, fresher_job, freelance_project)",
    ),
    verification_status: str | None = Query(
        default=None,
        description="Filter by verification status (active, unverified, expired, closed, inaccessible, uncertain)",
    ),
    location: str | None = Query(
        default=None, description="Filter by location (city, state, or country)"
    ),
    remote_preference: str | None = Query(
        default=None,
        description="Filter by remote preference (remote_only, hybrid, onsite_only, no_preference)",
    ),
    experience_level: str | None = Query(
        default=None,
        description="Filter by experience level (student, fresher, junior, experienced)",
    ),
    skills: str | None = Query(
        default=None,
        description="Comma-separated skills to match against required skills",
    ),
    search: str | None = Query(
        default=None, description="Search in title, company name, or description"
    ),
    min_salary: int | None = Query(
        default=None, ge=0, description="Minimum salary floor (opportunity max >= value)"
    ),
    max_salary: int | None = Query(
        default=None, ge=0, description="Maximum salary ceiling (opportunity min <= value)"
    ),
    limit: int = Query(default=20, ge=1, le=100, description="Items per page"),
    offset: int = Query(default=0, ge=0, description="Page offset for pagination"),
) -> OpportunityListResponse:
    """
    Public endpoint for browsing opportunities.
    No authentication required. Only returns is_public=true opportunities.
    All filters are optional and can be combined.
    """

    # Rate limiting - check client IP (per-IP, distributed)
    identifier = get_client_ip(request)
    allowed, _count, ttl, headers = check_rate_limit(
        identifier, limit=ANON_RATE_LIMIT, window=ANON_RATE_WINDOW
    )

    if not allowed:
        # Return 429 with Retry-After header
        return JSONResponse(
            content={
                "detail": "Rate limit exceeded. Maximum requests per minute exceeded."
            },
            status_code=429,
            headers={
                "Retry-After": str(ttl) if ttl and ttl > 0 else str(ANON_RATE_WINDOW),
                **{k: v for k, v in headers.items() if k.startswith("X-RateLimit")},
            },
        )

    # Base query: only public opportunities
    stmt = select(Opportunity).where(Opportunity.is_public == True)
    count_stmt = (
        select(func.count())
        .select_from(Opportunity)
        .where(Opportunity.is_public == True)
    )

    # Apply filters
    if category:
        try:
            from app.models.opportunity_models import OpportunityType

            category_enum = OpportunityType(category)
            stmt = stmt.where(Opportunity.opportunity_type == category_enum)
            count_stmt = count_stmt.where(Opportunity.opportunity_type == category_enum)
        except ValueError:
            pass  # Invalid category value, skip filter

    if verification_status:
        from app.models.opportunity_models import VerificationStatus

        try:
            vs_enum = VerificationStatus(verification_status)
            stmt = stmt.where(Opportunity.verification_status == vs_enum)
            count_stmt = count_stmt.where(Opportunity.verification_status == vs_enum)
        except ValueError:
            pass

    if location:
        stmt = stmt.where(Opportunity.location.ilike(f"%{location}%"))
        count_stmt = count_stmt.where(Opportunity.location.ilike(f"%{location}%"))

    if remote_preference:
        from app.schemas.enums import RemotePreference

        try:
            rp_enum = RemotePreference(remote_preference)
            stmt = stmt.where(Opportunity.remote_preference == rp_enum)
            count_stmt = count_stmt.where(Opportunity.remote_preference == rp_enum)
        except ValueError:
            pass

    if experience_level:
        from app.schemas.enums import ExperienceLevel

        try:
            el_enum = ExperienceLevel(experience_level)
            stmt = stmt.where(Opportunity.experience_level == el_enum)
            count_stmt = count_stmt.where(Opportunity.experience_level == el_enum)
        except ValueError:
            pass

    if skills:
        skill_list = [s.strip().lower() for s in skills.split(",") if s.strip()]
        for skill in skill_list:
            pattern = f'%"{skill}"%'
            stmt = stmt.where(
                cast(Opportunity.required_skills, String).ilike(pattern)
            )
            count_stmt = count_stmt.where(
                cast(Opportunity.required_skills, String).ilike(pattern)
            )

    if search:
        search_term = f"%{search}%"
        stmt = stmt.where(
            Opportunity.title.ilike(search_term)
            | Opportunity.company_name.ilike(search_term)
            | Opportunity.description.ilike(search_term)
        )
        count_stmt = count_stmt.where(
            Opportunity.title.ilike(search_term)
            | Opportunity.company_name.ilike(search_term)
            | Opportunity.description.ilike(search_term)
        )

    if min_salary is not None:
        stmt = stmt.where(
            Opportunity.salary_max.is_not(None), Opportunity.salary_max >= min_salary
        )
        count_stmt = count_stmt.where(
            Opportunity.salary_max.is_not(None), Opportunity.salary_max >= min_salary
        )

    if max_salary is not None:
        stmt = stmt.where(
            Opportunity.salary_min.is_not(None), Opportunity.salary_min <= max_salary
        )
        count_stmt = count_stmt.where(
            Opportunity.salary_min.is_not(None), Opportunity.salary_min <= max_salary
        )

    # Get total count before pagination
    total = session.scalar(count_stmt) or 0

    # Apply ordering and pagination
    stmt = stmt.order_by(desc(Opportunity.created_at)).limit(limit).offset(offset)
    opportunities = session.scalars(stmt).all()

    # Build response items - only expose safe fields
    items = [
        OpportunityListItem(
            id=opp.id,
            title=opp.title,
            company_name=opp.company_name,
            opportunity_type=opp.opportunity_type,
            location=opp.location,
            remote_preference=opp.remote_preference,
            salary_min=opp.salary_min,
            salary_max=opp.salary_max,
            salary_currency=opp.salary_currency,
            verification_status=opp.verification_status,
            source_domain=opp.source_domain,
            created_at=opp.created_at,
        )
        for opp in opportunities
    ]

    return OpportunityListResponse(
        total=total,
        items=items,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/opportunities/{opportunity_id}", response_model=PublicOpportunityDetail
)
def public_get_opportunity(
    session: Annotated[Session, Depends(get_session)],
    request: Request,
    opportunity_id: str,
) -> PublicOpportunityDetail:
    """
    Public endpoint for getting a single opportunity detail.
    Only returns is_public=true opportunities.
    """

    # Rate limiting
    identifier = get_client_ip(request)
    allowed, _count, ttl, headers = check_rate_limit(
        identifier, limit=ANON_RATE_LIMIT, window=ANON_RATE_WINDOW
    )

    if not allowed:
        return JSONResponse(
            content={
                "detail": "Rate limit exceeded. Maximum requests per minute exceeded."
            },
            status_code=429,
            headers={
                "Retry-After": str(ttl) if ttl and ttl > 0 else str(ANON_RATE_WINDOW),
                **{k: v for k, v in headers.items() if k.startswith("X-RateLimit")},
            },
        )

    stmt = select(Opportunity).where(
        Opportunity.id == opportunity_id, Opportunity.is_public == True
    )
    opportunity = session.scalar(stmt)

    if not opportunity:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404, detail="Opportunity not found or not publicly accessible"
        )

    # Only expose safe public fields (no ownership, credentials, or internal metadata)
    return PublicOpportunityDetail(
        id=opportunity.id,
        title=opportunity.title,
        company_name=opportunity.company_name,
        description=opportunity.description,
        opportunity_type=opportunity.opportunity_type,
        required_skills=opportunity.required_skills or [],
        experience_level=opportunity.experience_level.value
        if hasattr(opportunity.experience_level, "value")
        else opportunity.experience_level,
        location=opportunity.location,
        remote_preference=opportunity.remote_preference,
        salary_min=opportunity.salary_min,
        salary_max=opportunity.salary_max,
        salary_currency=opportunity.salary_currency,
        application_url=opportunity.application_url,
        application_deadline=opportunity.application_deadline,
        employment_type=opportunity.employment_type,
        verification_status=opportunity.verification_status,
        last_verified_at=opportunity.last_verified_at,
        source_domain=opportunity.source_domain,
        created_at=opportunity.created_at,
    )