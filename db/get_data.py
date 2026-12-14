from pathlib import Path

import polars as pl
import requests


WORLD_BANK_COUNTRIES_URL = (
    "https://api.worldbank.org/v2/country?format=json&per_page=400"
)
WORLD_BANK_INDICATOR_URL = "https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}"
DATA_DIR = Path(__file__).parent / "data"
YEARS = range(2010, 2025)
# UN M49 subregion assignments: https://unstats.un.org/unsd/methodology/m49/
AFRICAN_SUBREGIONS = {
    "DZA": "Northern Africa",
    "EGY": "Northern Africa",
    "LBY": "Northern Africa",
    "MAR": "Northern Africa",
    "SDN": "Northern Africa",
    "TUN": "Northern Africa",
    "ESH": "Northern Africa",
    "BDI": "Eastern Africa",
    "COM": "Eastern Africa",
    "DJI": "Eastern Africa",
    "ERI": "Eastern Africa",
    "ETH": "Eastern Africa",
    "IOT": "Eastern Africa",
    "ATF": "Eastern Africa",
    "KEN": "Eastern Africa",
    "MDG": "Eastern Africa",
    "MWI": "Eastern Africa",
    "MUS": "Eastern Africa",
    "MYT": "Eastern Africa",
    "MOZ": "Eastern Africa",
    "REU": "Eastern Africa",
    "RWA": "Eastern Africa",
    "SYC": "Eastern Africa",
    "SOM": "Eastern Africa",
    "SSD": "Eastern Africa",
    "UGA": "Eastern Africa",
    "TZA": "Eastern Africa",
    "ZMB": "Eastern Africa",
    "ZWE": "Eastern Africa",
    "AGO": "Middle Africa",
    "CMR": "Middle Africa",
    "CAF": "Middle Africa",
    "TCD": "Middle Africa",
    "COG": "Middle Africa",
    "COD": "Middle Africa",
    "GNQ": "Middle Africa",
    "GAB": "Middle Africa",
    "STP": "Middle Africa",
    "BWA": "Southern Africa",
    "SWZ": "Southern Africa",
    "LSO": "Southern Africa",
    "NAM": "Southern Africa",
    "ZAF": "Southern Africa",
    "BEN": "Western Africa",
    "BFA": "Western Africa",
    "CPV": "Western Africa",
    "CIV": "Western Africa",
    "GMB": "Western Africa",
    "GHA": "Western Africa",
    "GIN": "Western Africa",
    "GNB": "Western Africa",
    "LBR": "Western Africa",
    "MLI": "Western Africa",
    "MRT": "Western Africa",
    "NER": "Western Africa",
    "NGA": "Western Africa",
    "SHN": "Western Africa",
    "SEN": "Western Africa",
    "SLE": "Western Africa",
    "TGO": "Western Africa",
}
SUBREGIONS = [
    "Northern Africa",
    "Eastern Africa",
    "Middle Africa",
    "Southern Africa",
    "Western Africa",
]
INDICATORS = [
    {
        "indicator_code": "EG.ELC.ACCS.ZS",
        "short_name": "Electricity access",
        "unit": "percent of population",
    },
    {
        "indicator_code": "SH.H2O.BASW.ZS",
        "short_name": "Basic drinking water",
        "unit": "percent of population",
    },
    {
        "indicator_code": "SH.STA.BASS.ZS",
        "short_name": "Basic sanitation",
        "unit": "percent of population",
    },
    {
        "indicator_code": "IT.NET.USER.ZS",
        "short_name": "Internet use",
        "unit": "percent of population",
    },
    {
        "indicator_code": "EG.CFT.ACCS.ZS",
        "short_name": "Clean cooking access",
        "unit": "percent of population",
    },
    {
        "indicator_code": "SP.POP.TOTL",
        "short_name": "Total population",
        "unit": "people",
    },
    {
        "indicator_code": "NY.GDP.PCAP.CD",
        "short_name": "GDP per capita",
        "unit": "current US$ per person",
    },
]


def fetch_world_bank_countries():
    response = requests.get(WORLD_BANK_COUNTRIES_URL, timeout=60)
    response.raise_for_status()
    payload = response.json()

    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError("The World Bank country list response has an unexpected format.")
    if not isinstance(payload[1], list):
        raise ValueError("The World Bank country list does not contain country records.")

    return payload[1]


def build_countries(world_bank_countries):
    countries = []

    for country in world_bank_countries:
        country_code = country.get("id", "")
        region = country.get("region", {})
        if region.get("id") == "NA" or country_code not in AFRICAN_SUBREGIONS:
            continue

        countries.append(
            {
                "country_code": country_code,
                "name": country["name"],
                "subregion": AFRICAN_SUBREGIONS[country_code],
                "income_group": country.get("incomeLevel", {}).get("value", ""),
            }
        )

    if not countries:
        raise ValueError("No African countries matched between the World Bank and M49.")
    return countries


def fetch_observations(countries):
    country_codes = []
    for country in countries:
        country_codes.append(country["country_code"])
    codes = ";".join(country_codes)
    country_code_set = set(country_codes)
    observations = []
    missing_value_count = 0
    observation_keys = set()

    for indicator in INDICATORS:
        indicator_code = indicator["indicator_code"]
        url = (
            WORLD_BANK_INDICATOR_URL.format(codes=codes, indicator=indicator_code)
            + "?format=json&date=2010:2024&per_page=20000"
        )
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        payload = response.json()

        if not isinstance(payload, list) or len(payload) < 2:
            raise ValueError(
                f"The World Bank response for {indicator_code} has an unexpected format."
            )
        records = payload[1]
        if records is None:
            continue
        if not isinstance(records, list):
            raise ValueError(
                f"The World Bank response for {indicator_code} has no observation list."
            )

        for record in records:
            value = record.get("value")
            country_code = record.get("countryiso3code")
            if value is None:
                missing_value_count += 1
                continue
            if country_code not in country_code_set:
                continue

            year = int(record["date"])
            if year not in YEARS:
                continue
            observation_key = (country_code, indicator_code, year)
            if observation_key in observation_keys:
                raise ValueError(f"Duplicate observation returned: {observation_key}")
            observation_keys.add(observation_key)

            observations.append(
                {
                    "country_code": country_code,
                    "indicator_code": indicator_code,
                    "year": year,
                    "value": value,
                }
            )

    if not observations:
        raise ValueError("The World Bank returned no non-missing observations.")
    return observations, missing_value_count


def build_indicators():
    indicators = []
    for indicator in INDICATORS:
        indicators.append(
            {
                "indicator_code": indicator["indicator_code"],
                "short_name": indicator["short_name"],
                "unit": indicator["unit"],
            }
        )
    return indicators


def save_parquet(rows, filename, schema):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data = pl.DataFrame(rows, schema=schema)
    path = DATA_DIR / filename
    data.write_parquet(path)
    return data


def report_counts(countries, observations, indicators, missing_value_count):
    print(f"countries.parquet: {countries.height} rows")
    print(f"observations.parquet: {observations.height} rows")
    print(f"indicators.parquet: {indicators.height} rows")
    print(f"Dropped {missing_value_count} observations with missing values.")
    print(
        "Stored year as Int64 and value as Float64 for "
        f"{observations.height} observation rows."
    )

    countries_per_subregion = {}
    for subregion in SUBREGIONS:
        countries_per_subregion[subregion] = 0
    for country in countries.iter_rows(named=True):
        countries_per_subregion[country["subregion"]] += 1

    print("Countries per subregion:")
    for subregion in countries_per_subregion:
        print(f"  {subregion}: {countries_per_subregion[subregion]}")


def main():
    world_bank_countries = fetch_world_bank_countries()
    country_rows = build_countries(world_bank_countries)
    observation_rows, missing_value_count = fetch_observations(country_rows)
    indicator_rows = build_indicators()

    countries = save_parquet(
        country_rows,
        "countries.parquet",
        {
            "country_code": pl.String,
            "name": pl.String,
            "subregion": pl.String,
            "income_group": pl.String,
        },
    )
    observations = save_parquet(
        observation_rows,
        "observations.parquet",
        {
            "country_code": pl.String,
            "indicator_code": pl.String,
            "year": pl.Int64,
            "value": pl.Float64,
        },
    )
    indicators = save_parquet(
        indicator_rows,
        "indicators.parquet",
        {
            "indicator_code": pl.String,
            "short_name": pl.String,
            "unit": pl.String,
        },
    )
    report_counts(countries, observations, indicators, missing_value_count)


if __name__ == "__main__":
    main()
