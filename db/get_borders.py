# Source: GeoNames (https://www.geonames.org/) - CC BY 4.0
from pathlib import Path

import polars as pl
import requests


COUNTRY_INFO_URL = "https://download.geonames.org/export/dump/countryInfo.txt"
DATA_DIR = Path(__file__).parent / "data"


def download_country_info():
    response = requests.get(COUNTRY_INFO_URL, timeout=60)
    response.raise_for_status()
    return response.text


def build_iso_maps(country_info_text):
    iso2_to_iso3 = {}
    iso2_to_neighbours = {}

    for line in country_info_text.splitlines():
        if line.startswith("#") or not line.strip():
            continue

        columns = line.split("\t")
        if len(columns) <= 17:
            continue

        iso2 = columns[0].strip()
        iso3 = columns[1].strip()
        neighbours_text = columns[17].strip()

        if iso2 and iso3:
            iso2_to_iso3[iso2] = iso3

        neighbours = []
        if neighbours_text:
            for neighbour in neighbours_text.split(","):
                neighbour = neighbour.strip()
                if neighbour:
                    neighbours.append(neighbour)
        iso2_to_neighbours[iso2] = neighbours

    return iso2_to_iso3, iso2_to_neighbours


def read_african_countries():
    countries = pl.read_parquet(DATA_DIR / "countries.parquet")
    country_by_code = {}
    country_codes = []

    for row in countries.iter_rows(named=True):
        country_code = row["country_code"]
        country_codes.append(country_code)
        country_by_code[country_code] = row["name"]

    return country_codes, country_by_code


def build_borders(country_codes, country_by_code, iso2_to_iso3, iso2_to_neighbours):
    country_code_set = {}
    for country_code in country_codes:
        country_code_set[country_code] = True

    iso3_to_iso2 = {}
    for iso2 in iso2_to_iso3:
        iso3 = iso2_to_iso3[iso2]
        iso3_to_iso2[iso3] = iso2

    border_rows = []
    border_pairs = {}

    for country_code in country_codes:
        pair = (country_code, country_code)
        border_pairs[pair] = True
        border_rows.append({
            "country_code": country_code,
            "neighbour_code": country_code,
        })

        iso2 = iso3_to_iso2.get(country_code)
        if iso2 is None:
            continue

        neighbours = iso2_to_neighbours.get(iso2, [])
        for neighbour_iso2 in neighbours:
            neighbour_code = iso2_to_iso3.get(neighbour_iso2)
            if neighbour_code is None:
                continue
            if neighbour_code not in country_code_set:
                continue
            if neighbour_code == country_code:
                continue

            pair = (country_code, neighbour_code)
            if pair not in border_pairs:
                border_pairs[pair] = True
                border_rows.append({
                    "country_code": country_code,
                    "neighbour_code": neighbour_code,
                })

    return border_rows


def apply_manual_correction(border_rows, iso2_to_iso3, iso2_to_neighbours):
    border_pairs = {}
    for row in border_rows:
        pair = (row["country_code"], row["neighbour_code"])
        border_pairs[pair] = True

    country_pairs = [
        ("BW", "ZM"),
        ("ZM", "BW"),
    ]
    added_any_pair = False

    for country_iso2, neighbour_iso2 in country_pairs:
        country_code = iso2_to_iso3.get(country_iso2)
        neighbour_code = iso2_to_iso3.get(neighbour_iso2)
        if country_code is None or neighbour_code is None:
            continue

        pair = (country_code, neighbour_code)
        if pair not in border_pairs:
            # GeoNames omits the Botswana-Zambia border at Kazungula.
            border_pairs[pair] = True
            border_rows.append({
                "country_code": country_code,
                "neighbour_code": neighbour_code,
            })
            added_any_pair = True

        if neighbour_iso2 not in iso2_to_neighbours[country_iso2]:
            iso2_to_neighbours[country_iso2].append(neighbour_iso2)

    if added_any_pair:
        print("Manual correction: added Botswana-Zambia (Kazungula)")


def report(country_codes, country_by_code, border_rows, iso2_to_iso3, iso2_to_neighbours):
    iso3_to_iso2 = {}
    for iso2 in iso2_to_iso3:
        iso3_to_iso2[iso2_to_iso3[iso2]] = iso2

    country_code_set = {}
    for country_code in country_codes:
        country_code_set[country_code] = True
    countries_with_no_african_neighbours = []

    for country_code in country_codes:
        has_african_neighbour = False
        iso2 = iso3_to_iso2.get(country_code)
        if iso2 is not None:
            neighbours = iso2_to_neighbours.get(iso2, [])
            for neighbour_iso2 in neighbours:
                neighbour_code = iso2_to_iso3.get(neighbour_iso2)
                if neighbour_code in country_code_set:
                    has_african_neighbour = True
                    break
        if not has_african_neighbour:
            countries_with_no_african_neighbours.append(
                country_by_code[country_code]
            )

    print(f"Total rows: {len(border_rows)}")
    print(
        "Countries with no African neighbours "
        f"({len(countries_with_no_african_neighbours)}): "
        + ", ".join(countries_with_no_african_neighbours)
    )

    requested_codes = ["BWA", "EGY", "RWA", "ZMB"]
    for country_code in requested_codes:
        neighbour_names = []
        for border_row in border_rows:
            if border_row["country_code"] != country_code:
                continue
            neighbour_code = border_row["neighbour_code"]
            if neighbour_code == country_code:
                continue
            neighbour_names.append(country_by_code[neighbour_code])

        print(
            f"{country_code} neighbours: "
            + (", ".join(neighbour_names) if neighbour_names else "none")
        )


def main():
    country_info_text = download_country_info()
    iso2_to_iso3, iso2_to_neighbours = build_iso_maps(country_info_text)
    country_codes, country_by_code = read_african_countries()
    border_rows = build_borders(
        country_codes,
        country_by_code,
        iso2_to_iso3,
        iso2_to_neighbours,
    )
    apply_manual_correction(border_rows, iso2_to_iso3, iso2_to_neighbours)

    borders = pl.DataFrame(
        border_rows,
        schema={
            "country_code": pl.String,
            "neighbour_code": pl.String,
        },
    )
    borders.write_parquet(DATA_DIR / "borders.parquet")

    report(
        country_codes,
        country_by_code,
        border_rows,
        iso2_to_iso3,
        iso2_to_neighbours,
    )


if __name__ == "__main__":
    main()
