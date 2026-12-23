from app.matching.experience_matcher import (
    ExperienceMatchResult,
    calculate_experience_match_score,
    get_experience_match_explanation,
    match_experience,
)
from app.matching.location_matcher import (
    calculate_location_match_score,
    get_location_match_explanation,
    match_location,
)
from app.matching.matching_service import MatchingService, get_matching_service
from app.matching.normalizer import (
    SKILL_ALIASES,
    SKILL_CATEGORIES,
    categorize_skills,
    extract_skill_tokens,
    get_skill_category,
    normalize_skill,
    normalize_skills,
)
from app.matching.role_matcher import (
    OPPORTUNITY_TYPE_ROLE_MAP,
    calculate_role_match_score,
    get_role_match_explanation,
    match_roles_and_type,
)
from app.matching.scoring import (
    DEFAULT_CONFIG,
    MatchExplanation,
    MatchingConfig,
    MatchResult,
    ScoringEngine,
    calculate_experience_match_score,
    calculate_salary_match_score,
    calculate_skill_match_score,
)
from app.matching.skill_matcher import (
    SkillMatchResult,
    calculate_skill_match_score,
    get_missing_skills_summary,
    match_skills,
)

__all__ = [
    # Normalizer
    "normalize_skill",
    "normalize_skills",
    "get_skill_category",
    "categorize_skills",
    "extract_skill_tokens",
    "SKILL_ALIASES",
    "SKILL_CATEGORIES",
    # Skill matcher
    "match_skills",
    "SkillMatchResult",
    "calculate_skill_match_score",
    "get_missing_skills_summary",
    # Experience matcher
    "match_experience",
    "ExperienceMatchResult",
    "calculate_experience_match_score",
    "get_experience_match_explanation",
    # Location matcher
    "match_location",
    "calculate_location_match_score",
    "get_location_match_explanation",
    # Role matcher
    "match_roles_and_type",
    "calculate_role_match_score",
    "get_role_match_explanation",
    "OPPORTUNITY_TYPE_ROLE_MAP",
    # Scoring
    "MatchingConfig",
    "DEFAULT_CONFIG",
    "ScoringEngine",
    "MatchExplanation",
    "MatchResult",
    "calculate_salary_match_score",
    # Service
    "MatchingService",
    "get_matching_service",
]
