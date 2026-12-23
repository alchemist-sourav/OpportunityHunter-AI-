from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RoleMatchResult:
    """Result of role and opportunity type matching."""

    user_preferred_roles: list[str]
    opportunity_type: str | None
    is_type_match: bool
    is_role_match: bool
    match_score: float
    match_explanation: str
    matched_roles: list[str]


def normalize_role(role: str) -> str:
    """Normalize a role string."""
    if not role:
        return ""
    role = role.strip().lower()
    import re

    role = re.sub(r"[^\w\s+#.-]", "", role)
    return role.strip()


def normalize_roles(roles: list[str]) -> list[str]:
    """Normalize a list of roles."""
    normalized = []
    seen = set()
    for role in roles:
        norm = normalize_role(role)
        if norm and norm not in seen:
            seen.add(norm)
            normalized.append(norm)
    return normalized


OPPORTUNITY_TYPE_ROLE_MAP = {
    "internship": {
        "intern",
        "internship",
        "trainee",
        "apprentice",
        "student",
        "co-op",
        "coop",
        "summer intern",
        "winter intern",
        "graduate intern",
    },
    "fresher_job": {
        "junior",
        "entry level",
        "entry-level",
        "fresher",
        "graduate",
        "new grad",
        "recent graduate",
        "associate",
        "entry",
        "beginner",
    },
    "full_time_job": {
        "senior",
        "lead",
        "principal",
        "staff",
        "principal engineer",
        "tech lead",
        "engineering manager",
        "architect",
        "senior engineer",
        "software engineer",
        "developer",
        "programmer",
        "engineer",
        "full stack",
        "backend",
        "frontend",
        "fullstack",
        "devops",
        "sre",
        "platform engineer",
        "data engineer",
        "ml engineer",
        "ai engineer",
        "data scientist",
        "analyst",
        "product manager",
        "project manager",
        "scrum master",
        "agile coach",
        "qa engineer",
        "test engineer",
    },
    "freelance_project": {
        "freelancer",
        "contractor",
        "consultant",
        "freelance",
        "contract",
        "gig",
        "project-based",
        "short-term",
        "part-time",
        "moonlighting",
    },
}


def match_roles_and_type(
    user_preferred_roles: list[str],
    user_preferred_types: list[str],
    opportunity_type: str | None,
) -> dict:
    """
    Match user's preferred roles and opportunity types against opportunity type.

    Returns dict with match details.
    """
    user_roles = [r.lower().strip() for r in user_preferred_roles if r]
    opp_type = (opportunity_type or "").lower()

    # Check opportunity type match
    type_match = False
    type_explanation = ""

    if opp_type:
        if opp_type in [t.lower() for t in user_preferred_types]:
            type_match = True
            type_score = 100.0
            type_explanation = (
                f"Opportunity type matches preference: {opportunity_type}"
            )
        else:
            type_match = False
            type_score = 50.0  # Not preferred but not excluded
            type_explanation = (
                f"Opportunity type ({opportunity_type}) not in preferred types"
            )
    else:
        type_match = False
        type_score = 70.0  # Unknown type
        type_explanation = "Opportunity type not specified"

    # Check role relevance against the opportunity's own type.
    matched_roles: list[str] = []
    if opp_type:
        type_roles = OPPORTUNITY_TYPE_ROLE_MAP.get(opp_type, set())
        opp_type_words = opp_type.replace("_", " ")

        for raw_role in user_roles:
            role = normalize_role(raw_role)
            if not role:
                continue
            if any(
                type_role == role
                or type_role in role
                or role in type_role
                for type_role in type_roles
            ) or opp_type_words in role or role in opp_type_words:
                matched_roles.append(raw_role)

    if matched_roles:
        role_score = 100.0
        role_explanation = f"Role matches: {', '.join(matched_roles)}"
    elif user_preferred_roles:
        role_score = 30.0
        role_explanation = "Preferred roles don't align with opportunity type"
    else:
        role_score = 70.0  # Neutral if no preference specified
        role_explanation = "No specific role preferences specified"

    # Calculate overall score from whichever preferences the user supplied.
    if user_preferred_types and user_preferred_roles:
        overall_score = type_score * 0.5 + role_score * 0.5
    elif user_preferred_types:
        overall_score = type_score
    elif user_preferred_roles:
        overall_score = role_score
    else:
        overall_score = 70.0

    # Combine explanations
    explanations = [type_explanation, role_explanation]
    explanation = "; ".join(e for e in explanations if e)

    return {
        "is_type_match": type_match,
        "is_role_match": len(matched_roles) > 0,
        "type_score": type_score,
        "role_score": role_score,
        "match_score": round(min(overall_score, 100), 1),
        "match_explanation": explanation,
        "matched_roles": list(set(matched_roles)),
    }


def calculate_role_match_score(result: dict) -> float:
    """Calculate role match score from result."""
    return result.get("match_score", 0.0)


def get_role_match_explanation(result: dict) -> str:
    """Get explanation for role match."""
    return result.get("match_explanation", "")
