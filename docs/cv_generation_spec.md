# Tanácsadói CV-generálás – üzleti specifikáció

**Verzió:** v1 (MVP), 3.4.2 sablonstruktúra
**Projekt:** Consultant Matching POC  
**Kapcsolódó use case:** Project Requirement Matching  
**Kapcsolódó dokumentum:** `docs/project_matching_spec.md`  
**Sablon:** `templates/consultant_cv.pptx`

## 1. Dokumentum célja

A dokumentum az általános és projektspecifikus PowerPoint CV-generálás v1 üzleti szabályait rögzíti. A megvalósítás, az automatizált tesztek és a code review hivatkozási alapja.

A funkció célja, hogy az ajánlatkészítő a projektmatching eredménylistájából egy kiválasztott tanácsadóhoz az aktuális projektigény alapján szerkeszthető, egyslides-os szakmai önéletrajzot állíthasson elő. A CV a validált profiladatokat használja, a projekthez kapcsolódó információkat előtérbe helyezi, és a vállalati sablonba illeszti. Nem állít elő új szakmai tényeket, nem hoz staffing-döntést, és nem helyettesíti az ajánlatkészítő tartalmi ellenőrzését.

## 2. Hatókör

### 2.1 A v1 része

- CV-művelet a Project Requirement Matching találati listáján, profilonként.
- Az aktuális projektigény, profil és matching eredmény összekapcsolása.
- Determinisztikus kompetencia- és projektélmény-kiválasztás.
- Általános CV letöltése a saját profilból és a mentorajánlásokból.
- Egy előre definiált, 16:9 arányú, egyetlen slide-ot tartalmazó PPTX-sablon kitöltése.
- Szerkeszthető `.pptx` letöltése, érthető hibajelzés és manuális ellenőrzés lehetősége.

### 2.2 A v1-en kívül

- Önálló CV-menüpont és tömeges export.
- LLM, szemantikus relevancia, szinonimafelismerés és automatikus fordítás.
- Új profiladatok bekérése, profilkép, CV-szerkesztő, több sablon, DOCX/PDF-export.
- Automatikus ügyfélnek küldés, tartós CV-tárolás, automatikus jóváhagyás.
- Éles személyes adatok kezelésének teljes körű jogosultsági és adatvédelmi megoldása.

## 3. Felhasználói folyamat

1. A felhasználó kiválaszt egy projektigényt és megtekinti a rangsorolt találatokat.
2. A kiválasztott profil sorában a letöltésikonnal ellátott `CV letöltése` gomb elérhető.
3. Az alkalmazás az adott találathoz és az aktuális projektigényhez állítja össze a CV-t.
4. A felhasználó letölti a PPTX-et, megnyitja, ellenőrzi és szükség esetén szerkeszti.
5. A dokumentum csak ellenőrzés után használható fel ügyfélajánlatban.

A művelet minden megjelenített, érvényes találathoz elérhető, státusztól függetlenül. A meglévő matching-figyelmeztetések az alkalmazásban változatlanul láthatók; nem kerülnek az ügyfélnek szánt CV-be. Ha a projektigény vagy a profil megváltozik, az előző kontextusban generált dokumentum nem tölthető le új találatként.

A saját profil és a mentorajánlások letöltése ugyanazt a sablont használja, projektigény szerinti rangsorolás nélkül. A letöltés az aktuálisan mentett profilra épül.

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

A jóváhagyott PPTX ténylegesen 14 dinamikus, egyedi nevű szövegdobozt tartalmaz. Az objektumnév a kitöltés szerződéses azonosítója, nem a geometriai pozíció.

| Objektumnév | Forrás / tartalom |
|---|---|
| `CONSULTANT_NAME` | `profile.name` |
| `POSITION` | `profile.position` |
| `COMPETENCE_CENTER` | Rögzített kompetenciákból összeállított szakmai specializáció |
| `RELEVANT_SKILLS` | Kiválasztott profilkompetenciák, 6.1 szerint |
| `TOOLS` | `profile.tools`, 6.2 szerint |
| `EDUCATION` | `CVContent.career_history`, 6.3 szerint. A technikai mezőnév kompatibilitási okból maradt meg. |
| `LANGUAGES` | `profile.languages`, 6.4 szerint |
| `PROJECT_1` | Első kiválasztott projekt neve |
| `PROJECT_1_DETAILS` | Szerep • iparág • év vagy időszak, illetve rögzített hozzájárulás, ha elérhető |
| `PROJECT_2` | Második kiválasztott projekt neve |
| `PROJECT_2_DETAILS` | Szerep • iparág • év vagy időszak, illetve rögzített hozzájárulás, ha elérhető |
| `PROJECT_3` | Harmadik kiválasztott projekt neve |
| `PROJECT_3_DETAILS` | Szerep • iparág • év vagy időszak, illetve rögzített hozzájárulás, ha elérhető |
| `RELEVANT_INDUSTRIES` | Profiliparágak, 6.7 szerint |

A fejlécben a „Tanácsadói profil”, a név, a pozíció és a szakmai specializáció jelenik meg. A bal oszlop a slide 37%-a: Munkahelyek és tanulmányok, Eszközök és technológiák, Nyelvtudás. A jobb oszlopban sorrendben a Kiemelt projekttapasztalatok, a Szakmai készségek és kompetenciák, valamint az Iparági tapasztalatok szerepel. A renderer az üres szekciókat és projektblokkokat elrejti, a meglévő szekciókat pedig a rendelkezésre álló helyhez igazítja. A vállalati logó behelyezése külön sablonkarbantartási feladat.

Sablonmódosításkor meg kell őrizni az egyetlen 16:9-es slide-ot, a szerkeszthető szövegdobozokat, az objektumneveket és a velük egyező `{{MEZŐNÉV}}` helyőrzőket. A renderer a `LABEL_*`, `RULE_*` és `PROJECT_BACKGROUND_*` objektumok helyzetét, illetve láthatóságát a tartalomhoz igazítja. A `SIDEBAR` jelöli az oszlophatárt, a `FOOTER` az alsó terjedelmi határt. A feliratok vagy a geometria szerkesztése után a sablontesztek mellett teljes és hiányos exportmintát is ellenőrizni kell PowerPointban.

## 6. Tartalmi összeállítás szabályai

Az alábbi számszerű terjedelmi korlátok v1 javaslatok; a konkrét sablon vizuális tesztje során szigoríthatók. Azonos input mellett a kiválasztás és a szövegezés mindig azonos.

### 6.1 Szakmai készségek és kompetenciák

Elsőként a `matched_required_skills`, majd a `matched_preferred_skills` alapján azonosított, ténylegesen a profilban szereplő kompetenciák kerülnek be. Csoporton belül csökkenő `level`, holtversenyben normalizált név szerint növekvő sorrend. Duplikáció esetén csak egyszer, a magasabb prioritású csoportban jelenhet meg az elem. Maximum 6 kompetencia, a CV-ben a kompetencia neve jelenik meg, belső 1–5 pontszáma nem.

Az általános CV a rögzített kompetenciákból választ a profil sorrendjében. A CV szerkeszthető felsorolásban jeleníti meg a kompetenciákat. Projekt-CV-ben egyezés hiányában a szekció rejtve marad.

### 6.2 Tools & technologies

Kizárólag `profile.tools` értékei, normalizált duplikációk eltávolítása után, eredeti sorrendben, maximum 6 elem. A v1 nem állítja, hogy ezek az eszközök a konkrét projekten használatra kerültek vagy mind relevánsak a projektigényhez.

### 6.3 Munkahelyek és tanulmányok

A CV legfeljebb három munkahelyet és két tanulmányi bejegyzést jelenít meg közös listában. Az aktuális bejegyzések kerülnek előre, majd a rögzített befejező év, ennek hiányában a rögzített kezdőév alapján fordított időrend érvényesül. Holtversenyben a kezdőév, valamint a szervezet és a pozíció vagy képzés normalizált neve dönt. Ha a tartalom túllépi a szekció méretét, a renderer a lista végéről hagy el teljes bejegyzéseket.

A szervezet neve félkövér, a pozíció vagy képzés normál betűs, az év vagy időszak vállalati kék (`#008CC8`). Két rögzített év esetén évintervallum, egy év esetén az adott év látható. A „jelenleg” csak kifejezetten folyamatban lévő bejegyzésnél jelenik meg. Korábbi `CVContent` példányoknál a renderer a meglévő `education` mezőből is képes megjeleníteni a tanulmányokat.

### 6.4 Languages

A `profile.languages` tényleges nyelvi szintjei jelennek meg, a projektben kért nyelvek előre sorolásával, azon belül a követelmények sorrendjében, majd a többi nyelv eredeti sorrendjében. Maximum 4 nyelv. Formátum: nyelv – szint. A követelményben szereplő minimumszint soha nem helyettesíti a tényleges profilszintet. Nyelvvizsga-adatok v1-ben nem jelennek meg.

### 6.5 Korábbi összefoglalómező

A 3.4.2-es sablon külön szakmai összefoglaló nélkül készül. A `CVContent.project_specific_summary` kompatibilitás céljából megmaradt, és a PowerPoint-export nem használja.

### 6.6 Selected project experience

Minden `professional_experience` elemhez két független egyezés vizsgálandó:

| Feltétel | Pont |
|---|---:|
| `industry` egyezik a `requirement.industries` egyik elemével | 2 |
| `role` egyezik a `requirement.expected_project_roles` egyik elemével | 2 |

A relevanciapont 0, 2 vagy 4. Csak pozitív pontszámú projekt kerülhet a „Kiemelt projekttapasztalatok” szekcióba, maximum 3. Rendezés: pontszám csökkenő, év csökkenő, majd normalizált projektnév, szerep és iparág növekvő. Azonos projekt/szerep/iparág/év rekordok csak egyszer szerepelnek. Nulla egyezés esetén a projektszekció rejtve marad. Az általános CV fordított időrendben választ a rögzített projektekből. A CV-ben a belső relevanciapont nem látható.

A projekt címe `project`, a részletek szerepet, iparágat és a projekthez rögzített évet vagy időszakot tartalmaznak. Munkahelyi dátumból nem származtatunk projektdátumot. A jelenlegi `ProfessionalExperience` modell nem tartalmaz projektszintű eszköz- vagy kompetencialistát, részletes feladatokat vagy eredményeket. A `CVProject.contribution` külön sorban jelenhet meg, ha a hozzájárulás explicit forrásból származik. A jelenlegi adatállomány ilyen szöveget nem tartalmaz.

### 6.7 Industry experience

A `profile.industry_experience` értékei közül az egyező iparágak kerülnek előre, majd a többi tényleges profiliparág eredeti sorrendben. Normalizált duplikációk eltávolítása, maximum 4 elem. Az iparági szekció a profilban rögzített tapasztalatot mutatja.

## 7. Üres adatok és terjedelmi korlátok

A kötelező sablonmező hiánya technikai hiba; az érvényes, de üres opcionális profiladat nem az. Üres szekcióhoz üres szöveg kerül, a fel nem használt projekthelyek címe és részlete egyaránt üres. A sablonban nem maradhat `{{...}}` helyőrző. A név és a pozíció kötelező. Hiányzó specializáció esetén a mező és az elválasztó üres marad.

A tartalmat először a fenti elemszámkorlátokkal kell korlátozni. Ha a szöveg nem fér el, további, alacsonyabb prioritású teljes listaelem hagyható el. A nevet, pozíciót és egyedi szakmai tényeket nem szabad értelmüket megváltoztatva csonkolni. A renderer csak előre rögzített, olvasható formázási tartományban csökkentheti a betűméretet; ha nem alakítható ki megfelelő elrendezés, az export hibát jelez. A v1 nem hoz létre további slide-okat. A tényleges betűméret- és karakterkorlátokat a sablonvizsgálat során kell rögzíteni; a vizuális ellenőrzés nem helyettesíthető pusztán a PPTX megnyithatóságának vizsgálatával.

## 8. Kimenet és adatkezelés

- Egy szerkeszthető PPTX, pontosan egy slide, az eredeti sablon elrendezésével.
- A biztonságos fájlnév a profil nevét és projekt-CV esetén a projektigény nevét tartalmazza.
- MIME: `application/vnd.openxmlformats-officedocument.presentationml.presentation`.
- A dokumentum memóriában készül, a sablonfájl nem módosul.
- Nem exportálható belső grade, matching pontszám, státusz, hiánylista, mentorálási adat, hobbi vagy érdeklődési kör. A profil- és követelményazonosító nem kerül a slide-ra.
- A PoC során kizárólag a jóváhagyott pszeudonimizált/szintetikus profilok és ügyfélbizalmas adatot nem tartalmazó sablon használható. Éles használat előtt az exportálható projektreferenciák, adatok és jogosultságok külön ellenőrzendők. A pszeudonimizálás önmagában nem anonimizálás.
- Teljes profil, CV-tartalom és személyes adat nem kerülhet alkalmazásnaplóba.

## 9. Moduláris implementáció és publikus interfészek

A `cv_generation/models.py` határozza meg az exportálható adatokat. A `content_builder.py` és a `wording.py` állítja össze a tartalmat, a `pptx_renderer.py` pedig `python-pptx` segítségével tölti ki a sablont. A Pillow az Arial vagy a Liberation Sans fonttal méri a szöveget.

```python
build_general_cv(profile: ConsultantProfile) -> CVContent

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

A `CVContent` a kiválasztott, exportálható adatokat és a belső kontextusazonosítókat tartalmazza; a renderer csak a 14 engedélyezett sablonmezőt írja ki. A content builder nem importál Streamlitet vagy PowerPoint-könyvtárat. A renderer nem végez új matchinget. A renderer ellenőrzi, hogy pontosan egy slide és minden kötelező, egyedi nevű, szöveges shape rendelkezésre áll. A sablon meglévő formázását meg kell őrizni. A generálás nem igényel hálózati hozzáférést.

A `ui/cv_download.py` kattintáskor betölti az adott profil utolsó mentett változatát. Az export tartalma és fájlneve ugyanebből a változatból készül. Projekt-CV esetén a felület az aktuális keresés projektigényével újraszámítja az adott profil egyezéseit a CV-hez, miközben a megjelenített rangsor változatlan. A letöltés Streamlit-fragmentben fut. Sikertelen exportkor magyar hibaüzenet jelenik meg, és a találati lista használható marad.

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
| CV-AC10 | Sablonkitöltés | Mind a 14 dinamikus mező kezelve, nincs maradék helyőrző; statikus elemek megmaradnak |
| CV-AC11 | Hosszú adatok, ékezetes szöveg | Olvasható, nem túlcsorduló tartalom vagy egyértelmű exporthiba |
| CV-AC12 | Belső adatok | Tiltott mezők nem szerepelnek a slide-on |
| CV-AC13 | Projektváltás és ismételt letöltés | Mindig a kiválasztott aktuális profil és projekt CV-je érkezik |
| CV-AC14 | Matching regresszió | Eredeti project és mentor matching tesztek változatlanul sikeresek |
| CV-AC15 | Export és sablon | A sablon eredeti fájlja változatlan; a PPTX PowerPointban megnyitható |

Az automatizált ellenőrzéseket a `tests/test_cv_content_builder.py`, `tests/test_cv_template.py`, `tests/test_cv_pptx_renderer.py` és `tests/test_cv_download.py` tartalmazza. A teljes adatkészlet exportellenőrzése minden általános és projektspecifikus CV-re kiterjed. A PowerPoint-ellenőrzéshez teljes, részleges és üres projektszekcióval rendelkező exportmintákat kell megnyitni.

## 11. Korlátok

A sablon feliratai magyarul, a szakmai forrásértékek az eredeti nyelvükön jelennek meg. A jelenlegi projektadatok egyetlen évszámot tartalmaznak, részletes hozzájárulás nélkül. További ügyfélnyelvi változatok és végleges vállalati logó külön sablonkarbantartási feladatok.
