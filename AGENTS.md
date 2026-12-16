# Project instructions

## Objective

Build a proof-of-concept application that provides explainable
project and mentor matching based on pseudonymized consultant profiles.

## Technology

- Python 3.12
- Streamlit
- Pydantic
- Pytest

Do not add new frameworks, databases, or external services without
explicit approval.

## Architecture

Keep these responsibilities separated:

- data models and validation;
- data loading;
- project matching;
- mentor matching;
- result explanations;
- Streamlit UI;
- optional PowerPoint generation.

Do not implement scoring directly in Streamlit pages.

## Matching principles

- Matching indicates suitability for a specific request.
- Matching must not represent employee performance or general quality.
- Every score must be explainable.
- Missing mandatory project requirements must be displayed.
- Do not infer skills that are not present in the profile data.
- The same input must always produce the same result.

## Data protection

- Use only synthetic or manually reviewed pseudonymized data.
- Never add names, email addresses, phone numbers, or photographs.
- Never add raw consultant CVs or introduction documents.
- Never add the profile-to-person mapping to this repository.
- Do not log full profile contents.

## Testing

- Add or update tests for every scoring change.
- Cover full match, partial match, no match, and tied scores.
- Run pytest before completing a task.
- Do not change expected test results only to make tests pass.

## Out of scope

Do not implement:

- automated CV parsing;
- fully automated anonymization;
- semantic or LLM-based matching;
- employee performance scoring;
- capacity planning;
- HR integrations;
- authentication;
- production deployment;
- PowerPoint generation without explicit approval.