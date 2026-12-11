# matchIT consultant matching POC

matchIT helps a team find consultants for project requirements and mentors for development goals. Each ranked recommendation explains how the profile fits the specific request and surfaces applicable gaps, including missing mandatory project requirements. The results support human decisions and do not assess employee performance.

The POC uses synthetic or manually reviewed pseudonymized profiles. Matching and CV generation are deterministic and use no AI or external services.

## Set up and run

Use Python 3.12. On Windows, run these commands from the repository root in PowerShell. On macOS or Linux, use `python3.12` to create the environment and `.venv/bin/python` for the remaining commands.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Open the address printed by Streamlit, normally `http://localhost:8501`. CV text fitting requires Arial or Liberation Sans regular and bold fonts. Arial supplied with Windows is the font used for the verified PowerPoint previews. Install Liberation Sans for font measurement on systems without Arial. Desktop PowerPoint is useful for visual review and is not required by the app.

## Demo workflows

1. Select a demo profile and click **Belépés**. Switch profiles by logging out with **Kijelentkezés** and selecting another profile. Demo profile selection is not production authentication.
2. In **Saját profil**, click **Profil szerkesztése** to edit the profile and **Módosítások mentése** to save. **CV letöltése** exports the saved profile's general CV.
3. In **Projektillesztés**, choose a saved requirement or create one under **Új projektigény**. Search with **Tanácsadók keresése**. The first three ranked cards show the score breakdown and requirement gaps. Their **CV letöltése** buttons export CVs tailored to the active project requirement.
4. In **Mentorkeresés**, select a predefined or personal requirement, or enter a new one. **Mentorok keresése** ranks up to three candidates and excludes the active profile. Each card includes scoring details and a general CV download.

The seed JSON files are read from [data](data/). Profile overrides, shared project requirements, and owner-specific mentor requirements are stored respectively under `.matchit/profiles/`, `.matchit/project_requirements/`, and `.matchit/mentoring_requirements/`. Successful saves survive navigation and app restarts. These Git-ignored local JSON files are not a production database. Use an isolated copy for destructive tests, and keep source data and local saves out of logs and commits.

## Code map

| Area | Responsibility |
|---|---|
| [app.py](app.py), [ui/](ui/) | Streamlit routing, demo session state, profile editing, matching forms and result cards |
| [matching/](matching/) | Pydantic models, seed loading, local JSON stores, deterministic scoring, ranking and explanations |
| [cv_generation/](cv_generation/) | Content selection and validation, plus the separate PowerPoint renderer |
| [ui/cv_download.py](ui/cv_download.py) | Reads the latest saved profile once per click, prepares a matching filename and PPTX, and delivers the file in a Streamlit fragment without rerunning the matching page |
| [templates/consultant_cv.pptx](templates/consultant_cv.pptx) | Tracked, editable single-slide template |

The [project specification](docs/project_matching_spec.md) and [mentor specification](docs/mentor_matching_spec.md) document scoring. The [CV specification](docs/cv_generation_spec.md) documents content selection, layout, and the placeholder contract.

## CV template maintenance

The editable 16:9 slide contains a header, career history, tools and languages on the left, and highlighted projects, competencies and industries on the right. To customize the template, edit the existing PowerPoint objects and preserve their names and placeholder tokens in the Selection Pane. Keep the section labels, rules, project backgrounds, and two-column geometry that the renderer uses to lay out content. Review filled samples in PowerPoint after template or font changes, especially a full CV and one with empty sections.

Project dates and descriptions depend on the source profile. The demo projects contain a single recorded year and no separate contribution text. The export can display an explicit date range or contribution when supplied through the supported data structures. It does not derive project dates from employment or infer duties from project titles.

## Verification

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m compileall -q app.py matching ui cv_generation tests scripts
git diff --check
```

For the browser regression, start the app and install Playwright in a test environment. Point the script at an installed desktop Chrome or Edge executable. Run it once per browser. The script uses P001 and does not save edits.

```powershell
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe scripts/check_mentor_language_browser.py --browser "PATH_TO_CHROME_OR_EDGE" --url http://localhost:8501
```

For final export verification, render each profile as a general CV and against each predefined project requirement. Open representative browser downloads in PowerPoint and check that all visible text fits, including cases with zero, one and three selected projects. Store previews and test outputs in an ignored directory such as `generated/` or `.venv/`.

## Known limitations and future work

- On narrow screens the sidebar starts collapsed. After navigation, dismiss it with the sidebar collapse control. The supported Streamlit navigation API does not expose a collapse action after page selection.
- Text fitting depends on installed fonts and viewer layout. The renderer uses bounded font sizes, can omit lower-priority list entries, and can reject content that exceeds the slide budget.
- Production deployment, authorization, security hardening, and AI integration are outside this POC. Future work can evaluate authenticated access, production persistence, and automated browser and Office-render checks in CI.
