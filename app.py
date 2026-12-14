import marimo


__generated_with = "0.25.1"
app = marimo.App()


@app.cell
def _():
    from pathlib import Path
    import runpy

    import altair as alt
    import duckdb
    import marimo as mo

    root = Path(__file__).resolve().parent
    database_path = root / "db" / "database.duckdb"

    if not database_path.exists():
        runpy.run_path(str(root / "db" / "build.py"), run_name="__main__")

    connection = duckdb.connect(str(database_path), read_only=True)

    subregions = [
        "Eastern Africa",
        "Middle Africa",
        "Northern Africa",
        "Southern Africa",
        "Western Africa",
    ]
    indicators = [
        ("Electricity", "EG.ELC.ACCS.ZS"),
        ("Basic drinking water", "SH.H2O.BASW.ZS"),
        ("Basic sanitation", "SH.STA.BASS.ZS"),
        ("Internet use", "IT.NET.USER.ZS"),
        ("Clean cooking fuels", "EG.CFT.ACCS.ZS"),
    ]

    return mo, alt, connection, subregions, indicators


@app.cell
def _(connection):
    def access_by_country(subregion, indicator_code, start_year):
        before_row = connection.execute(
            """
            SELECT COUNT(*)
            FROM observations AS a
            JOIN countries AS c ON a.country_code = c.country_code
            JOIN indicators AS i ON a.indicator_code = i.indicator_code
            WHERE c.subregion = ?
              AND a.indicator_code = ?
              AND i.indicator_code = ?
              AND a.year >= ?
            """,
            [subregion, indicator_code, indicator_code, start_year],
        ).fetchone()
        before_count = before_row[0]

        result = connection.execute(
            """
            SELECT
                c.name AS country_name,
                a.year AS year,
                a.value AS access_rate,
                p.value AS population,
                (100 - a.value) / 100.0 * p.value AS people_without_access
            FROM observations AS a
            JOIN countries AS c ON a.country_code = c.country_code
            JOIN indicators AS i ON a.indicator_code = i.indicator_code
            JOIN observations AS p
              ON a.country_code = p.country_code
             AND a.year = p.year
            WHERE c.subregion = ?
              AND a.indicator_code = ?
              AND i.indicator_code = ?
              AND p.indicator_code = 'SP.POP.TOTL'
              AND a.year >= ?
            ORDER BY c.name, a.year
            """,
            [subregion, indicator_code, indicator_code, start_year],
        ).fetchall()

        rows = []
        for row in result:
            rows.append(
                {
                    "country_name": row[0],
                    "year": row[1],
                    "access_rate": row[2],
                    "population": row[3],
                    "people_without_access": row[4],
                }
            )

        after_count = len(rows)
        print("Before population join:", before_count)
        print("After population join:", after_count)
        return rows

    return (access_by_country,)


@app.cell
def _():
    def latest_by_country(rows):
        latest = {}
        for row in rows:
            country = row["country_name"]
            if country not in latest:
                latest[country] = row
            elif row["year"] > latest[country]["year"]:
                latest[country] = row

        result = []
        for country in latest:
            result.append(latest[country])

        for i in range(len(result)):
            for j in range(i + 1, len(result)):
                if result[j]["access_rate"] < result[i]["access_rate"]:
                    temp = result[i]
                    result[i] = result[j]
                    result[j] = temp

        return result

    return (latest_by_country,)


@app.cell
def _(mo, subregions, indicators):
    subregion_dropdown = mo.ui.dropdown(
        options=subregions,
        value="Southern Africa",
        label="Subregion",
    )

    indicator_options = {}
    for short_name, _indicator_code in indicators:
        indicator_options[short_name] = _indicator_code

    indicator_dropdown = mo.ui.dropdown(
        options=indicator_options,
        value="Electricity",
        label="Indicator",
    )

    start_year_dropdown = mo.ui.dropdown(
        options=list(range(2010, 2025)),
        value=2015,
        label="Start year",
    )

    controls = mo.hstack(
        [subregion_dropdown, indicator_dropdown, start_year_dropdown],
        justify="start",
        gap=1,
    )

    return (
        subregion_dropdown,
        indicator_dropdown,
        start_year_dropdown,
        controls,
    )


@app.cell
def _(
    mo,
    alt,
    controls,
    subregion_dropdown,
    indicator_dropdown,
    start_year_dropdown,
    indicators,
    access_by_country,
    latest_by_country,
):
    indicator_code = indicator_dropdown.value
    rows = access_by_country(
        subregion_dropdown.value,
        indicator_code,
        start_year_dropdown.value,
    )
    latest_rows = latest_by_country(rows)

    table_rows = []
    for row in latest_rows:
        table_rows.append(
            {
                "Country": row["country_name"],
                "Year": str(int(row["year"])),
                "Access rate (%)": round(row["access_rate"], 1),
                "Population": f'{round(row["population"]):,}',
                "People without access (estimate)": f'{round(row["people_without_access"]):,}',
            }
        )

    selected_short_name = ""
    for _short_name, code in indicators:
        if code == indicator_code:
            selected_short_name = _short_name

    chart_titles = {
        "Electricity": "Access to electricity",
        "Basic drinking water": "Access to basic drinking water",
        "Basic sanitation": "Access to basic sanitation",
        "Internet use": "Internet use",
        "Clean cooking fuels": "Access to clean cooking fuels",
    }
    chart_title = (
        chart_titles[selected_short_name]
        + " over time (% of population)"
    )

    chart = (
        alt.Chart(alt.Data(values=rows))
        .mark_line(point=True)
        .encode(
            x=alt.X(
                "year:Q",
                title="Year",
                axis=alt.Axis(format="d", tickMinStep=1),
            ),
            y=alt.Y("access_rate:Q", title="Access rate (%)"),
            color=alt.Color("country_name:N", title="Country"),
            tooltip=[
                alt.Tooltip("country_name:N", title="Country"),
                alt.Tooltip("year:Q", title="Year", format="d"),
                alt.Tooltip("access_rate:Q", title="Access rate (%)", format=".1f"),
            ],
        )
        .properties(
            title=chart_title,
            width="container",
            height=400,
        )
    )

    source_line = mo.md(
        "Source: World Bank World Development Indicators; subregions follow the "
        "UN M49 standard. Countries with no value for a year are left out of "
        "that year."
    )

    view = mo.vstack(
        [
            controls,
            mo.md("### Latest year"),
            mo.ui.table(table_rows, selection=None),
            mo.md("### Access over time"),
            chart,
            source_line,
        ]
    )

    view
    return (view,)


if __name__ == "__main__":
    app.run()
