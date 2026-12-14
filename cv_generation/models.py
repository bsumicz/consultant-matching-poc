from __future__ import annotations

from pydantic import Field, computed_field, field_validator

from matching.models import ModelBase


class CVProject(ModelBase):
    """A selected, positively relevant project experience entry."""

    project: str
    details: str = ""
    contribution: str = ""
    role: str = ""

    @field_validator("project")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("CV project text must not be empty")
        return value


class CVEducation(ModelBase):
    """Source-backed education fields laid out independently in PowerPoint."""

    institution: str
    degree: str
    period: str = ""


class CVCareerEntry(ModelBase):
    """A dated employment or education record for the combined section."""

    organization: str
    description: str
    period: str = ""


class CVContent(ModelBase):
    """Validated, exportable content for one profile and project requirement."""

    profile_id: str
    requirement_id: str
    consultant_name: str
    position: str
    # Retain the template-facing name. This field now carries the client-facing specialization.
    competence_center: str = ""
    relevant_skills: list[str] = Field(max_length=6)
    tools: list[str] = Field(max_length=6)
    education: list[CVEducation | str] = Field(max_length=2)
    career_history: list[CVCareerEntry] = Field(default_factory=list, max_length=5)
    languages: list[str] = Field(max_length=4)
    project_specific_summary: str
    selected_projects: list[CVProject] = Field(max_length=3)
    relevant_industries: list[str] = Field(max_length=4)

    @field_validator(
        "profile_id",
        "requirement_id",
        "consultant_name",
        "position",
        "project_specific_summary",
    )
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("CV content text must not be empty")
        return value

    @computed_field
    @property
    def project_1(self) -> str:
        return self.selected_projects[0].project if self.selected_projects else ""

    @computed_field
    @property
    def project_1_details(self) -> str:
        return self.selected_projects[0].details if self.selected_projects else ""

    @computed_field
    @property
    def project_2(self) -> str:
        return self.selected_projects[1].project if len(self.selected_projects) > 1 else ""

    @computed_field
    @property
    def project_2_details(self) -> str:
        return self.selected_projects[1].details if len(self.selected_projects) > 1 else ""

    @computed_field
    @property
    def project_3(self) -> str:
        return self.selected_projects[2].project if len(self.selected_projects) > 2 else ""

    @computed_field
    @property
    def project_3_details(self) -> str:
        return self.selected_projects[2].details if len(self.selected_projects) > 2 else ""
