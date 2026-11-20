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
    year: int = Field(alias="év")


class Education(ModelBase):
    institution: str = Field(alias="intézmény")
    program: str = Field(alias="képzés")
    start_year: int = Field(alias="mettől")
    end_year: int = Field(alias="meddig")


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
