# Projektspecifikus CV-generálás – üzleti specifikáció

**Verzió:** v1 (MVP) – jóváhagyásra előkészített specifikáció  
**Projekt:** Consultant Matching POC  
**Kapcsolódó use case:** Project Requirement Matching  
**Kapcsolódó dokumentum:** `docs/project_matching_spec.md`  
**Sablon:** `templates/consultant_cv.pptx`

## 1. Dokumentum célja

A dokumentum a projektspecifikus PowerPoint CV-generálás v1 üzleti szabályait rögzíti. A megvalósítás, az automatizált tesztek és a code review hivatkozási alapja.

A funkció célja, hogy az ajánlatkészítő a projektmatching eredménylistájából egy kiválasztott tanácsadóhoz az aktuális projektigény alapján szerkeszthető, egyslides-os szakmai önéletrajzot állíthasson elő. A CV a validált profiladatokat használja, a projekthez kapcsolódó információkat előtérbe helyezi, és a vállalati sablonba illeszti. Nem állít elő új szakmai tényeket, nem hoz staffing-döntést, és nem helyettesíti az ajánlatkészítő tartalmi ellenőrzését.

## 2. Hatókör

### 2.1 A v1 része

- CV-művelet a Project Requirement Matching találati listáján, profilonként.
- Az aktuális projektigény, profil és matching eredmény összekapcsolása.
- Determinisztikus kompetencia- és projektélmény-kiválasztás.
- Tényszerű, sablonalapú szakmai összefoglaló.
- Egy előre definiált, 16:9 arányú, egyetlen slide-ot tartalmazó PPTX-sablon kitöltése.
- Szerkeszthető `.pptx` letöltése, érthető hibajelzés és manuális ellenőrzés lehetősége.

### 2.2 A v1-en kívül

- Mentor matchinghez kapcsolódó CV, önálló CV-menüpont, tömeges export.
- LLM, szemantikus relevancia, szinonimafelismerés és automatikus fordítás.
- Új profiladatok bekérése, profilkép, CV-szerkesztő, több sablon, DOCX/PDF-export.
- Automatikus ügyfélnek küldés, tartós CV-tárolás, automatikus jóváhagyás.
- Éles személyes adatok kezelésének teljes körű jogosultsági és adatvédelmi megoldása.

## 3. Felhasználói folyamat

1. A felhasználó kiválaszt egy projektigényt és megtekinti a rangsorolt találatokat.
2. A kiválasztott profil sorában a CV-ikon vagy a rövid `CV` feliratú letöltési művelet elérhető.
3. Az alkalmazás az adott találathoz és az aktuális projektigényhez állítja össze a CV-t.
4. A felhasználó letölti a PPTX-et, megnyitja, ellenőrzi és szükség esetén szerkeszti.
5. A dokumentum csak ellenőrzés után használható fel ügyfélajánlatban.

A művelet minden megjelenített, érvényes találathoz elérhető, státusztól függetlenül. A meglévő matching-figyelmeztetések az alkalmazásban változatlanul láthatók; nem kerülnek az ügyfélnek szánt CV-be. Ha a projektigény vagy a profil megváltozik, az előző kontextusban generált dokumentum nem tölthető le új találatként.

## 4. Bemenetek és konzisztencia

A generátor validált Pydantic objektumokkal dolgozik:

- `ConsultantProfile`: a CV szakmai tényadatainak forrása.
- `ProjectRequirement`: a tartalmi fókusz forrása.
- `ProjectMatchResult`: a meglévő matching egyezéseinek forrása.

Kötelező ellenőrzések: `match_result.profile_id == profile.id`, illetve `match_result.requirement_id == requirement.id`. Az egyező ID önmagában nem igazolja az adatok frissességét: a felületnek az aktuális matching futásból származó objektumokat együtt kell átadnia. Eltérés esetén `ValueError` szükséges. A megjelölt egyezéseknek a profil és a követelmény adataival összhangban kell lenniük; hibás egyezés nem jeleníthető meg.

A generátor nem olvas közvetlenül JSON-fájlt, nem módosít bemeneti objektumot, nem írja felül a matching pontszámokat. Szöveges összehasonlításhoz a meglévő specifikáció szerinti normalizálás alkalmazandó:

```python
" ".join(value.strip().casefold().split())
```

A megjelenítéshez az eredeti profilértékeket kell használni; a normalizált alak csak összehasonlításra szolgál.

## 5. A sablon mezői

A jóváhagyott PPTX ténylegesen 15 dinamikus, egyedi nevű szövegdobozt tartalmaz. Az objektumnév a kitöltés szerződéses azonosítója, nem a geometriai pozíció.

| Objektumnév | Forrás / tartalom |
|---|---|
| `CONSULTANT_NAME` | `profile.name` |
| `POSITION` | `profile.position` |
| `COMPETENCE_CENTER` | `profile.competence_center` |
| `RELEVANT_SKILLS` | Kiválasztott profilkompetenciák, 6.1 szerint |
| `TOOLS` | `profile.tools`, 6.2 szerint |
| `EDUCATION` | `profile.education`, 6.3 szerint |
| `LANGUAGES` | `profile.languages`, 6.4 szerint |
| `PROJECT_SPECIFIC_SUMMARY` | Tényszerű összefoglaló, 6.5 szerint |
| `PROJECT_1` | Első kiválasztott projekt neve |
| `PROJECT_1_DETAILS` | Szerep • iparág • év |
| `PROJECT_2` | Második kiválasztott projekt neve |
| `PROJECT_2_DETAILS` | Szerep • iparág • év |
| `PROJECT_3` | Harmadik kiválasztott projekt neve |
| `PROJECT_3_DETAILS` | Szerep • iparág • év |
| `RELEVANT_INDUSTRIES` | Profiliparágak, 6.7 szerint |

A szekciócímek, elválasztók, háttér, lábléc, oldalszám és a `COMPANY_LOGO` helyőrző statikus elemek. Ezeket a renderer nem módosítja. A tényleges vállalati logó behelyezése külön sablonkarbantartási feladat.

## 6. Tartalmi összeállítás szabályai

Az alábbi számszerű terjedelmi korlátok v1 javaslatok; a konkrét sablon vizuális tesztje során szigoríthatók. Azonos input mellett a kiválasztás és a szövegezés mindig azonos.

### 6.1 Core competencies

Elsőként a `matched_required_skills`, majd a `matched_preferred_skills` alapján azonosított, ténylegesen a profilban szereplő kompetenciák kerülnek be. Csoporton belül csökkenő `level`, holtversenyben normalizált név szerint növekvő sorrend. Duplikáció esetén csak egyszer, a magasabb prioritású csoportban jelenhet meg az elem. Maximum 6 kompetencia, a CV-ben a kompetencia neve jelenik meg, belső 1–5 pontszáma nem.

Ha nincs egyező kompetencia, a szekció üres marad; nem töltjük fel automatikusan irreleváns kompetenciákkal. A szekció nem állíthatja, hogy minden elvárás teljesül.

### 6.2 Tools & technologies

Kizárólag `profile.tools` értékei, normalizált duplikációk eltávolítása után, eredeti sorrendben, maximum 6 elem. A v1 nem állítja, hogy ezek az eszközök a konkrét projekten használatra kerültek vagy mind relevánsak a projektigényhez.

### 6.3 Education

Maximum 2 tanulmányi bejegyzés, csökkenő `end_year`, majd `start_year`, holtversenyben intézmény és képzés normalizált neve alapján. Megjelenítés: intézmény – képzés (befejezés éve). Nem következtetünk a végzettség megszerzésére olyan mezőből, amely ezt nem igazolja.

### 6.4 Languages

A `profile.languages` tényleges nyelvi szintjei jelennek meg, a projektben kért nyelvek előre sorolásával, azon belül a követelmények sorrendjében, majd a többi nyelv eredeti sorrendjében. Maximum 4 nyelv. Formátum: nyelv – szint. A követelményben szereplő minimumszint soha nem helyettesíti a tényleges profilszintet. Nyelvvizsga-adatok v1-ben nem jelennek meg.

### 6.5 Professional summary

A szöveg 1–3 rövid, determinisztikus mondatból áll, célzottan a meglévő pozíció, szakterület, egyező kompetenciák és iparágak alapján. Például: „[Pozíció] munkakörben dolgozik, szakterülete: [szakterület]. A projekt szempontjából releváns kompetenciái: [kompetenciák]. Releváns iparági tapasztalatai: [iparágak].” A hiányzó adatokhoz tartozó mondat kimarad. Nem generálható tapasztalati évszám, teljesítményállítás, ügyfélnév vagy konkrét projektfeladat nem igazolt információból.

A sablon szekciócímei angol nyelvűek; v1-ben a profiladatok eredeti nyelven maradnak, az összefoglaló magyar szövegsablonnal készül. A teljesen egységes angol ügyfélverzió külön fordítási és terminológiai döntést igényel.

### 6.6 Selected project experience

Minden `professional_experience` elemhez két független egyezés vizsgálandó:

| Feltétel | Pont |
|---|---:|
| `industry` egyezik a `requirement.industries` egyik elemével | 2 |
| `role` egyezik a `requirement.expected_project_roles` egyik elemével | 2 |

A relevanciapont 0, 2 vagy 4. Csak pozitív pontszámú projekt kerülhet a `SELECTED PROJECT EXPERIENCE` szekcióba, maximum 3. Rendezés: pontszám csökkenő, év csökkenő, majd normalizált projektnév, szerep és iparág növekvő. Azonos projekt/szerep/iparág/év rekordok csak egyszer szerepelnek. Nulla egyezés esetén a projektmezők üresen maradnak; nincs automatikus irreleváns feltöltés. A CV-ben a belső relevanciapont nem látható.

A projekt címe `project`, a részletek `role • industry • year` alakban jelennek meg. A jelenlegi `ProfessionalExperience` modell nem tartalmaz projektszintű eszköz- vagy kompetencialistát, részletes feladatokat vagy eredményeket. Ezek nem következtethetők ki a profil általános készségeiből.

### 6.7 Industry experience

A `profile.industry_experience` értékei közül az egyező iparágak kerülnek előre, majd a többi tényleges profiliparág eredeti sorrendben. Normalizált duplikációk eltávolítása, maximum 4 elem. Az általános iparági tapasztalat nem minősül automatikusan projektrelevánsnak; a szakmai összefoglalóban csak az egyezők nevezhetők relevánsnak.

## 7. Üres adatok és terjedelmi korlátok

A kötelező sablonmező hiánya technikai hiba; az érvényes, de üres opcionális profiladat nem az. Üres szekcióhoz üres szöveg kerül, a fel nem használt projekthelyek címe és részlete egyaránt üres. A sablonban nem maradhat `{{...}}` helyőrző. A név, pozíció és szakterület üres vagy csak whitespace értéke esetén az export hibát jelez, mert az alapvető azonosító információ hiányzik.

A tartalmat először a fenti elemszámkorlátokkal kell korlátozni. Ha a szöveg nem fér el, további, alacsonyabb prioritású teljes listaelem hagyható el, az összefoglaló rövidebb változata választható. A nevet, pozíciót és egyedi szakmai tényeket nem szabad értelmüket megváltoztatva csonkolni. A renderer csak előre rögzített, olvasható formázási tartományban csökkentheti a betűméretet; ha nem alakítható ki megfelelő elrendezés, az export hibát jelez. A v1 nem hoz létre további slide-okat. A tényleges betűméret- és karakterkorlátokat a sablonvizsgálat során kell rögzíteni; a vizuális ellenőrzés nem helyettesíthető pusztán a PPTX megnyithatóságának vizsgálatával.

## 8. Kimenet és adatkezelés

- Egy szerkeszthető PPTX, pontosan egy slide, az eredeti sablon elrendezésével.
- Fájlnév: `CV_<profile_id>_<requirement_id>.pptx`; a fájlnév-összetevők biztonságos karakterekre alakítandók.
- MIME: `application/vnd.openxmlformats-officedocument.presentationml.presentation`.
- A dokumentum memóriában készül, a sablonfájl nem módosul.
- Nem exportálható belső grade, matching pontszám, státusz, hiánylista, mentorálási adat, hobbi vagy érdeklődési kör. A profil- és követelményazonosító nem kerül a slide-ra.
- A PoC során kizárólag a jóváhagyott pszeudonimizált/szintetikus profilok és ügyfélbizalmas adatot nem tartalmazó sablon használható. Éles használat előtt az exportálható projektreferenciák, adatok és jogosultságok külön ellenőrzendők. A pszeudonimizálás önmagában nem anonimizálás.
- Teljes profil, CV-tartalom és személyes adat nem kerülhet alkalmazásnaplóba. A fájlnévben szereplő azonosítók belső demóazonosítók; éles használatnál felülvizsgálandók.

## 9. Moduláris implementáció és publikus interfészek

Javasolt új modulok: `cv_generation/models.py`, `cv_generation/content_builder.py`, `cv_generation/pptx_renderer.py`, `templates/consultant_cv.pptx`. A `requirements.txt` bővítendő `python-pptx` függőséggel. A Streamlit-integráció a tényleges projektmatching találati listát megvalósító UI-ágban történik.

```python
build_project_cv(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
    match_result: ProjectMatchResult,
) -> CVContent

render_cv_pptx(
    content: CVContent,
    template_path: Path,
) -> bytes
```

A `CVContent` a kiválasztott, exportálható adatokat és a belső kontextusazonosítókat tartalmazza; a renderer csak a 15 engedélyezett sablonmezőt írja ki. A content builder nem importál Streamlitet vagy PowerPoint-könyvtárat. A renderer nem végez új matchinget. A renderer ellenőrzi, hogy pontosan egy slide és minden kötelező, egyedi nevű, szöveges shape rendelkezésre áll. A sablon meglévő formázását meg kell őrizni. A generálás nem igényel hálózati hozzáférést.

A felület kis találati listánál előre generálhatja a fájlokat, vagy kattintásra állíthatja elő azokat. A letöltési művelet kulcsa a profil és az aktuális projekt kontextusához kötött. Hiba esetén a találati lista továbbra is használható, az érintett CV letöltése nem engedélyezett, és érthető hibaüzenet jelenik meg.

## 10. Elfogadási kritériumok és tesztelés

| ID | Teszteset | Elvárt eredmény |
|---|---|---|
| CV-AC01 | Érvényes profil és követelmény | Letölthető, szerkeszthető, egyetlen slide-os PPTX |
| CV-AC02 | Azonos input kétszer | Azonos kiválasztott tartalom és sorrend (nem szükségszerűen azonos bináris bájtok) |
| CV-AC03 | Két eltérő, ténylegesen más egyezéseket adó követelmény | Megfelelően eltérő CV-fókusz, változatlan tényadatok |
| CV-AC04 | Hiányzó kötelező kompetencia vagy nyelv | Nincs kitalált kompetencia vagy megemelt nyelvi szint |
| CV-AC05 | Projekt szerep- és iparági egyezések | 4/2/0 relevanciapont és meghatározott sorrend; 0 pontos projekt kimarad |
| CV-AC06 | Duplikált vagy eltérő írásmódú érték | Normalizált egyezés, duplikációmentes megjelenítés |
| CV-AC07 | 0–2 releváns projekt, üres opcionális listák | Használható dokumentum, fel nem használt mezők üresek |
| CV-AC08 | Hibás vagy eltérő ID, elavult UI-kontextus | Hibás dokumentum nem tölthető le |
| CV-AC09 | Hiányzó, duplikált vagy nem szöveges sablonmező | Érthető technikai hiba, nincs hibás export |
| CV-AC10 | Sablonkitöltés | Mind a 15 dinamikus mező kezelve, nincs maradék helyőrző; statikus elemek megmaradnak |
| CV-AC11 | Hosszú adatok, ékezetes szöveg | Olvasható, nem túlcsorduló tartalom vagy egyértelmű exporthiba |
| CV-AC12 | Belső adatok | Tiltott mezők nem szerepelnek a slide-on |
| CV-AC13 | Projektváltás és ismételt letöltés | Mindig a kiválasztott aktuális profil és projekt CV-je érkezik |
| CV-AC14 | Matching regresszió | Eredeti project és mentor matching tesztek változatlanul sikeresek |
| CV-AC15 | Export és sablon | A sablon eredeti fájlja változatlan; a PPTX PowerPointban megnyitható |

Javasolt tesztfájlok: `tests/test_cv_content_builder.py`, `tests/test_cv_pptx_renderer.py`, `tests/test_cv_integration.py`. A meglévő szintetikus adatokon minden profil–projekt párosra futtatható content-builder teszt; a tényleges PPTX-export vizsgálata legalább reprezentatív normál, üres és hosszú tartalmú eseteken szükséges. A hétfői demó előtt manuális PowerPoint-vizuális ellenőrzés is szükséges, két eltérő projektigénnyel ugyanarra a profilra, amennyiben a tesztadatok ezt lehetővé teszik.

## 11. Nyitott döntések és v1 jóváhagyás

- A javasolt 6/6/2/4/3/4 elemszámkorlátok és a 2+2 projekt-relevanciapontozás jóváhagyása.
- Nulla releváns projekt esetén üres szekció megtartása vagy külön semleges szöveg alkalmazása (jelen specifikáció az üres mezőt választja).
- A sablon angol feliratai és magyar/eredeti nyelvű tartalma megfelel-e a hétfői demó céljának; ügyfélverzió nyelvi követelményei.
- Végleges vállalati logó, arculat és vizuális terjedelmi korlátok.
- Az aktuális Streamlit UI-ág integrációs alapjának kijelölése.

A fenti döntések a v1 javasolt alapértelmezései, nem már implementált vagy üzletileg jóváhagyott szabályok. Jóváhagyás után a specifikáció a feature branch fejlesztési alapja.
