"""Recompute two numbers the app shows, without using the app's code.

Southern Africa, electricity, 2024:
1. Botswana, people without access (the app shows 499,186)
2. Overall access rate, weighted by population (the app shows 87.6%)

Method A: polars reads the Parquet files, and a loop does the arithmetic.
Method B: SQL in DuckDB, a separate route to the same answer.
"""

from pathlib import Path

import duckdb
import polars as pl

DATA_FOLDER = Path(__file__).parent / "db" / "data"
DATABASE_PATH = Path(__file__).parent / "db" / "database.duckdb"

SUBREGION = "Southern Africa"
INDICATOR = "EG.ELC.ACCS.ZS"
YEAR = 2024

# ---------- Method A: polars and a loop ----------
countries = pl.read_parquet(DATA_FOLDER / "countries.parquet")
observations = pl.read_parquet(DATA_FOLDER / "observations.parquet")

subregion_codes = countries.filter(pl.col("subregion") == SUBREGION)["country_code"].to_list()

rows = observations.filter(
    (pl.col("year") == YEAR) & pl.col("country_code").is_in(subregion_codes)
)

access = {}
population = {}
for row in rows.iter_rows(named=True):
    if row["indicator_code"] == INDICATOR:
        access[row["country_code"]] = row["value"]
    if row["indicator_code"] == "SP.POP.TOTL":
        population[row["country_code"]] = row["value"]

total_population = 0
total_with_access = 0
for code in access:
    total_population = total_population + population[code]
    total_with_access = total_with_access + access[code] / 100 * population[code]

python_rate = total_with_access / total_population * 100
python_botswana = (100 - access["BWA"]) / 100 * population["BWA"]

# ---------- Method B: SQL ----------
connection = duckdb.connect(str(DATABASE_PATH), read_only=True)

sql_botswana = connection.execute(
    """
    SELECT (100 - a.value) / 100.0 * p.value
    FROM observations AS a
    JOIN observations AS p
      ON a.country_code = p.country_code AND a.year = p.year
    WHERE a.country_code = 'BWA'
      AND a.indicator_code = ?
      AND p.indicator_code = 'SP.POP.TOTL'
      AND a.year = ?
    """,
    [INDICATOR, YEAR],
).fetchone()[0]

sql_rate = connection.execute(
    """
    SELECT SUM(a.value / 100.0 * p.value) / SUM(p.value) * 100
    FROM observations AS a
    JOIN countries AS c ON a.country_code = c.country_code
    JOIN observations AS p
      ON a.country_code = p.country_code AND a.year = p.year
    WHERE c.subregion = ?
      AND a.indicator_code = ?
      AND p.indicator_code = 'SP.POP.TOTL'
      AND a.year = ?
    """,
    [SUBREGION, INDICATOR, YEAR],
).fetchone()[0]

connection.close()

# ---------- Compare ----------
print("Countries used:", len(access))
print()
print("Botswana, people without access")
print("  Python (polars + loop):", round(python_botswana))
print("  SQL:                   ", round(sql_botswana))
print("  App shows:              499,186")
print()
print("Southern Africa, overall access rate")
print("  Python (polars + loop):", round(python_rate, 1), "%")
print("  SQL:                   ", round(sql_rate, 1), "%")
print("  App shows:              87.6%")
