# Mentor matching üzleti specifikáció

## 1. Dokumentum célja

Ez a dokumentum a Consultant Matching POC mentor matching funkciójának üzleti és technikai szabályait rögzíti. A megvalósítás, az automatizált tesztelés és a code review hivatkozási alapja.

A mentor matching célja, hogy egy kiválasztott mentorálási igényhez rangsorolja a megfelelő mentorprofilokat strukturált, determinisztikus és magyarázható szabályok alapján.

A Streamlit munkafolyamatot a [README](../README.md), a mentorajánlásokból letölthető általános CV-t a [CV-specifikáció](cv_generation_spec.md) ismerteti. Ez a dokumentum a matching szabályaira összpontosít.

A mentorilleszkedési eredmény:

- kizárólag az adott mentorálási igényhez való illeszkedést mutatja;
- nem a munkatárs általános szakmai vagy mentori minősítése;
- nem hoz automatikus mentor-kijelölési döntést;
- azonos bemenet esetén azonos eredményt ad;
- minden pontszámhoz visszakövethető magyar magyarázatot biztosít;
- csak szintetikus profiladatokat használ.

> A szakterületi preferencia szabad szöveges megjegyzése tájékoztató jellegű. A pontozás a strukturált preferenciákat használja.

---

## 2. Hatókör

### 2.1 A v1 része

- mentorálásra elérhető profilok előszűrése;
- téma- és kompetenciaegyezés pontozása;
- minimum kompetenciaszint figyelembevétele;
- nyelvi egyezés pontozása;
- gyakorisági kompatibilitás pontozása;
- preferált kompetenciaközpontok és iparági preferenciák pontozása;
- találati státusz meghatározása;
- determinisztikus rangsorolás;
- Top 3 mentorjelölt előállítása;
- egyezések, hiányok és figyelmeztetések visszaadása;
- magyar nyelvű, determinisztikus pontszámmagyarázatok.

### 2.2 A v1-en kívül

- online, személyes vagy hibrid kapcsolattartási forma pontozása;
- naptári elérhetőség és időpontfoglalás;
- aktuális mentori kapacitás vagy maximális mentoráltszám;
- mentorálási tapasztalat éveinek pontozása;
- visszajelzések vagy értékelések használata;
- személyiség-, kommunikációs vagy pszichometriai matching;
- fuzzy vagy szemantikus szövegegyezés;
- embedding- vagy LLM-alapú matching;
- automatikus mentor-kijelölés;
- HR-, staffing- vagy naptárrendszer-integráció.

### 2.3 Kapcsolattartási forma

A mentorálás minden esetben személyes keretben történik. Emiatt a kapcsolattartási forma:

- nem profilmező;
- nem mentorálási igénymező;
- nem pontozási dimenzió;
- nem jelenik meg a matching eredményben;
- nem jelenik meg választható frontend-preferenciaként.

---

## 3. Bemeneti objektumok

A matching motor kizárólag validált Pydantic objektumokkal dolgozik:

- `ConsultantProfile`;
- `MentoringRequest`.

A matching motor nem:

- olvas közvetlenül JSON-fájlokat;
- kezel magyar JSON-aliasokat;
- végez fájlbetöltést;
- duplikálja a loader vagy a Pydantic modellek validációját;
- módosítja a bemeneti profil- vagy igényobjektumokat.

A jelenlegi adatkészlet:

- 50 szintetikus tanácsadói profil;
- 8 mentorálási igény;
- 25 mentorálásra elérhető profil;
- 25 mentorálásra nem elérhető profil.

---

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
| `adatelemzés`, `adat elemzés` | nincs egyezés |

---

## 5. Előszűrés: mentorálási elérhetőség

A `MentoringRequest.mentor_availability_required` mező határozza meg, hogy a mentorálási elérhetőség kötelező szűrő-e.

### 5.1 Kötelező elérhetőség

Ha:

```text
mentor_availability_required = True
```

akkor csak olyan profil pontozható és rangsorolható, ahol:

```text
profile.mentor_available = True
```

A nem elérhető profil:

- nem kap pontszámot;
- nem kerül a rangsorba;
- nem jelenik meg részleges találatként sem.

### 5.2 Nem kötelező elérhetőség

Ha:

```text
mentor_availability_required = False
```

akkor minden profil pontozható. A nem elérhető profil kapjon determinisztikus figyelmeztetést:

```text
A profil jelenleg nem jelzett mentorálási elérhetőséget.
```

### 5.3 Technikai követelmény

A rangsoroló függvény nem hagyhat ki csendben más okból profilt. Kizárás kizárólag a fenti explicit előszűrés alapján történhet.

---

## 6. Összpontszám

Az összpontszám az adott mentorálási igényben tárolt súlyok alapján készül. A súlyokat tilos fixen beégetni a pontozási kódba.

```text
összpontszám =
    téma-kompetenciapont × téma-kompetencia súlya
  + nyelvi pont × nyelvi súly
  + gyakoriságpont × gyakorisági súly
  + szakterületi pont × szakterületi súly
```

A jelenlegi mentorálási igények súlyai:

| Dimenzió | Súly |
|---|---:|
| Téma és kompetencia | 0,55 |
| Nyelv | 0,15 |
| Gyakoriság | 0,15 |
| Szakterületi preferencia | 0,15 |

Minden nyers komponenspont, súlyozott komponenspont és összpontszám `0,0–1,0` tartományban marad.

A számítás során nem szabad kerekíteni. A százalékos formázás a frontend feladata.

---

## 7. Téma- és kompetenciaegyezés

### 7.1 Forrásmezők

Mentorálási igény:

- `topics`;
- `minimum_competence_level`.

Profil:

- `skills[].name`;
- `skills[].level`
- `tools[]` (rögzített eszköznév, kompetenciaszint nélkül).

### 7.2 Témánkénti pontozás

Minden igényelt témához meg kell keresni az azonos normalizált nevű profilkompetenciát.

Ha a készség megtalálható:

```text
téma-részpont = készségszint / 5
```

Ha a profilban sem a kompetencia, sem az eszköz nem szerepel:

```text
téma-részpont = 0
```

Ha a témához nincs rögzített kompetencia, de a normalizált neve egyezik egy eszköz nevével, az eszközegyezés 0,20 részpontot ér. Ez az eszköz ismeretét jelzi, és nem rendel hozzá kompetenciaszintet. Megadott minimumszint esetén a szint teljesítése igazolatlan. Ha ugyanaz a téma kompetenciaként is szerepel, kizárólag a rögzített kompetenciaszint számít.

A teljes téma-kompetenciapont:

```text
téma-kompetenciapont = téma-részpontok számtani átlaga
```

Példa:

| Igényelt téma | Mentor szintje | Részpont |
|---|---:|---:|
| adatelemzés | 4 | 0,80 |
| adatvizualizáció | 5 | 1,00 |
| stakeholder-menedzsment | hiányzik | 0,00 |

```text
téma-kompetenciapont = (0,80 + 1,00 + 0,00) / 3 = 0,60
```

### 7.3 Minimum kompetenciaszint

Ha az igény tartalmaz `minimum_competence_level` értéket, akkor minden megtalált témánál ellenőrizni kell, hogy a mentor készségszintje eléri-e a minimumot.

A minimum kompetenciaszint:

- nem változtatja meg a `szint / 5` részpontképletet;
- kötelező megfelelési jelzőt ad;
- meghatározza a hiány- és figyelmeztetéslistát;
- befolyásolja a találati státuszt.

Példa minimumszinttel:

```text
minimum_competence_level = 3
```

| Mentor szintje | Részpont | Minimum teljesül? |
|---:|---:|---|
| 5 | 1,00 | igen |
| 4 | 0,80 | igen |
| 3 | 0,60 | igen |
| 2 | 0,40 | nem |
| 1 | 0,20 | nem |
| hiányzik | 0,00 | nem |

### 7.4 Eredménylisták

A motor gyűjtse össze:

- `matched_topics`: megtalált témák;
- `missing_topics`: hiányzó témák;
- `below_minimum_topics`: megtalált, de minimum alatti témák;
- témánként a profil készségszintjét és részpontját.

A hiányzó téma és a minimum alatti szint:

- nem zárja ki automatikusan a profilt;
- determinisztikus magyar figyelmeztetést generál;
- megakadályozza az `strong_match` státuszt.

### 7.5 Adathibák

- Üres `topics` lista esetén `ValueError` szükséges.
- Ha egy profilban ugyanaz a normalizált kompetencianév többször szerepel, `ValueError` szükséges.
- A motor nem választhat csendben a duplikált értékek közül.

---

## 8. Nyelvi pontozás

A mentorálási igény pontosan az egyik nyelvi reprezentációt tartalmazza:

- egyszerű `languages` lista; vagy
- strukturált `language_requirements` lista.

### 8.1 Egyszerű nyelvlista

Ha az igény minimumszint nélküli nyelvlistát használ:

| Feltétel | Nyelvi részpont |
|---|---:|
| A mentor beszéli a nyelvet | 1,00 |
| A mentor nem beszéli a nyelvet | 0,00 |

A teljes nyelvi pont az egyedi részpontok számtani átlaga.

A magyar a demóadatok alapértelmezett nyelve. Minimumszint nélküli magyar nyelvi igénynél a hiányzó profilbejegyzés mellett is jár az 1,00 részpont. Ha az igény CEFR-szintet ad meg, azt a profilban rögzített szint alapján kell elbírálni. Hiányzó bejegyzés esetén a kért szint igazolatlan, a részpont 0,00.

### 8.2 Strukturált nyelvi követelmények

CEFR-rangsor:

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

| Feltétel | Nyelvi részpont |
|---|---:|
| A nyelv megvan, és a mentor eléri vagy meghaladja a minimumszintet | 1,00 |
| A nyelv megvan, de a mentor szintje alacsonyabb | 0,00 |
| A nyelv hiányzik | 0,00 |

A strukturált követelmények nyelvi pontja az egyedi részpontok átlaga.

### 8.3 Hiányok és hibák

A nem teljesített nyelvi feltételek kerüljenek a `missing_languages` listába.

A nyelvi hiány:

- nem zárja ki automatikusan a profilt;
- nulla részpontot kap;
- magyar figyelmeztetést generál;
- megakadályozza az `strong_match` státuszt.

Adathibák:

- üres nyelvlista vagy nyelvi követelménylista esetén `ValueError`;
- ismeretlen CEFR-szint esetén `ValueError`;
- duplikált normalizált profilnyelv esetén `ValueError`.

---

## 9. Gyakorisági kompatibilitás

### 9.1 Gyakorisági sorrend

```python
FREQUENCY_RANK = {
    "negyedévente": 1,
    "havonta": 2,
    "kéthetente": 3,
    "hetente": 4,
}
```

A magasabb érték gyakoribb rendelkezésre állást jelent.

### 9.2 Pontozás

A mentor profiljában található `mentoring_frequency` értéket össze kell vetni az igény `frequency` értékével.

| Mentor vállalása az igényhez képest | Pont |
|---|---:|
| Ugyanolyan gyakori vagy gyakoribb | 1,00 |
| Pontosan egy fokozattal ritkább | 0,50 |
| Legalább két fokozattal ritkább | 0,00 |

Példák:

| Igény | Mentor vállalása | Pont |
|---|---|---:|
| kéthetente | hetente | 1,00 |
| kéthetente | kéthetente | 1,00 |
| kéthetente | havonta | 0,50 |
| kéthetente | negyedévente | 0,00 |
| havonta | kéthetente | 1,00 |
| havonta | havonta | 1,00 |
| havonta | negyedévente | 0,50 |

### 9.3 Hiányzó és ismeretlen gyakoriság

- Mentorálásra elérhető profilnál a hiányzó gyakoriság modellvalidációs hiba.
- Ismeretlen profil- vagy igénygyakoriság esetén `ValueError` szükséges.
- A minimum alatti gyakoriság nem kizáró feltétel, de figyelmeztetést generál.

---

## 10. Szakterületi preferencia

A szakterületi dimenzió strukturált forrásmezői:

- `preferred_competence_centers`;
- `industry_preferences`.

A szabad szöveges `domain_preference` a v1-ben:

- megjelenítendő üzleti információ;
- pontszámmagyarázat része lehet;
- nem kerül automatikus nyelvi értelmezésre;
- közvetlenül nem módosítja a pontszámot.

### 10.1 Preferált kompetenciaközpont pontozása

| Feltétel | CC-pont |
|---|---:|
| Nincs megadva preferált CC | nem alkalmazható alszempont |
| A mentor CC-je szerepel a listában | 1,00 |
| A mentor CC-je nem szerepel a listában | 0,00 |

A CC-eltérés nem kizáró feltétel.

### 10.2 Iparági preferencia pontozása

| Feltétel | Iparági pont |
|---|---:|
| Nincs megadva iparági preferencia | nem alkalmazható alszempont |
| Legalább egy iparági tapasztalat egyezik | 1,00 |
| Nincs egyezés | 0,00 |

A profil `industry_experience` mezőjét kell összevetni az igény `industry_preferences` mezőjével.

### 10.3 Teljes szakterületi pont

| Megadott strukturált preferenciák | Szakterületi pont |
|---|---|
| Csak preferált CC | `CC-pont` |
| Csak iparági preferencia | `iparági pont` |
| CC és iparág is | `CC-pont × 0,60 + iparági pont × 0,40` |
| Egyik sem | `1,00` |

A hiányzó alszempontot nem szabad automatikusan `1,00` értékkel bevenni a 60/40 képletbe. Csak a ténylegesen megadott preferenciákat kell pontozni.

### 10.4 Aktuális igények értelmezése

| Igény | Pontozott strukturált preferencia |
|---|---|
| `MENTOR-001` | `BI CC` vagy `ACE CC` |
| `MENTOR-002` | nincs strukturált preferencia, szakterületi pont `1,00` |
| `MENTOR-003` | `ACE CC` |
| `MENTOR-004` | `SI&S CC` |
| `MENTOR-005` | `CO&FI CC` |
| `MENTOR-006` | `O&O CC` vagy `PS&HC CC` |
| `MENTOR-007` | `IGHT&AUT CC` 60%, `autóipar` 40% |
| `MENTOR-008` | nincs strukturált preferencia, szakterületi pont `1,00` |

### 10.5 Szabad szöveges preferenciák korlátja

A jelenlegi értékek:

- `Hasonló terület`;
- `Bármi`;
- `Preferáltan más terület`.

Ezeket a v1 nem értelmezi automatikusan, mert az „azonos”, „hasonló” vagy „más” terület meghatározásához hiányzik a mentorált kiinduló kompetenciaközpontja vagy profilazonosítója.

---

## 11. Találati státusz

A belső státuszértékek:

- `strong_match`;
- `partial_match`;
- `significant_gap`.

### 11.1 Erős találat

```text
összpontszám >= 0,75
ÉS nincs hiányzó téma
ÉS nincs minimum kompetenciaszint alatti téma
ÉS minden nyelvi feltétel teljesül
```

### 11.2 Részleges találat

```text
összpontszám >= 0,50
ÉS az erős találat feltételei nem teljesülnek maradéktalanul
```

### 11.3 Jelentős eltérés

```text
összpontszám < 0,50
```

A gyakorisági vagy szakterületi eltérés önmagában nem akadályozza az `strong_match` státuszt, ha az összpontszám és a kötelező téma- és nyelvi feltételek teljesülnek.

---

## 12. Determinisztikus rangsorolás

A mentorjelöltek rendezési sorrendje:

1. `total_score`, csökkenő;
2. `topic_competence_score`, csökkenő;
3. minimumszintet teljesítő témák száma, csökkenő;
4. `frequency_score`, csökkenő;
5. `profile_id`, növekvő.

A rendezés teljes pontosságú belső pontszámokkal történik, nem kerekített százalékokkal.

A rangsorolás:

- új listát ad vissza;
- nem módosítja a bemeneti profillistát;
- azonos bemenetnél azonos sorrendet ad;
- az előszűrt profilokon dolgozik;
- hibás profil pontozási hibáját nem nyeli el.

---

## 13. Nyilvános API – tervezet

```python
score_mentor_match(
    profile: ConsultantProfile,
    request: MentoringRequest,
) -> MentorMatchResult
```

```python
rank_mentor_matches(
    profiles: list[ConsultantProfile],
    request: MentoringRequest,
    limit: int | None = None,
) -> list[MentorMatchResult]
```

`rank_mentor_matches` viselkedése:

| `limit` értéke | Eredmény |
|---|---|
| `None` | minden előszűrt találat |
| `3` | Top 3 |
| `0` | üres lista |
| negatív érték | `ValueError` |
| nem egész vagy nem `None` | `TypeError` |
| elérhető találatok számánál nagyobb | minden elérhető találat |

Ha a mentorálási elérhetőség kötelező és háromnál kevesebb elérhető mentor marad, a függvény az összes elérhető találatot adja vissza.

---

## 14. Eredménymodellek – tervezet

### 14.1 `MentorScoreComponent`

A projektmatching `ScoreComponent` modellje újrahasználható, ha a jelentése és validációja változatlan:

- `raw_score`: `0,0–1,0`;
- `weight`: `0,0–1,0`;
- `weighted_score`: `0,0–1,0`;
- `explanation`: magyar nyelvű, determinisztikus szöveg.

Konzisztencia:

```text
weighted_score = raw_score × weight
```

### 14.2 `MentorMatchResult`

Javasolt mezők:

- `profile_id`;
- `profile_name`;
- `request_id`;
- `total_score`;
- `status`;
- `topic_competence_score`;
- `language_score`;
- `frequency_score`;
- `domain_preference_score`;
- `score_breakdown`;
- `matched_topics`;
- `missing_topics`;
- `below_minimum_topics`;
- `satisfied_topic_count`;
- `language_results`;
- `missing_languages`;
- `frequency_result`;
- `matched_competence_centers`;
- `matched_industries`;
- `warnings`.

A `score_breakdown` pontos kulcskészlete:

- `téma_kompetencia`;
- `nyelv`;
- `gyakoriság`;
- `szakterületi_preferencia`.

Konzisztencia:

```text
total_score = a négy weighted_score összege
```

---

## 15. Magyarázatok és figyelmeztetések

A magyarázatok és figyelmeztetések:

- magyar nyelvűek;
- rövidek;
- determinisztikusak;
- nem generatív szövegek;
- csak strukturált adatokból készülnek.

### 15.1 Magyarázatpéldák

```text
A mentor a 3 igényelt témából 2 témában rendelkezik kompetenciával.
```

```text
A mentor minden megtalált témában eléri a minimum kompetenciaszintet.
```

```text
A mentor teljesíti a megadott nyelvi feltételeket.
```

```text
A mentor a kért gyakoriságnál egy fokozattal ritkábban elérhető.
```

```text
A mentor kompetenciaközpontja szerepel a preferált központok között.
```

```text
Az igény nem tartalmaz strukturált szakterületi preferenciát.
```

### 15.2 Figyelmeztetések javasolt sorrendje

1. mentorálási elérhetőség, ha nem kötelező, de nincs jelölve;
2. hiányzó témák, az igény sorrendjében;
3. minimum alatti témák, az igény sorrendjében;
4. nem teljesített nyelvi feltételek;
5. gyakorisági eltérés;
6. preferált CC eltérés;
7. iparági preferencia eltérés.

### 15.3 Figyelmeztetéspéldák

```text
Hiányzó mentorálási téma: adatvizualizáció
```

```text
A(z) adatelemzés kompetenciaszintje nem éri el a 3-as minimumot.
```

```text
A mentor nem teljesíti a(z) angol B2 nyelvi követelményt.
```

```text
A mentor a kért gyakoriságnál ritkábban elérhető.
```

```text
A mentor kompetenciaközpontja nem szerepel a preferált központok között.
```

```text
A mentor nem rendelkezik a preferált iparági tapasztalattal.
```

---

## 16. Integrációs elvárások

A jelenlegi szintetikus adatokkal:

- 50 profil tölthető be;
- 8 mentorálási igény tölthető be;
- 25 mentorálásra elérhető profil található;
- kötelező mentor-elérhetőség esetén minden igény a 25 elérhető profilra pontozható;
- várhatóan összesen `25 × 8 = 200` előszűrt mentorilleszkedési eredmény állítható elő;
- minden igényhez előállítható legfeljebb Top 3;
- minden pontszám `0,0–1,0` tartományban marad;
- két egymást követő futás azonos sorrendet és pontszámokat ad;
- a profil- és igényobjektumok változatlanok maradnak;
- a forrás JSON-fájlok byte-szinten változatlanok maradnak.

Az integrációs teszt ne rögzítsen előre konkrét nyertes profilazonosítókat addig, amíg a Top 3 eredményeket üzletileg nem validáltuk.

---

## 17. Tesztelési követelmények – magas szint

A későbbi implementáció legalább az alábbi tesztcsoportokat tartalmazza:

1. szövegnormalizálás;
2. mentor-elérhetőségi előszűrés;
3. téma- és kompetenciapontozás;
4. minimum kompetenciaszint;
5. egyszerű nyelvlista;
6. strukturált nyelvi követelmény;
7. gyakorisági pontozás;
8. preferált CC pontozás;
9. iparági preferencia pontozás;
10. összpontszám és súlyozás;
11. találati státuszok és határértékek;
12. magyar magyarázatok és figyelmeztetések;
13. determinisztikus rangsorolás és limitkezelés;
14. inputok változatlansága;
15. teljes `50 × 8`, illetve előszűrés után várható `25 × 8` integráció;
16. forrásadatok sértetlensége.

---

## 18. Implementációs minőségi szabályok

- Minden publikus és belső függvény használjon típusjelölést.
- A pontozó segédfüggvények legyenek rövidek és egy felelősségűek.
- Ne legyen globális módosítható állapot.
- A szöveg-, nyelv- és gyakorisági rangsor lehet modulkonstans.
- A scoring függvények ne olvassanak JSON-t.
- A scoring modul ne importáljon Streamlitet.
- Ne legyen hálózati hozzáférés vagy véletlenszerűség.
- A rendszer ne naplózza a teljes profiladatokat.
- Hibát nem szabad széles `except Exception` blokkal elnyelni.
- A megvalósítás ne tartalmazzon a v1-hez nem szükséges absztrakciókat.
- A projektmatchingből közös helper csak akkor emelhető ki, ha az nem változtatja meg a már jóváhagyott projektmatching viselkedését.
- A mentor matching ne módosítsa a projektmatching publikus API-ját vagy tesztelt eredményeit.

---

## 19. Nyitott döntések

A specifikáció implementáció előtti review-jában az alábbiakat kell véglegesíteni:

1. **Nem kötelező mentor-elérhetőség:** valóban pontozzuk-e a nem elérhető profilokat figyelmeztetéssel, vagy mindig alkalmazzuk az előszűrést?
2. **Minimum kompetenciaszint:** megfelelő-e, hogy nem módosítja a `szint / 5` pontot, csak megfelelési jelző és státuszfeltétel?
3. **Egyszerű nyelvlista:** elegendő-e a nyelv meglétét vizsgálni minimumszint nélkül?
4. **Gyakoriság:** a profilérték valóban maximálisan vállalható gyakoriságot jelent-e, így a gyakoribb vállalás kielégítheti a ritkább igényt?
5. **Szakterületi 60/40:** megfelelő-e a CC 60% és iparág 40% belső aránya, ha mindkettő meg van adva?
6. **Strukturált preferencia hiánya:** megfelelő-e az `1,00` pont, ha sem CC-, sem iparági preferencia nincs?
7. **Szabad szöveges domain preference:** maradjon-e kizárólag információs mező a v1-ben?
8. **Státusz:** megfelelő-e, hogy a gyakorisági és szakterületi eltérés nem tiltja az `strong_match` státuszt?
9. **Előszűrt integrációs darabszám:** mind a 8 aktuális igényben kötelező-e a mentorálási elérhetőség, és így ténylegesen `200` eredmény várható-e?

---

## 20. Javasolt fejlesztési bontás

A specifikáció jóváhagyása után a Codex-feladatok javasolt sorrendje:

1. eredménymodellek és közös konstansok;
2. mentor-elérhetőségi előszűrés;
3. téma- és kompetenciapontozás;
4. nyelvi pontozás;
5. gyakorisági pontozás;
6. szakterületi preferencia pontozása;
7. teljes `score_mentor_match()`;
8. `rank_mentor_matches()` és Top 3;
9. teljes adatintegrációs teszt;
10. branch-review és javítások;
11. pull request a `dev` ágra.
