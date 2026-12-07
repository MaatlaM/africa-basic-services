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

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
