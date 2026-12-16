"""Decision-support summaries built from the existing project scoring outputs."""

from dataclasses import dataclass

from matching.models import ProjectMatchResult, ProjectRequirement


COMPONENTS = {
    "kötelező_kompetenciák": "Kötelező kompetenciák",
    "iparági_tapasztalat": "Iparági tapasztalat",
    "senioritás_projektszerep": "Senioritás és projektszerep",
    "nyelvtudás": "Nyelvtudás",
}


@dataclass(frozen=True)
class ProjectEvidence:
    strengths: tuple[str, ...]
    mandatory_gaps: tuple[str, ...]
    other_gaps: tuple[str, ...]
    unmatched_preferences: tuple[str, ...]


def mandatory_gap_count(result: ProjectMatchResult) -> int:
    return len(set(result.missing_required_skills)) + len(set(result.missing_required_languages))


def project_evidence(result: ProjectMatchResult, requirement: ProjectRequirement) -> ProjectEvidence:
    strengths = []
    mandatory = []
    other = []
    for label, values in (
        ("Egyező kötelező kompetenciák", result.matched_required_skills),
        ("Egyező iparági tapasztalat", result.matched_industries),
        ("Egyező projektszerepek", result.matched_project_roles),
        ("Egyező előnyt jelentő kompetenciák", result.matched_preferred_skills),
    ):
        if values:
            strengths.append(f"{label}: {', '.join(values)}")

    fulfilled_languages = dict.fromkeys(
        f"{language.language} {language.minimum_level}"
        for language in requirement.language_requirements
        if language.required and language.language not in result.missing_required_languages
    )
    if fulfilled_languages:
        strengths.append(f"Teljesített kötelező nyelvi minimumok: {', '.join(fulfilled_languages)}")
    if result.seniority_role_score == 1.0:
        strengths.append("A profil szintje eléri a szenioritási minimumot, és a pozíció egyezik.")

    if result.missing_required_skills:
        mandatory.append(f"A profilban nem szerepel: {', '.join(result.missing_required_skills)}")
    if result.missing_required_languages:
        mandatory.append(
            f"A profil alapján nem teljesülő nyelvi minimum: {', '.join(result.missing_required_languages)}"
        )
    if any(warning.startswith("A profil grade-je ") for warning in result.warnings):
        other.append(f"A profil szintje a megadott minimum ({requirement.seniority.minimum_grade}) alatt van.")
    if requirement.industries and not result.matched_industries:
        label = "Preferált iparág" if requirement.industry_preferred else "Megadott iparág"
        other.append(f"{label}: nincs egyezés a profilban.")
    if requirement.expected_project_roles and not result.matched_project_roles:
        other.append("A profilban nincs egyező korábbi projektszerep.")
    if "A profil pozíciója nem szerepel az elfogadott pozíciók között." in result.warnings:
        other.append("A profilban szereplő pozíció eltér az elfogadott pozícióktól.")
    unmatched = tuple(dict.fromkeys(
        skill for skill in requirement.preferred_skills if skill not in result.matched_preferred_skills
    ))
    return ProjectEvidence(tuple(strengths), tuple(mandatory), tuple(other), unmatched)
