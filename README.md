# Basic Services in Africa

## The Plan

### 1. Who will use it
The product is for development and infrastructure analysts, such as those on the World Bank's Africa regional teams, who need to compare access to basic services across African countries. It helps them answer three questions: which countries have the largest gaps in access to electricity, clean water, sanitation, internet and clean cooking; how many people those gaps affect; and whether the gaps are closing over time. Analysts can use these answers to decide which countries or services to look at more closely when planning projects or investment.

Yves Kalinijabo will try the product. He is an MBA and Master of Public Health (MPH) student at Boston University and a former Account Relationship Officer at Access Bank in Rwanda. His experience in banking and his focus on health projects in Africa match the analysts the product is built for. For example, I will ask him to compare Rwanda with its neighbours, a question he already knows well, so he can judge whether the answers make sense.

### 2. What they choose or type, and what they see
The user can start in one of two ways. They can pick an African subregion from a list, such as Southern Africa. Or they can type a question in plain language, such as "How does Botswana compare with its neighbours on electricity and water since 2015?" They can also choose which indicators to show and the first year to look at.

The product then shows:
- a table with each country's access rate and the estimated number of people without access, for the latest year with data;
- a chart of access rates over time, with one line per country, so the user can see which countries are catching up and which are falling behind;
- a short note under the chart saying where the numbers come from and when a country has missing years.

The answer changes with what the user picks or types. For example, a different subregion, country, indicator or start year gives a different table and chart.

### 3. Which table holds real data, and its source
`observations` holds the real data: one row per country, indicator and year, for African countries only, with no regional aggregates. My Python script loads it from the World Bank's World Development Indicators API. The indicators are access to electricity (`EG.ELC.ACCS.ZS`), basic drinking water (`SH.H2O.BASW.ZS`), basic sanitation (`SH.STA.BASS.ZS`), internet use (`IT.NET.USER.ZS`), clean cooking fuels (`EG.CFT.ACCS.ZS`), population (`SP.POP.TOTL`) and GDP per capita (`NY.GDP.PCAP.CD`). 

Before choosing the indicators, I used Python and the World Bank's `wbgapi` library to retrieve each candidate for every Sub-Saharan African country from 2010 to 2024, and counted how many country-years actually had a value. Electricity had a value for every country and year, and water, internet and GDP per capita for about 97%. Literacy and bank account ownership come from surveys run only every few years, so fewer than a quarter of country-years had a value. I left them out because a chart of them would be mostly gaps. I also checked sanitation and clean cooking for ten countries, including Egypt and Morocco, and both had a value in every year. Source: [World Development Indicators](https://databank.worldbank.org/source/world-development-indicators).

### 4. Which tables the answer comes from, and how they connect
`observations` joins `countries` on `country_code`. `countries` holds each country's name and its subregion under the United Nations' M49 standard for geographic regions (UN M49), which is how the user's subregion choice filters the data. `borders` has one row per pair of countries that share a border, loaded from GeoNames. GeoNames uses two-letter codes, which I will map to the World Bank's three-letter codes so that `borders` joins `countries` on `country_code`. The number of people without access is computed in the query as (100 − access rate) ÷ 100 × population. Sources: [UN M49](https://unstats.un.org/unsd/methodology/m49/), [GeoNames country info](https://download.geonames.org/export/dump/countryInfo.txt).

### 5. What the AI step does
A model turns the user's question into query values: a country, a comparison group (a subregion or its neighbours), the indicators and a start year. These go into the SQL query as parameters. The product needs this because users do not know the World Bank's indicator codes or which UN M49 subregion a country belongs to, and they should be able to ask in plain language. I will test it on questions whose answers I know, such as Botswana's neighbours, and the product will say so when it cannot recognise a country.

---

## How to use it

**Live app:** https://africa-basic-services.onrender.com
(On the free server the first load can take up to a minute while it wakes up.)

**Walkthrough video:** Link to be provided on submission

For development and infrastructure analysts: type a question in your own words, such as "How is Ghana doing on sanitation?", or choose a subregion, a service and a start year from the lists. The app shows key figures for the group and for any country you ask about, the latest year in a table, and the trend since your start year in a chart, using World Bank data for 54 African countries. The "Read as" line shows how your question was understood, and the lists can be used to change it.

**Run it locally:** `uv sync`, then `uv run python db/build.py`, then `uv run marimo run app.py`. The AI step needs an `OPENROUTER_API_KEY` in a `.env` file; without it, the lists still work.

## The person who tried it

_To be written after Yves tries it._

## How I know these numbers are right

**Recomputed in Python.** `check_numbers.py` takes two numbers the app shows for Southern Africa, electricity, 2024, and works each one out two separate ways: polars reads the Parquet files and a plain loop does the arithmetic, and a separate SQL query asks the DuckDB database.

| Number | Python (polars + loop) | SQL | App |
|---|---|---|---|
| Botswana, people without access | 499,186 | 499,186 | 499,186 |
| Southern Africa, overall access rate | 87.6% | 87.6% | 87.6% |

Run it with `uv run python check_numbers.py`.

**What this check would have caught.** The overall rate is weighted by population: total people with access ÷ total population. A simple average of the five country rates gives 75.9%, because South Africa (64 million people, 90.2%) counts the same as Eswatini (1.2 million). If the app had averaged the rates, the Python and SQL results would not have matched the card.

**Join row counts.** `db/build.py` counts rows before and after each join (5,574 → 5,574 → 5,574) and stops with an error if they differ. The app prints the count before and after the population join; for Southern Africa from 2015 it is 50 and 50 (5 countries × 10 years). Equal counts show the joins neither dropped nor duplicated rows.

**By hand and against the source.** Botswana 2024: (100 − 80.2) ÷ 100 × 2,521,139 = 499,185.5, which rounds to the app's 499,186. Botswana's electricity access (52.0% in 2010, 80.2% in 2024) matches World Bank DataBank.

## My SQL join and my AI step

### The SQL join

[app.py, lines 140–160](https://github.com/MaatlaM/africa-basic-services/blob/main/app.py#L140-L160)

For each country in the chosen subregion and each year from the start year, the query returns the access rate, the population, and an estimate of the people without access.

- `observations AS a` are the access-rate rows for the chosen service.
- **Join to `countries`** on `country_code` adds each country's name and UN M49 subregion, so `WHERE c.subregion = ?` keeps only the countries the user asked about.
- **Join `observations` to itself** (`AS p`) on `country_code` and `year`: for every access-rate row, it finds the population row for the same country and year. That lets the query estimate people without access as (100 − access rate) ÷ 100 × population.

**Why:** the World Bank publishes access as a percentage, but an analyst deciding where to invest needs the number of people. A country with a high rate can still have the most people without a service: South Africa has 90.2% electricity access but about 6.3 million people without it, more than the other four Southern African countries combined.

The user's choices go in as `?` parameters, never pasted into the SQL text. The app prints the row count before and after the population join (50 and 50 for Southern Africa from 2015), which shows the join neither dropped nor duplicated rows.

### The AI step

[ai_step.py](https://github.com/MaatlaM/africa-basic-services/blob/main/ai_step.py) · [app.py, the Ask cell from line 999](https://github.com/MaatlaM/africa-basic-services/blob/main/app.py#L999)

When the user clicks **Ask**, `ask_for_values` sends their sentence to a DeepSeek model through OpenRouter, with instructions listing the valid subregions, services and country names. The model returns JSON: country, subregion, service and start year. `check_values` then rejects anything not in those lists, so "Tell me about Europe" gets a message instead of a guess. Valid values fill in the dropdowns, and the same SQL query runs with them. The model never produces a number; every number comes from the database.

**Why:** the people this is for don't know World Bank indicator codes or which UN subregion a country is in. The AI step maps "Ivory Coast" to Cote d'Ivoire, "water" to basic drinking water, and Zambia to Eastern Africa.

**Tested:** 12 of 12 test sentences were read correctly (`ai_test.py`); off-topic questions are refused; with the network off, the app shows a warning and the lists keep working. Each question costs about $0.00025.

## The verification question

**What the AI gave me.** To assign each country its UN M49 subregion, the agent's first data script scraped the UN Statistics Division web page. It ran without errors, but the parser found only six countries. Had I accepted it, most African countries would have had no subregion, and every subregion comparison in the app would have been wrong.

**How I knew.** The World Bank data has 54 African countries, so six could not be right; and I know Botswana is in Southern Africa, so any result without it was wrong.

**What I changed.** I had the scraper replaced with a lookup table in `db/get_data.py` that maps each country code to its subregion and cites the UN source (https://unstats.un.org/unsd/methodology/m49/). I then checked the result: 6 countries in Northern, 18 in Eastern, 9 in Middle, 5 in Southern and 16 in Western Africa, 54 in total; Egypt and Morocco are in Northern Africa, Botswana in Southern and Rwanda in Eastern; and no regional aggregates such as "Sub-Saharan Africa" slipped in as countries. See [db/get_data.py](https://github.com/MaatlaM/africa-basic-services/blob/main/db/get_data.py) and the commit "data: fetch World Bank indicators and UN M49 subregions".

**Other AI output I did not accept as-is:**
- **Join check.** The first version of `db/build.py` only reported the row count after both joins together, so it couldn't show whether either join changed the count on its own. I had it report the count before joining, after joining `countries`, and after joining `indicators` (5,574 → 5,574 → 5,574), and stop with an error if either changes.
- **Legend order.** The agent reported that the legend was sorted from highest to lowest and added a note saying so, but it was still alphabetical. The browser console showed a "conflicting sort properties" warning: the order had been set on only one of the chart's two layers. I had it set once on the shared colour scale ([app.py, lines 764–775](https://github.com/MaatlaM/africa-basic-services/blob/main/app.py#L764-L775)).
- **Chart note.** The first "Lines close together" note called South Africa (90.2%) and Eswatini (89.3%) overlapping, though their lines are clearly apart. I tied the rule to the chart's scale and had it list each country's value.
- **Loading order.** The agent's first fix for a loading problem passed both checks but changed nothing, and its second removed the banner. Testing in a fresh browser tab caught both.

## Going further

_To be written._

