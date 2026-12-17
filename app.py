import marimo


__generated_with = "0.25.1"
app = marimo.App(
    width="full",
    app_title="Basic Services in Africa",
    css_file="custom.css",
)


@app.cell
def _():
    from pathlib import Path
    import runpy

    import altair as alt
    import duckdb
    import marimo as mo
    from ai_step import ask_for_values, check_values, make_instructions

    root = Path(__file__).resolve().parent
    database_path = root / "db" / "database.duckdb"

    if not database_path.exists():
        runpy.run_path(str(root / "db" / "build.py"), run_name="__main__")

    connection = duckdb.connect(str(database_path), read_only=True)

    subregion_rows = connection.execute(
        "SELECT DISTINCT subregion FROM countries ORDER BY subregion"
    ).fetchall()
    subregions = []
    for row in subregion_rows:
        subregions.append(row[0])

    access_indicator_codes = [
        "EG.ELC.ACCS.ZS",
        "SH.H2O.BASW.ZS",
        "SH.STA.BASS.ZS",
        "IT.NET.USER.ZS",
        "EG.CFT.ACCS.ZS",
    ]
    indicator_rows = connection.execute(
        """
        SELECT short_name, indicator_code
        FROM indicators
        WHERE indicator_code IN (?, ?, ?, ?, ?)
        ORDER BY CASE indicator_code
            WHEN 'EG.ELC.ACCS.ZS' THEN 1
            WHEN 'SH.H2O.BASW.ZS' THEN 2
            WHEN 'SH.STA.BASS.ZS' THEN 3
            WHEN 'IT.NET.USER.ZS' THEN 4
            WHEN 'EG.CFT.ACCS.ZS' THEN 5
        END
        """,
        access_indicator_codes,
    ).fetchall()

    label_by_short_name = {
        "Electricity access": "Electricity",
        "Basic drinking water": "Basic drinking water",
        "Basic sanitation": "Basic sanitation",
        "Internet use": "Internet use",
        "Clean cooking access": "Clean cooking fuels",
    }
    indicators = []
    indicator_labels = []
    for row in indicator_rows:
        _label = label_by_short_name[row[0]]
        indicators.append((_label, row[1]))
        indicator_labels.append(_label)

    country_rows = connection.execute(
        "SELECT name FROM countries ORDER BY name"
    ).fetchall()
    country_names = []
    for row in country_rows:
        country_names.append(row[0])

    instructions = make_instructions(subregions, indicator_labels, country_names)

    return (
        mo,
        alt,
        connection,
        subregions,
        indicators,
        indicator_labels,
        country_names,
        ask_for_values,
        check_values,
        instructions,
    )


@app.cell
def _(mo):
    get_selection, set_selection = mo.state(
        {
            "subregion": "Southern Africa",
            "indicator": "Electricity",
            "start_year": 2015,
            "focus_country": None,
        }
    )

    return get_selection, set_selection


@app.cell
def _(mo):
    # kind="warn" is the closest built-in amber-style button; mo.ui.run_button has
    # no custom-color option, and .style() only wraps it in a div, not its own fill
    question = mo.ui.text(
        placeholder="How does Kenya compare on water?",
        full_width=True,
    )
    ask_button = mo.ui.run_button(label="Ask", kind="warn")

    return ask_button, question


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
def _(alt, latest_by_country, mo):
    def render_access_results(
        rows,
        indicator_short_name,
        controls=None,
        country_name=None,
        country_subregion=None,
    ):
        latest_rows = latest_by_country(rows)

        table_rows = []
        for row in latest_rows:
            table_rows.append(
                {
                    "Country": row["country_name"],
                    "Year": str(int(row["year"])),
                    "Access rate (%)": round(row["access_rate"], 1),
                    "Population": f'{round(row["population"]):,}',
                    "People without access (estimate)": (
                        f'{round(row["people_without_access"]):,}'
                    ),
                }
            )

        country_summary = None
        if country_name is not None:
            country_result = None
            for row in latest_rows:
                if row["country_name"] == country_name:
                    country_result = row
                    break

            if country_result is not None:
                country_rank = 1
                for row in latest_rows:
                    if row["access_rate"] > country_result["access_rate"]:
                        country_rank += 1

                country_summary = (
                    f"{country_name}, {int(country_result['year'])}: "
                    f"{round(country_result['access_rate'], 1)}% have "
                    f"{indicator_short_name.lower()}; about "
                    f"{round(country_result['people_without_access']):,} "
                    f"people without it. Rank {country_rank} of "
                    f"{len(latest_rows)} in {country_subregion} "
                    "(1 = highest access)."
                )

        chart_indicator_names = {
            "Electricity": "Electricity",
            "Basic drinking water": "Basic Drinking Water",
            "Basic sanitation": "Basic Sanitation",
            "Internet use": "Internet",
            "Clean cooking fuels": "Clean Cooking Fuels",
        }
        line1 = (
            "Access to "
            + chart_indicator_names[indicator_short_name]
            + " Over Time"
        )
        chart_title = alt.TitleParams(
            text=[line1, "(% of population)"],
            anchor="middle",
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
                    alt.Tooltip(
                        "access_rate:Q",
                        title="Access rate (%)",
                        format=".1f",
                    ),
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

        contents = []
        if controls is not None:
            contents.append(controls)
        contents.extend(
            [
                mo.md("## Latest Year").style(
                    {"margin-top": "36px", "margin-bottom": "12px"}
                ),
            ]
        )
        if country_summary is not None:
            contents.append(mo.md(country_summary))
        contents.extend(
            [
                mo.ui.table(table_rows, selection=None),
                mo.md("## Access Over Time").style(
                    {"margin-top": "36px", "margin-bottom": "12px"}
                ),
                chart,
                source_line,
            ]
        )
        return mo.vstack(contents)

    return (render_access_results,)


@app.cell
def _(ask_button, mo, question):
    banner_title = mo.Html(
        '<h1 style="color:white; font-size:2.2rem; font-weight:700; margin:0">'
        "Basic Services in Africa</h1>"
    )
    banner_links = mo.vstack(
        [
            mo.md("World Bank Data \u00b7 2010\u20132024").style(
                {"color": "#D6D2DE", "font-size": "0.85rem"}
            ),
            mo.Html(
                '<a href="https://github.com/MaatlaM/africa-basic-services" '
                'style="color:white;">GitHub Repository</a>'
            ),
        ],
        align="end",
        gap=0.25,
    )

    header_band = mo.hstack(
        [banner_title, banner_links],
        justify="space-between",
        align="center",
        wrap=True,
    ).style(
        {
            "background": "#231F2E",
            "color": "white",
            "border-radius": "12px",
            "padding": "24px 28px",
        }
    )

    intro = mo.md(
        "Millions of people in Africa still live without electricity, safe drinking water or basic sanitation. "
        "This tool helps development and infrastructure analysts see where those gaps are largest, how many people "
        "they affect, and whether they are closing, using World Bank data for 54 African countries from 2010 to 2024."
    ).style({"margin-left": "28px", "margin-right": "28px", "margin-top": "24px"})

    how_to_use = mo.md(
        "### How to Use\n\n"
        "Type a question and click **Ask**, or choose a subregion, a service and a start year "
        "from the lists below. Each answer shows the latest year in a table and the trend in a chart."
    ).style(
        {
            "margin-left": "28px",
            "margin-right": "28px",
            "margin-top": "16px",
            "margin-bottom": "16px",
        }
    )

    ask_panel_contents = [
        mo.md("### Ask in Your Own Words"),
        mo.hstack(
            [question, ask_button],
            widths=[8, 1],
            align="end",
            wrap=True,
        ),
    ]

    ask_panel = mo.vstack(ask_panel_contents).style(
        {
            "background": "#F5F3F8",
            "border": "1px solid #E2DEEA",
            "border-radius": "12px",
            "padding": "20px",
        }
    )

    mo.vstack([header_band, intro, how_to_use, ask_panel])
    return


@app.cell
def _(
    ask_button,
    connection,
    country_names,
    indicator_labels,
    question,
    set_selection,
    subregions,
    ask_for_values,
    check_values,
    instructions,
    mo,
):
    import anthropic

    ai_view = None
    if ask_button.value:
        # anthropic.APIError covers both network failures and API error responses
        ai_unavailable = False
        try:
            with mo.status.spinner(title="Reading your question…"):
                values, model_reply = ask_for_values(question.value, instructions)
        except anthropic.APIError:
            ai_unavailable = True

        if ai_unavailable:
            ai_view = mo.callout(
                "The AI step is unavailable right now. Use the lists below instead.",
                kind="warn",
            )
        else:
            problems = check_values(values, subregions, indicator_labels, country_names)

            if problems:
                ai_view = mo.md(
                    "I could not match that to an African country or subregion and one "
                    "of these services: electricity, basic drinking water, basic "
                    "sanitation, internet, clean cooking fuels. Try, for example: "
                    "'How is Kenya doing on electricity since 2015?'"
                )
            else:
                country = values["country"]
                selected_subregion = values["subregion"]
                if country is not None:
                    country_row = connection.execute(
                        "SELECT subregion FROM countries WHERE name = ?",
                        [country],
                    ).fetchone()
                    if country_row is None or country_row[0] is None:
                        raise ValueError(
                            f"No subregion found for country {country!r}."
                        )
                    selected_subregion = country_row[0]

                set_selection(
                    {
                        "subregion": selected_subregion,
                        "indicator": values["indicator"],
                        "start_year": values["start_year"],
                        "focus_country": country,
                    }
                )

                read_as = (
                    f"Read as: {selected_subregion}; {values['indicator']}; "
                    f"from {values['start_year']}"
                )
                if country is not None:
                    read_as += f"; country {country}"

                ai_contents = [mo.md(read_as)]
                question_lower = question.value.lower()
                if "neighbour" in question_lower or "neighbor" in question_lower:
                    ai_contents.append(
                        mo.md(
                            "Neighbours are shown by UN M49 subregion, so bordering "
                            "countries in other subregions are not included."
                        )
                    )
                ai_view = mo.vstack(ai_contents)

    ai_view
    return (ai_view,)


@app.cell
def _(get_selection, indicator_labels, mo, set_selection, subregions):
    def update_subregion(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": value,
                "indicator": _selection["indicator"],
                "start_year": _selection["start_year"],
                "focus_country": None,
            }
        )

    def update_indicator(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": value,
                "start_year": _selection["start_year"],
                "focus_country": None,
            }
        )

    def update_start_year(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": _selection["indicator"],
                "start_year": value,
                "focus_country": None,
            }
        )

    _selection = get_selection()
    subregion_dropdown = mo.ui.dropdown(
        options=subregions,
        value=_selection["subregion"],
        label="Subregion",
        on_change=update_subregion,
    )

    indicator_dropdown = mo.ui.dropdown(
        options=indicator_labels,
        value=_selection["indicator"],
        label="Indicator",
        on_change=update_indicator,
    )

    start_year_dropdown = mo.ui.dropdown(
        options=list(range(2010, 2025)),
        value=_selection["start_year"],
        label="Start year",
        on_change=update_start_year,
    )

    controls = mo.hstack(
        [subregion_dropdown, indicator_dropdown, start_year_dropdown],
        justify="start",
        gap=1,
        wrap=True,
    )
    controls = mo.vstack(
        [
            mo.md("### Or Choose from the Lists"),
            controls,
        ]
    ).style(
        {
            "background": "#F5F3F8",
            "border": "1px solid #E2DEEA",
            "border-radius": "12px",
            "padding": "20px",
        }
    )

    return (controls,)


@app.cell
def _(
    controls,
    get_selection,
    indicators,
    access_by_country,
    render_access_results,
):
    _selection = get_selection()
    indicator_code = None
    for _indicator_label, _indicator_code in indicators:
        if _indicator_label == _selection["indicator"]:
            indicator_code = _indicator_code

    if indicator_code is None:
        raise ValueError(
            f"No database code found for indicator {_selection['indicator']!r}."
        )

    rows = access_by_country(
        _selection["subregion"],
        indicator_code,
        _selection["start_year"],
    )

    view = render_access_results(
        rows,
        _selection["indicator"],
        controls,
        country_name=_selection["focus_country"],
        country_subregion=_selection["subregion"],
    )

    view
    return (view,)


if __name__ == "__main__":
    app.run()
