# Experiment

Tre experiment som undersöker pipelinens (dlt → Snowflake → dbt) laddningsstrategi, materialisering och datakvalitet. Alla experiment körs mot separata scratch-scheman och ändrar aldrig RAW, SRC, CORE eller MARTS (förutom att experiment 2 bygger om faktatabellerna och återställer dem efteråt). Resultaten sparas som CSV-filer i `results/` och sammanställs i `exp_results.ipynb`.

| Experiment | Fråga | Skript |
|---|---|---|
| 1. Load strategies | Hur mycket sparar en inkrementell laddning jämfört med en fullständig? | `exp1_load_strategies.py` |
| 2. dbt materializations | Hur påverkar `view`, `table` och `incremental` byggtid och svarstid? | `exp2_materializations.py` |
| 3. Error detection | Hur många injicerade datafel fångar dbt-testerna? | `exp3_error_detection.py` |

## Slutsats

- **Laddning (experiment 1):** inkrementell laddning gav samma data som fullständig laddning på ungefär en tredjedel av tiden (cirka 19 s mot 64 s) och med omkring 108 gånger färre API-anrop. För en daglig uppdatering är den inkrementella laddningen det bättre valet.
- **Materialisering (experiment 2):** på den här datamängden (cirka 141 000 rader per faktatabell) är `table` det säkraste valet. `incremental` var långsammast vid uppdatering eftersom `MERGE` kostar mer än att bygga om en liten tabell, och `view` var långsammast på join-frågan. Fördelen med `incremental` förväntas först vid större volymer.
- **Datakvalitet (experiment 3):** dbt-testerna fångade 7 av 9 injicerade feltyper utan några falska larm. Omvänt tecken på pris och korta luckor i väderdata upptäcktes inte, eftersom negativa priser är legitima och luckgränsen ligger över felets storlek. Ett test tidigt i kedjan (`src`) gav bättre täckning än samma test längre fram, eftersom timmedelvärdet späder ut enskilda felaktiga priser.

Alla resultat gäller den här datamängden och den här miljön, och varje variant kördes få gånger (3 till 5), så siffrorna visar tendenser och inte exakta prestandagarantier.

## Förutsättningar

- Beroenden installeras med `uv sync --all-packages --group eda`.
- Experiment 1 kräver att schemana `exp1_full`, `exp1_inc` och `exp1_inc_staging` finns i Snowflake, med behörighet för rollen `LOADER` (`grant all on schema ... to role loader`).
- Experiment 3 kräver en roll som får skapa scheman (`ENGINEER` med `create schema` på `ELEC_DB`).
- Scratch-scheman tas bort när experimenten är klara.

---

## Experiment 1: Load strategies

### Syfte

Jämföra fullständig laddning (replace) med inkrementell laddning (merge) i dlt-pipelinen: hur mycket tid och hur många API-anrop sparar en daglig uppdatering?

### Metod

Experimentet jämför fullständig laddning (replace) med inkrementell laddning (merge) för dlt-pipelinen. Den fullständiga laddningen hämtar hela perioden från 2022-11-01 till och med morgondagen och ersätter tabellerna. För den inkrementella laddningen kopieras resultatet till ett eget schema, de sista sju dagarna raderas och en laddning med merge (primärnycklar: område och starttid för priser, samt station, parameter och tidpunkt för väder) startar från den senast laddade dagen. Tid och antal API-anrop mättes för båda, och korrekthet kontrollerades genom att jämföra antalet rader och vilka nycklar som finns i varje tabell. Allt laddades till separata scheman så att RAW inte påverkades, och varje variant kördes tre gånger.

### Körning

```bash
uv run --package ingestion python experiments/exp1_load_strategies.py
```

### Resultat

Båda varianterna gav identiska data. Den inkrementella laddningen tog i snitt 18,8 s mot 63,9 s för den fullständiga och behövde 56 i stället för 6 068 API-anrop. Detaljer och diagram finns i `exp_results.ipynb`. Data: `results/exp1_load_strategies.csv`.

### Begränsningar

SMHI:s API levererar hela historiken i en fil per station och parameter, så den inkrementella laddningen minskar inte antalet anrop för väderdata, bara antalet rader som skrivs. Det gäller inte elpriserna, där ett anrop hämtar en dag och område i taget. Resultatet gäller den här datamängden och bör inte översättas direkt till större volymer.

---

## Experiment 2: dbt materializations

### Syfte

Jämföra tre materialiseringar i dbt (`view`, `table` och `incremental`) med avseende på byggtid och svarstid.

### Metod

Experimentet jämför tre materialiseringar i dbt (view, table och incremental) för de två faktatabellerna `fct_price_hourly` och `fct_weather_hourly`. För varje variant gjordes först en full-refresh-körning med data fram till en brytpunkt (senaste timmen minus sju dygn), därefter en vanlig uppdateringskörning som lägger till de sista sju dygnen. Byggtiden hämtades ur dbts `run_results.json`, och svarstiden för två analysfrågor mot faktatabellerna hämtades ur Snowflakes `INFORMATION_SCHEMA.QUERY_HISTORY` (`TOTAL_ELAPSED_TIME`) med resultatcachen avstängd. Varje variant kördes fem gånger med samma warehouse (`ELEC_WH`) och samma datamängd, och slutresultatet kontrollerades genom att antalet rader i faktatabellerna var identiskt för alla varianter.

### Körning

```bash
uv run --package dbt python experiments/exp2_materializations.py
```

### Resultat

`incremental` var långsammast vid uppdatering (cirka 6,1 s mot 3,5 s för `table` och 2,8 s för `view`) eftersom `MERGE` kostar mer än att bygga om en så här liten tabell. `view` var långsammast på join-frågan (cirka 418 ms mot 263 och 276 ms). `table` och `incremental` gick inte att skilja åt på frågetid. Detaljer och diagram finns i `exp_results.ipynb`. Data: `results/exp2_materializations.csv`.

### Begränsningar

Mätningarna är gjorda på en liten datamängd (cirka 141 000 rader per faktatabell), så skillnaderna i absoluta tal blir små. Resultatet ska därför tolkas som en tendens och inte som en prestandaprognos för större volymer. Resultatcachen i Snowflake stängdes av (`USE_CACHED_RESULT = false`), men warehousets diskcache kontrollerades inte, så frågetiderna gäller ett varmt warehouse och den första repetitionen av en variant kan vara långsammare. Alla varianter mättes under samma förhållanden, så jämförelsen mellan dem påverkas inte, men de absoluta tiderna gäller inte en kall start.

### Framtida arbete

Hur resultatet påverkas av en kall start, det vill säga första frågan efter att warehouse har pausats och startats om, undersöktes inte. Det kan mätas genom att köra `alter warehouse elec_wh suspend` och `resume` mellan körningarna, vilket tömmer diskcachen.

---

## Experiment 3: Detection rate för injicerade datafel

### Syfte

Mäta hur många typiska datafel som pipelinens dbt-tester fångar.

### Metod

För varje feltyp klonades RAW-tabellerna till ett separat scratch-schema, felet injicerades med SQL i klonen, och hela dbt-projektet byggdes till egna scratch-scheman (`dbt seed`, `dbt run` och `dbt test`), så att de riktiga schemana aldrig berördes. Felen injicerades i RAW för att testerna skulle se dem efter hela kedjan (src, core, marts). Nio feltyper testades: saknat pris, dubbletter, pris utanför rimligt intervall, omvänt tecken på pris, saknade prisvärden för flera timmar, felaktig områdeskod, tidsstämpel i framtiden, temperatur utanför rimligt intervall samt saknade väderobservationer. Raderna valdes med en hash av område och tid, så att en omkörning ger samma rader, vilket gav 15 till 40 påverkade rader per feltyp. En körning utan injicerade fel (`baseline`) användes för att kontrollera att inga falska larm uppstår.

Utfallet för varje feltyp noterades som om något test larmade (fail eller warn), om ett test som stoppar bygget larmade, samt andelen av de injicerade raderna som flaggades. Experimentet kördes två gånger: före och efter att ett intervalltest (`accepted_range`) lades till på `src_elprices.price_sek_per_kwh`, för att se hur ett test tidigt i kedjan påverkar täckningen.

### Körning

```bash
uv run --package dbt python experiments/exp3_error_detection.py
```

### Resultat

Testerna fångade 7 av 9 feltyper, 6 av 9 med ett test som stoppar bygget. Omvänt tecken på pris och saknade väderobservationer upptäcktes inte. Baseline-körningen gav inga falska larm. Det nya intervalltestet på `src_elprices` höjde andelen flaggade orimliga priser från 14 av 32 till 32 av 32, men antalet upptäckta feltyper var oförändrat. Detaljer och diagram finns i `exp_results.ipynb`. Data: `results/exp3_error_detection.csv` (efter) och `results/exp3_error_detection_before.csv` (före).

### Begränsningar

En injicerad felkälla utlöser ofta flera tester, så antalet larm säger inte hur många fel som finns. Varje feltyp injicerades en gång med 15 till 40 rader, så resultaten visar vilka fel testerna kan se, inte hur ofta de skulle fångas.

---

## Referenser

- dbt Labs. [Materializations](https://docs.getdbt.com/docs/build/materializations) och [Materializations best practices](https://docs.getdbt.com/best-practices/materializations/1-guide-overview).
- dbt Labs. [About incremental models](https://docs.getdbt.com/docs/build/incremental-models-overview).
- dbt Labs. [Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests).
- dlt. [Incremental loading](https://dlthub.com/docs/general-usage/incremental-loading) och [Merge loading](https://dlthub.com/docs/general-usage/merge-loading).
- Snowflake. [Using persisted query results](https://docs.snowflake.com/en/user-guide/querying-persisted-results).

---

_LLM har använts för att generera struktur samt för att förbättr språk och gramatik i denna README.md._