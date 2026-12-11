from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class ModelBase(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Skill(ModelBase):
    name: str = Field(alias="megnevezés")
    level: StrictInt = Field(alias="szint", ge=1, le=5)


class LanguageKnowledge(ModelBase):
    language: str = Field(alias="nyelv")
    level: str = Field(alias="szint")
    certificate: str = Field(alias="nyelvvizsga")
    certificate_type: str = Field(alias="nyelvvizsga_típusa")


class Employment(ModelBase):
    employer: str = Field(alias="munkahely")
    position: str = Field(alias="pozíció")
    start_year: int = Field(alias="mettől")
    end_year: int | Literal["jelenleg"] = Field(alias="meddig")


class ProfessionalExperience(ModelBase):
    project: str = Field(alias="projekt")
    role: str = Field(alias="szerep")
    industry: str = Field(alias="iparág")
    year: int | None = Field(default=None, alias="év")
    start_year: int | None = Field(default=None, alias="mettől")
    end_year: int | Literal["jelenleg"] | None = Field(default=None, alias="meddig")


class Education(ModelBase):
    institution: str = Field(alias="intézmény")
    program: str = Field(alias="képzés")
    start_year: int | None = Field(default=None, alias="mettől")
    end_year: int | Literal["jelenleg"] | None = Field(default=None, alias="meddig")


class ConsultantProfile(ModelBase):
    id: str
    name: str = Field(alias="név")
    position: str = Field(alias="pozíció")
    grade: str
    competence_center: str = Field(alias="cc")
    languages: list[LanguageKnowledge] = Field(alias="nyelvtudás")
    hobbies: list[str] = Field(alias="hobbi_szabadidő")
    interests: list[str] = Field(alias="érdeklődési_kör")
    industry_experience: list[str] = Field(alias="iparági_tapasztalatok")
    education: list[Education] = Field(alias="tanulmányok")
    employment: list[Employment] = Field(alias="munkahelyek")
    skills: list[Skill] = Field(alias="készségek_és_kompetenciák")
    tools: list[str] = Field(alias="eszközök")
    professional_experience: list[ProfessionalExperience] = Field(alias="szakmai_tapasztalatok")
    mentor_available: bool = Field(alias="mentor_elérhető")
    mentoring_frequency: str | None = Field(alias="mentorálás_gyakorisága")

    @field_validator("mentor_available", mode="before")
    @classmethod
    def parse_mentor_availability(cls, value: Any) -> bool:
        if value == "igen":
            return True
        if value == "nem":
            return False
        raise ValueError("mentor_elérhető must be 'igen' or 'nem'")

    @field_validator("mentoring_frequency", mode="before")
    @classmethod
    def normalize_empty_frequency(cls, value: Any) -> Any:
        return None if value == "" else value

    @model_validator(mode="after")
    def validate_mentoring_details(self) -> ConsultantProfile:
        if self.mentor_available and self.mentoring_frequency is None:
            raise ValueError("mentoring_frequency is required for an available mentor")
        if not self.mentor_available and self.mentoring_frequency is not None:
            raise ValueError("mentoring_frequency must be empty for an unavailable mentor")
        return self


class ProfileCollection(ModelBase):
    profiles: list[ConsultantProfile] = Field(alias="profilok")
    metadata: dict[str, Any] = Field(alias="meta")


class LanguageRequirement(ModelBase):
    language: str = Field(alias="nyelv")
    minimum_level: str = Field(alias="minimum_szint")
    required: bool = Field(default=True, alias="kötelező")


class SeniorityRequirement(ModelBase):
    positions: list[str] = Field(alias="pozíciók")
    minimum_grade: str = Field(alias="grade_minimum")
    preferred_grades: list[str] = Field(default_factory=list, alias="grade_preferencia")


class ProjectWeights(ModelBase):
    mandatory_skills: float = Field(
        alias="kötelező_kompetenciák",
        ge=0.0,
        le=1.0
    )
    industry_experience: float = Field(
        alias="iparági_tapasztalat",
        ge=0.0,
        le=1.0
    )
    seniority_project_role: float = Field(
        alias="senioritás_projektszerep",
        ge=0.0,
        le=1.0
    )
    language_knowledge: float = Field(
        alias="nyelvtudás",
        ge=0.0,
        le=1.0
    )

    @model_validator(mode="after")
    def validate_total(self) -> ProjectWeights:
        total = (
            self.mandatory_skills
            + self.industry_experience
            + self.seniority_project_role
            + self.language_knowledge
        )
        if abs(total - 1.0) > 1e-9:
            raise ValueError("project weights must sum to 1.0")
        return self


class ProjectRequirement(ModelBase):
    id: str
    name: str = Field(alias="név")
    description: str = Field(alias="leírás")
    industries: list[str] = Field(alias="iparágak")
    industry_preferred: bool = Field(default=False, alias="iparág_előny")
    seniority: SeniorityRequirement = Field(alias="senioritás")
    mandatory_skills: list[str] = Field(alias="kötelező_kompetenciák")
    preferred_skills: list[str] = Field(alias="előnyt_jelent")
    language_requirements: list[LanguageRequirement] = Field(alias="nyelvi_követelmények")
    expected_project_roles: list[str] = Field(alias="elvárt_projektszerep")
    weights: ProjectWeights = Field(alias="súlyok")


class MentoringSeniorityRequirement(ModelBase):
    positions: list[str] = Field(alias="pozíciók")
    minimum_grade: str = Field(alias="grade_minimum")


class MentoringWeights(ModelBase):
    topic_competence: float = Field(
        alias="téma_kompetencia",
        ge=0.0,
        le=1.0,
    )
    language: float = Field(
        alias="nyelv",
        ge=0.0,
        le=1.0,
    )
    frequency: float = Field(
        alias="gyakoriság",
        ge=0.0,
        le=1.0,
    )
    domain_preference: float = Field(
        alias="szakterületi_preferencia",
        ge=0.0,
        le=1.0,
    )

    @model_validator(mode="after")
    def validate_total(self) -> MentoringWeights:
        total = self.topic_competence + self.language + self.frequency + self.domain_preference
        if abs(total - 1.0) > 1e-9:
            raise ValueError("mentoring weights must sum to 1.0")
        return self


class MentoringRequest(ModelBase):
    id: str
    name: str = Field(alias="név")
    description: str = Field(alias="igény_leírás")
    mentor_availability_required: bool = Field(alias="mentor_elérhető_kötelező")
    topics: list[str] = Field(alias="témák")
    minimum_competence_level: int | None = Field(
        default=None,
        alias="minimum_kompetenciaszint",
        ge=1,
        le=5,
    )
    preferred_competence_centers: list[str] = Field(default_factory=list, alias="preferált_cc")
    minimum_seniority: MentoringSeniorityRequirement | None = Field(
        default=None, alias="minimum_senioritás"
    )
    industry_preferences: list[str] = Field(default_factory=list, alias="iparági_preferencia")
    languages: list[str] | None = Field(default=None, alias="nyelvek")
    language_requirements: list[LanguageRequirement] | None = Field(
        default=None, alias="nyelvi_követelmények"
    )
    frequency: str = Field(alias="gyakoriság")
    domain_preference: str = Field(alias="szakterületi_preferencia")
    weights: MentoringWeights = Field(alias="súlyok")

    @model_validator(mode="after")
    def validate_language_input(self) -> MentoringRequest:
        has_languages = self.languages is not None
        has_language_requirements = self.language_requirements is not None
        if has_languages == has_language_requirements:
            raise ValueError(
                "exactly one of languages or language requirements must be provided"
            )
        return self


class ScoreComponent(ModelBase):
    raw_score: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)
    weighted_score: float = Field(ge=0.0, le=1.0)
    explanation: str

    @model_validator(mode="after")
    def validate_weighted_score_consistency(self) -> "ScoreComponent":
        expected_weighted_score = self.raw_score * self.weight
        if not math.isclose(
            self.weighted_score,
            expected_weighted_score,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            raise ValueError("weighted_score must equal raw_score * weight")
        return self


TOOL_TOPIC_PARTIAL_SCORE = 0.2


class MentorTopicResult(ModelBase):
    topic: str
    profile_skill_level: StrictInt | None = Field(default=None, ge=1, le=5)
    partial_score: float = Field(ge=0.0, le=1.0)
    minimum_required_level: StrictInt | None = Field(default=None, ge=1, le=5)
    matched: bool
    minimum_satisfied: bool
    tool_only: bool = False

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("topic must not be empty")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> "MentorTopicResult":
        if self.tool_only:
            if not self.matched or self.profile_skill_level is not None:
                raise ValueError("tool-only evidence requires a match without a skill level")
            if not math.isclose(self.partial_score, TOOL_TOPIC_PARTIAL_SCORE, abs_tol=1e-9):
                raise ValueError("tool-only evidence must use the tool partial score")
            if self.minimum_satisfied != (self.minimum_required_level is None):
                raise ValueError("tool-only evidence cannot verify a required skill level")
            return self
        if not self.matched:
            if self.profile_skill_level is not None:
                raise ValueError("unmatched topic cannot have a profile skill level")
            if not math.isclose(self.partial_score, 0.0, rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError("unmatched topic must have partial_score 0.0")
            if self.minimum_satisfied:
                raise ValueError("unmatched topic cannot satisfy the minimum")
        else:
            if self.profile_skill_level is None:
                raise ValueError("matched topic requires a profile skill level")
            expected_score = self.profile_skill_level / 5.0
            if not math.isclose(
                self.partial_score, expected_score, rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError("topic partial_score must equal profile_skill_level / 5.0")

        if self.minimum_required_level is None:
            expected_satisfied = self.matched
        else:
            expected_satisfied = (
                self.matched
                and self.profile_skill_level is not None
                and self.profile_skill_level >= self.minimum_required_level
            )
        if self.minimum_satisfied != expected_satisfied:
            raise ValueError("minimum_satisfied is inconsistent with the topic match")
        return self


class MentorLanguageResult(ModelBase):
    language: str
    minimum_required_level: str | None = None
    profile_level: str | None = None
    partial_score: float = Field(ge=0.0, le=1.0)
    matched: bool
    minimum_satisfied: bool
    implicit_default: bool = False

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("language must not be empty")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> "MentorLanguageResult":
        if self.implicit_default:
            if not self.matched or self.profile_level is not None:
                raise ValueError("implicit language evidence requires a match without a level")
            if self.minimum_satisfied != (self.minimum_required_level is None):
                raise ValueError("implicit language evidence cannot verify a required level")
            if not math.isclose(self.partial_score, float(self.minimum_satisfied), abs_tol=1e-9):
                raise ValueError("implicit language score is inconsistent with satisfaction")
            return self
        if not self.matched:
            if self.profile_level is not None:
                raise ValueError("unmatched language cannot have a profile level")
            if not math.isclose(self.partial_score, 0.0, rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError("unmatched language must have partial_score 0.0")
            if self.minimum_satisfied:
                raise ValueError("unmatched language cannot satisfy the minimum")
            return self

        if self.profile_level is None:
            raise ValueError("matched language requires a profile level")
        expected_score = 1.0 if self.minimum_satisfied else 0.0
        if self.minimum_required_level is None:
            if not self.minimum_satisfied:
                raise ValueError("language without a minimum must satisfy when matched")
            expected_score = 1.0
        if not math.isclose(
            self.partial_score, expected_score, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError("language partial_score is inconsistent with satisfaction")
        return self


class MentorFrequencyResult(ModelBase):
    requested_frequency: str
    profile_frequency: str | None = None
    rank_difference: StrictInt | None = None
    score: float = Field(ge=0.0, le=1.0)
    satisfied: bool

    @field_validator("requested_frequency", "profile_frequency")
    @classmethod
    def validate_frequency(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("frequency must not be empty")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> "MentorFrequencyResult":
        if self.profile_frequency is None:
            if self.rank_difference is not None:
                raise ValueError("missing profile frequency requires no rank difference")
            if self.score != 0.0 or self.satisfied:
                raise ValueError("missing profile frequency requires score 0.0 and unsatisfied")
            return self

        if self.rank_difference is None:
            raise ValueError("present profile frequency requires a rank difference")
        if self.score not in {0.0, 0.5, 1.0}:
            raise ValueError("frequency score must be exactly 0.0, 0.5, or 1.0")
        if self.rank_difference >= 0:
            expected_score, expected_satisfied = 1.0, True
        elif self.rank_difference == -1:
            expected_score, expected_satisfied = 0.5, False
        else:
            expected_score, expected_satisfied = 0.0, False
        if self.score != expected_score or self.satisfied != expected_satisfied:
            raise ValueError("frequency score or satisfaction is inconsistent with rank difference")
        return self


class MentorDomainPreferenceResult(ModelBase):
    competence_center_applicable: bool
    competence_center_score: float | None = Field(default=None, ge=0.0, le=1.0)
    industry_applicable: bool
    industry_score: float | None = Field(default=None, ge=0.0, le=1.0)
    domain_preference_score: float = Field(ge=0.0, le=1.0)
    matched_competence_centers: list[str]
    matched_industries: list[str]
    domain_preference_text: str

    @field_validator("domain_preference_text")
    @classmethod
    def validate_domain_preference_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("domain_preference_text must not be empty")
        return value

    @model_validator(mode="after")
    def validate_consistency(self) -> "MentorDomainPreferenceResult":
        if not self.competence_center_applicable:
            if self.competence_center_score is not None or self.matched_competence_centers:
                raise ValueError("non-applicable competence-center criterion must be empty")
        elif self.competence_center_score not in {0.0, 1.0}:
            raise ValueError("competence-center score must be exactly 0.0 or 1.0")

        if not self.industry_applicable:
            if self.industry_score is not None or self.matched_industries:
                raise ValueError("non-applicable industry criterion must be empty")
        elif self.industry_score not in {0.0, 1.0}:
            raise ValueError("industry score must be exactly 0.0 or 1.0")

        if self.competence_center_applicable and self.industry_applicable:
            expected_score = (
                0.60 * self.competence_center_score
                + 0.40 * self.industry_score
            )
        elif self.competence_center_applicable:
            expected_score = self.competence_center_score
        elif self.industry_applicable:
            expected_score = self.industry_score
        else:
            expected_score = 1.0
        if not math.isclose(
            self.domain_preference_score,
            expected_score,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            raise ValueError("domain_preference_score is inconsistent with its criteria")

        if len(self.matched_competence_centers) != len(set(self.matched_competence_centers)):
            raise ValueError("matched competence centers must not contain duplicates")
        if len(self.matched_industries) != len(set(self.matched_industries)):
            raise ValueError("matched industries must not contain duplicates")
        return self


class MentorMatchResult(ModelBase):
    profile_id: str
    profile_name: str
    request_id: str
    total_score: float = Field(ge=0.0, le=1.0)
    status: Literal["strong_match", "partial_match", "significant_gap"]
    topic_competence_score: float = Field(ge=0.0, le=1.0)
    language_score: float = Field(ge=0.0, le=1.0)
    frequency_score: float = Field(ge=0.0, le=1.0)
    domain_preference_score: float = Field(ge=0.0, le=1.0)
    score_breakdown: dict[str, ScoreComponent]
    topic_results: list[MentorTopicResult]
    matched_topics: list[str]
    missing_topics: list[str]
    below_minimum_topics: list[str]
    satisfied_topic_count: StrictInt = Field(ge=0)
    language_results: list[MentorLanguageResult]
    missing_languages: list[str]
    frequency_result: MentorFrequencyResult
    domain_preference_result: MentorDomainPreferenceResult
    warnings: list[str]

    @model_validator(mode="after")
    def validate_consistency(self) -> "MentorMatchResult":
        expected_keys = {
            "téma_kompetencia",
            "nyelv",
            "gyakoriság",
            "szakterületi_preferencia",
        }
        if set(self.score_breakdown) != expected_keys:
            raise ValueError("score_breakdown must contain exactly the four mentor components")

        expected_raw_scores = {
            "téma_kompetencia": self.topic_competence_score,
            "nyelv": self.language_score,
            "gyakoriság": self.frequency_score,
            "szakterületi_preferencia": self.domain_preference_score,
        }
        for key, expected_raw_score in expected_raw_scores.items():
            if not math.isclose(
                self.score_breakdown[key].raw_score,
                expected_raw_score,
                rel_tol=1e-9,
                abs_tol=1e-9,
            ):
                raise ValueError(f"score_breakdown raw score is inconsistent for {key}")

        weighted_total = sum(
            component.weighted_score for component in self.score_breakdown.values()
        )
        if not math.isclose(
            weighted_total, self.total_score, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError("score breakdown must sum to total_score")

        expected_matched_topics = [result.topic for result in self.topic_results if result.matched]
        expected_missing_topics = [result.topic for result in self.topic_results if not result.matched]
        expected_below_minimum = [
            result.topic
            for result in self.topic_results
            if result.matched and not result.minimum_satisfied
        ]
        if self.matched_topics != expected_matched_topics:
            raise ValueError("matched_topics is inconsistent with topic_results")
        if self.missing_topics != expected_missing_topics:
            raise ValueError("missing_topics is inconsistent with topic_results")
        if self.below_minimum_topics != expected_below_minimum:
            raise ValueError("below_minimum_topics is inconsistent with topic_results")
        if set(self.missing_topics) & set(self.below_minimum_topics):
            raise ValueError("missing topics cannot appear below minimum")
        expected_satisfied_count = sum(
            result.minimum_satisfied for result in self.topic_results
        )
        if self.satisfied_topic_count != expected_satisfied_count:
            raise ValueError("satisfied_topic_count is inconsistent with topic_results")

        expected_missing_languages = [
            result.language
            for result in self.language_results
            if not result.minimum_satisfied
        ]
        if self.missing_languages != expected_missing_languages:
            raise ValueError("missing_languages is inconsistent with language_results")
        if not math.isclose(
            self.frequency_score,
            self.frequency_result.score,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            raise ValueError("frequency_score is inconsistent with frequency_result")
        if not math.isclose(
            self.domain_preference_score,
            self.domain_preference_result.domain_preference_score,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            raise ValueError("domain_preference_score is inconsistent with its result")
        if len(self.warnings) != len(set(self.warnings)):
            raise ValueError("warnings must not contain duplicates")
        return self


class ProjectMatchResult(ModelBase):
    profile_id: str
    profile_name: str
    requirement_id: str
    total_score: float = Field(ge=0.0, le=1.0)
    status: Literal["strong_match", "partial_match", "significant_gap"]
    skills_score: float = Field(ge=0.0, le=1.0)
    industry_score: float = Field(ge=0.0, le=1.0)
    seniority_role_score: float = Field(ge=0.0, le=1.0)
    language_score: float = Field(ge=0.0, le=1.0)
    score_breakdown: dict[str, ScoreComponent]
    matched_required_skills: list[str]
    missing_required_skills: list[str]
    matched_preferred_skills: list[str]
    matched_industries: list[str]
    matched_project_roles: list[str]
    missing_required_languages: list[str]
    warnings: list[str]

    @model_validator(mode="after")
    def validate_score_breakdown(self) -> ProjectMatchResult:
        expected_keys = {
            "kötelező_kompetenciák",
            "iparági_tapasztalat",
            "senioritás_projektszerep",
            "nyelvtudás",
        }
        if set(self.score_breakdown) != expected_keys:
            raise ValueError("score_breakdown must contain exactly the four project components")
        weighted_total = sum(
            component.weighted_score for component in self.score_breakdown.values()
        )
        if abs(weighted_total - self.total_score) > 1e-9:
            raise ValueError("score breakdown must sum to total_score")
        return self
