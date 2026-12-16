# Projektmatching üzleti specifikáció

## 1. Dokumentum célja

Ez a dokumentum a Consultant Matching POC projektmatching-funkciójának v1 üzleti szabályait rögzíti. A dokumentum a megvalósítás, az automatizált tesztek és a code review elsődleges hivatkozási alapja.

A projektmatching célja, hogy egy kiválasztott projektigényhez rangsorolja a tanácsadói profilokat strukturált, determinisztikus és magyarázható szabályok alapján.

A Streamlit munkafolyamatot a [README](../README.md), a találati kártyákról elérhető projektspecifikus CV-t a [CV-specifikáció](cv_generation_spec.md) ismerteti. Ez a dokumentum a matching szabályaira összpontosít.

A projektilleszkedési eredmény:

- kizárólag az adott projektigényhez való illeszkedést mutatja;
- nem munkatársi teljesítményértékelés;
- nem hoz automatikus staffing-döntést;
- azonos bemenet esetén mindig azonos eredményt ad;
- minden pontszámhoz visszakövethető magyarázatot biztosít.

## 2. Hatókör

### 2.1 A v1 része

- kötelező kompetenciák pontozása;
- iparági tapasztalat pontozása;
- senioritás és projektszerep pontozása;
- nyelvtudás pontozása;
- előnyt jelentő kompetenciák gyűjtése;
- találati státusz meghatározása;
- determinisztikus rangsorolás;
- Top 3 találat előállítása;
- egyezések, hiányok és figyelmeztetések megjelenítéséhez szükséges eredménystruktúra.

### 2.2 A v1-en kívül

- fuzzy vagy szemantikus szövegegyezés;
- embedding- vagy LLM-alapú matching;
- automatikus szinonimafelismerés;
- kapacitás- és elérhetőségi adatok;
- díjszint vagy költség alapú kiválasztás;
- automatikus staffing-döntés;
- mentor matching szabályai, amelyeket a [mentor-specifikáció](mentor_matching_spec.md) tárgyal.

## 3. Bemeneti objektumok

A matching motor kizárólag validált Pydantic objektumokkal dolgozik:

- `ConsultantProfile`;
- `ProjectRequirement`.

A matching motor nem:

- olvas közvetlenül JSON-fájlokat;
- kezel magyar JSON-aliasokat;
- végez fájlbetöltést;
- duplikál loader- vagy Pydantic-validációt.

## 4. Szövegnormalizálás

Minden szöveges összehasonlítás előtt ugyanazt a determinisztikus normalizálást kell alkalmazni:

```python
" ".join(value.strip().casefold().split())
```

A normalizálás:

- eltávolítja a kezdő és záró szóközöket;
- kis- és nagybetűtől független összehasonlítást biztosít;
- az ismétlődő szóközöket egy szóközre cseréli.

A normalizálás nem:

- távolít el ékezeteket;
- távolít el írásjeleket;
- alakít át szinonimákat;
- végez fuzzy vagy szemantikus egyezést.

Példák:

| Értékek | Eredmény |
|---|---|
| `Power BI`, ` power bi `, `POWER BI` | egyezés |
| `Power BI`, `PowerBI` | nincs egyezés |
| `Power BI`, `MS Power BI` | nincs egyezés |

## 5. Összpontszám

Az összpontszám az adott projektigényben tárolt súlyok alapján készül. A súlyokat tilos fixen beégetni a pontozási kódba.

```text
összpontszám =
    kompetenciapont × kötelező kompetenciák súlya
  + iparági pont × iparági tapasztalat súlya
  + senioritás-projektszerep pont × senioritás-projektszerep súlya
  + nyelvi pont × nyelvtudás súlya
```

A jelenlegi projektigények jellemző súlyai:

| Dimenzió | Súly |
|---|---:|
| Kötelező kompetenciák | 0,50 |
| Iparági tapasztalat | 0,20 |
| Senioritás és projektszerep | 0,15 |
| Nyelvtudás | 0,15 |

Minden nyers komponenspont, súlyozott komponenspont és összpontszám `0,0–1,0` tartományban marad.

A számítás során nem szabad kerekíteni. A százalékos formázás a prezentációs réteg feladata.

## 6. Kötelező kompetenciák

### 6.1 Forrásmezők

Projektigény:

- `mandatory_skills`.

Profil:

- `skills[].name`;
- `skills[].level`.

### 6.2 Pontozás

Minden kötelező kompetenciához meg kell keresni az azonos normalizált nevű profilkompetenciát.

```text
kompetencia-részpont = készségszint / 5
```

Ha a kompetencia hiányzik:

```text
kompetencia-részpont = 0
```

A teljes kompetenciapont a részpontok számtani átlaga:

```text
kompetenciapont = részpontok összege / kötelező kompetenciák száma
```

Példa:

| Kompetencia | Profilszint | Részpont |
|---|---:|---:|
| adatelemzés | 4 | 0,80 |
| adatvizualizáció | 5 | 1,00 |
| projektmenedzsment | 3 | 0,60 |
| stakeholder-menedzsment | hiányzik | 0,00 |

```text
kompetenciapont = (0,80 + 1,00 + 0,60 + 0,00) / 4 = 0,60
```

### 6.3 Hiányzó kötelező kompetenciák

A hiányzó kötelező kompetencia:

- nem zárja ki automatikusan a profilt;
- nulla részpontot kap;
- bekerül a `missing_required_skills` listába;
- magyar nyelvű figyelmeztetést generál.

Az egyező kötelező kompetenciák bekerülnek a `matched_required_skills` listába.

### 6.4 Adathibák

- Üres `mandatory_skills` lista esetén `ValueError` szükséges.
- Ha egy profilban ugyanaz a normalizált kompetencianév többször szerepel, `ValueError` szükséges.
- A motor nem választhat csendben a duplikált értékek közül.

## 7. Előnyt jelentő kompetenciák

A `preferred_skills` mező v1-ben nem növeli az összpontszámot.

A motor összegyűjti az egyező értékeket:

- `matched_preferred_skills`.

Az egyező előnyös kompetenciák száma csak determinisztikus holtverseny-feloldási szempont.

A nem egyező előnyös kompetenciák nem generálnak figyelmeztetést.

## 8. Iparági tapasztalat

### 8.1 Forrásmezők

Projektigény:

- `industries`.

Profil:

- `industry_experience`.

### 8.2 Pontozás

| Feltétel | Iparági pont |
|---|---:|
| A projekt nem ad meg iparágat | 1,00 |
| Legalább egy normalizált iparág egyezik | 1,00 |
| Nincs egyező iparág | 0,00 |

Egyetlen egyező iparág teljes pontot ér. A v1 nem használ arányos iparági pontozást.

Az egyező forrásértékek bekerülnek a `matched_industries` listába.

Az iparági eltérés:

- nem kizáró feltétel;
- magyar nyelvű figyelmeztetést generál, ha a projekt megadott iparági elvárást.

## 9. Senioritás és projektszerep

A teljes `seniority_role_score` két egyenlő részre oszlik:

```text
senioritás-projektszerep pont =
    senioritáspont × 0,50
  + projektszereppont × 0,50
```

## 9.1 Senioritáspont

A senioritáspont belső bontása:

```text
senioritáspont =
    grade-pont × 0,70
  + pozíciópont × 0,30
```

### 9.1.1 Grade-sorrend

```python
GRADE_RANK = {
    "J1": 1,
    "J2": 2,
    "T1": 3,
    "T2": 4,
    "T3": 5,
    "V1": 6,
    "V2": 7,
    "V3": 8,
    "PR": 9,
    "PA": 10,
}
```

### 9.1.2 Grade-pont

| Profil grade-je a minimumhoz képest | Pont |
|---|---:|
| Eléri vagy meghaladja | 1,00 |
| Pontosan egy ranggal alacsonyabb | 0,50 |
| Legalább két ranggal alacsonyabb | 0,00 |

Ismeretlen profil- vagy minimum-grade esetén `ValueError` szükséges. A hibaüzenetnek tartalmaznia kell az ismeretlen értéket.

### 9.1.3 Pozíciópont

- Ha a profil normalizált pozíciója szerepel az elfogadott `positions` listában: `1,00`.
- Egyébként: `0,00`.

A pozícióeltérés nem kizáró feltétel, de figyelmeztetést generál.

## 9.2 Projektszereppont

Projektigény:

- `expected_project_roles`.

Profil:

- `professional_experience[].role`.

Pontozás:

| Feltétel | Pont |
|---|---:|
| Legalább egy normalizált szerep egyezik | 1,00 |
| Nincs egyező szerep | 0,00 |

Minden egyező forrásszerepet össze kell gyűjteni a `matched_project_roles` listába.

Üres `expected_project_roles` lista esetén `ValueError` szükséges.

## 10. Nyelvtudás

### 10.1 Nyelvi szintsorrend

```python
LANGUAGE_LEVEL_RANK = {
    "A1": 1,
    "A2": 2,
    "B1": 3,
    "B2": 4,
    "C1": 5,
    "C2": 6,
}
```

### 10.2 Egy nyelvi követelmény pontozása

| Feltétel | Részpont |
|---|---:|
| A nyelv megvan, és a profil eléri vagy meghaladja a minimumszintet | 1,00 |
| A nyelv megvan, de a profil szintje alacsonyabb | 0,00 |
| A nyelv hiányzik | 0,00 |

Ismeretlen profil- vagy követelményszint esetén `ValueError` szükséges. A hibaüzenetnek tartalmaznia kell az ismeretlen értéket.

### 10.3 Kötelező és opcionális nyelvek

Ha csak kötelező követelmények vannak:

```text
nyelvi pont = kötelező nyelvi részpontok átlaga
```

Ha csak opcionális követelmények vannak:

```text
nyelvi pont = opcionális nyelvi részpontok átlaga
```

Ha mindkét típus van:

```text
nyelvi pont =
    kötelező részpontok átlaga × 0,80
  + opcionális részpontok átlaga × 0,20
```

Üres `language_requirements` lista esetén `ValueError` szükséges.

A nem teljesített kötelező nyelvek bekerülnek a `missing_required_languages` listába. Az opcionális nyelvek hiánya nem kerül ebbe a listába.

A hiányzó vagy nem megfelelő szintű kötelező nyelv:

- nem zárja ki automatikusan a profilt;
- nulla részpontot kap;
- magyar nyelvű figyelmeztetést generál.

## 11. Kizárási elv

A v1 nem alkalmaz automatikus szakmai kizárást.

A profil nem esik ki automatikusan, ha:

- kötelező kompetencia hiányzik;
- nincs iparági egyezés;
- grade-je alacsonyabb;
- pozíciója eltér;
- nincs releváns projektszerepe;
- nem teljesíti a kötelező nyelvi minimumot.

Ehelyett nulla vagy részpontot kap, és az eltérés megjelenik az eredményben.

Technikai vagy üzleti adathiba esetén viszont a motor hibát jelez. Példák:

- ismeretlen grade;
- ismeretlen nyelvi szint;
- üres kötelező kompetencialista;
- üres elvárt projektszereplista;
- üres nyelvi követelménylista;
- duplikált normalizált profilkompetencia.

## 12. Találati státusz

A belső státuszértékek:

- `strong_match`;
- `partial_match`;
- `significant_gap`.

### 12.1 Erős találat

```text
összpontszám >= 0,75
ÉS nincs hiányzó kötelező kompetencia
ÉS nincs hiányzó kötelező nyelv
```

### 12.2 Részleges találat

```text
összpontszám >= 0,50
ÉS az erős találat feltételei nem teljesülnek maradéktalanul
```

### 12.3 Jelentős eltérés

```text
összpontszám < 0,50
```

A státusz kizárólag a kiválasztott projekthez való illeszkedést írja le.

## 13. Determinisztikus rangsorolás

A találatok rendezési sorrendje:

1. `total_score`, csökkenő;
2. `skills_score`, csökkenő;
3. `seniority_role_score`, csökkenő;
4. `matched_preferred_skills` elemszáma, csökkenő;
5. `profile_id`, növekvő.

A rendezés teljes pontosságú belső pontszámokkal történik, nem kerekített százalékokkal.

A rangsorolás:

- új listát ad vissza;
- nem módosítja a bemeneti profillistát;
- azonos bemenetnél mindig azonos sorrendet ad.

## 14. Nyilvános API

A projektmatching modul tervezett nyilvános függvényei:

```python
score_project_match(
    profile: ConsultantProfile,
    requirement: ProjectRequirement,
) -> ProjectMatchResult
```

```python
rank_project_matches(
    profiles: list[ConsultantProfile],
    requirement: ProjectRequirement,
    limit: int | None = None,
) -> list[ProjectMatchResult]
```

`rank_project_matches` viselkedése:

| `limit` értéke | Eredmény |
|---|---|
| `None` | minden találat |
| `3` | Top 3 |
| `0` | üres lista |
| negatív érték | `ValueError` |
| profildarabszámnál nagyobb | minden elérhető találat |

## 15. Eredménymodellek

### 15.1 `ScoreComponent`

Mezők:

- `raw_score`: `0,0–1,0`;
- `weight`: `0,0–1,0`;
- `weighted_score`: `0,0–1,0`;
- `explanation`: magyar nyelvű, determinisztikus szöveg.

Konzisztencia:

```text
weighted_score = raw_score × weight
```

### 15.2 `ProjectMatchResult`

Kötelező mezők:

- `profile_id`;
- `profile_name`;
- `requirement_id`;
- `total_score`;
- `status`;
- `skills_score`;
- `industry_score`;
- `seniority_role_score`;
- `language_score`;
- `score_breakdown`;
- `matched_required_skills`;
- `missing_required_skills`;
- `matched_preferred_skills`;
- `matched_industries`;
- `matched_project_roles`;
- `missing_required_languages`;
- `warnings`.

A `score_breakdown` pontos kulcskészlete:

- `kötelező_kompetenciák`;
- `iparági_tapasztalat`;
- `senioritás_projektszerep`;
- `nyelvtudás`.

Konzisztencia:

```text
total_score = a négy weighted_score összege
```

## 16. Magyarázatok és figyelmeztetések

A magyarázatok és figyelmeztetések:

- magyar nyelvűek;
- rövidek;
- determinisztikusak;
- nem generatív vagy valószínűségi szövegek.

Példák:

```text
A profil a 4 kötelező kompetenciából 3-mal rendelkezik.
```

```text
A profil rendelkezik a megadott iparági tapasztalatok egyikével.
```

```text
A profil grade-je egy szinttel alacsonyabb a minimumértéknél.
```

```text
A profil teljesíti az angol C1 nyelvi követelményt.
```

Figyelmeztetéspéldák:

```text
Hiányzó kötelező kompetencia: stakeholder-menedzsment
```

```text
A profil nem rendelkezik a megadott iparági tapasztalattal.
```

```text
A profil nem teljesíti az angol C1 nyelvi követelményt.
```

## 17. Integrációs elvárások

A jelenlegi szintetikus adatokkal:

- 50 profil tölthető be;
- 8 projektigény tölthető be;
- minden profil minden projektigényre pontozható;
- összesen 400 érvényes `ProjectMatchResult` állítható elő;
- minden projektigényhez előállítható Top 3;
- minden pontszám `0,0–1,0` tartományban marad;
- két egymást követő teljes futás azonos sorrendet és pontszámokat ad.

A v1 integrációs teszt nem rögzíti előre, mely profiloknak kell az első három helyen szerepelniük. A kézzel validált referencia-Top 3 eredmények későbbi munkacsomagban készülnek.

## 18. Implementációs minőségi szabályok

- Minden publikus és belső függvény használjon típusjelölést.
- A pontozó segédfüggvények legyenek rövidek és egy felelősségűek.
- Ne legyen globális módosítható állapot.
- A grade- és nyelvi rangsor lehet modulkonstans.
- A scoring függvények ne olvassanak JSON-t.
- A scoring modul ne importáljon Streamlitet.
- Ne legyen hálózati hozzáférés vagy véletlenszerűség.
- A rendszer ne naplózza a teljes profiladatokat.
- Hibát nem szabad széles `except Exception` blokkal elnyelni.
- A megvalósítás ne tartalmazzon a v1-hez nem szükséges absztrakciókat.
