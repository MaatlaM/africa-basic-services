from pathlib import Path

import duckdb


DATA_DIR = Path(__file__).parent / "data"
DATABASE_PATH = Path(__file__).parent / "database.duckdb"


def remove_old_database():
    if DATABASE_PATH.exists():
        DATABASE_PATH.unlink()


def create_tables(connection):
    connection.execute(
        """
        CREATE TABLE countries (
            country_code VARCHAR PRIMARY KEY,
            name VARCHAR,
            subregion VARCHAR,
            income_group VARCHAR
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE indicators (
            indicator_code VARCHAR PRIMARY KEY,
            short_name VARCHAR,
            unit VARCHAR
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE observations (
            country_code VARCHAR,
            indicator_code VARCHAR,
            year BIGINT,
            value DOUBLE,
            PRIMARY KEY (country_code, indicator_code, year),
            FOREIGN KEY (country_code) REFERENCES countries (country_code),
            FOREIGN KEY (indicator_code) REFERENCES indicators (indicator_code)
        )
        """
    )


def load_tables(connection):
    connection.execute(
        """
        INSERT INTO countries
        SELECT country_code, name, subregion, income_group
        FROM read_parquet(?)
        """,
        [str(DATA_DIR / "countries.parquet")],
    )
    connection.execute(
        """
        INSERT INTO indicators
        SELECT indicator_code, short_name, unit
        FROM read_parquet(?)
        """,
        [str(DATA_DIR / "indicators.parquet")],
    )
    connection.execute(
        """
        INSERT INTO observations
        SELECT country_code, indicator_code, year, value
        FROM read_parquet(?)
        """,
        [str(DATA_DIR / "observations.parquet")],
    )


def count_table_rows(connection, table_name):
    result = connection.execute(f"SELECT COUNT(*) FROM {table_name}")
    return result.fetchone()[0]


def check_join_row_count(connection, observation_count):
    before_count, country_join_count, joined_count = connection.execute(
        """
        WITH country_join AS (
            SELECT observations.country_code, observations.indicator_code, observations.year
            FROM observations
            INNER JOIN countries
                ON observations.country_code = countries.country_code
        ),
        indicator_join AS (
            SELECT country_join.country_code, country_join.indicator_code, country_join.year
            FROM country_join
            INNER JOIN indicators
                ON country_join.indicator_code = indicators.indicator_code
        )
        SELECT
            (SELECT COUNT(*) FROM observations),
            (SELECT COUNT(*) FROM country_join),
            (SELECT COUNT(*) FROM indicator_join)
        """
    ).fetchone()
    print(
        f"Check query: before joins: {before_count}; "
        f"after joining countries: {country_join_count}; "
        f"after joining indicators: {joined_count}"
    )

    if before_count != observation_count:
        raise ValueError(
            "The check query's initial count does not match the observations "
            f"table count: {before_count} != {observation_count}"
        )
    if country_join_count != observation_count or joined_count != observation_count:
        raise ValueError(
            "A join changed the observations row count: "
            f"{observation_count} -> {country_join_count} -> {joined_count}"
        )


def main():
    remove_old_database()
    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        create_tables(connection)
        load_tables(connection)

        countries_count = count_table_rows(connection, "countries")
        indicators_count = count_table_rows(connection, "indicators")
        observations_count = count_table_rows(connection, "observations")
        print(f"countries: {countries_count} rows")
        print(f"indicators: {indicators_count} rows")
        print(f"observations: {observations_count} rows")
        check_join_row_count(connection, observations_count)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
