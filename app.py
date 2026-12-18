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

    latest_year_row = connection.execute(
        "SELECT MAX(year) FROM observations"
    ).fetchone()
    if latest_year_row is None or latest_year_row[0] is None:
        raise ValueError("No observation years found in the database.")
    start_years = list(range(2010, int(latest_year_row[0])))

    def nearest_start_year(year):
        nearest_year = start_years[0]
        nearest_distance = abs(year - nearest_year)
        for allowed_year in start_years:
            distance = abs(year - allowed_year)
            if distance < nearest_distance:
                nearest_year = allowed_year
                nearest_distance = distance
        return nearest_year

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
        start_years,
        nearest_start_year,
    )


@app.cell
def _(mo):
    get_selection, set_selection = mo.state(
        {
            "subregion": "Southern Africa",
            "indicator": "Electricity",
            "start_year": 2015,
            "country": "(none)",
            "compare_with": "Subregion",
            "second_subregion": None,
            "comparison_note": None,
            "read_as": None,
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
    def summarize_rows(rows):
        summary = None
        if rows:
            latest = {}
            earliest = {}
            for row in rows:
                country = row["country_name"]
                if country not in latest:
                    latest[country] = row
                    earliest[country] = row
                else:
                    if row["year"] > latest[country]["year"]:
                        latest[country] = row
                    if row["year"] < earliest[country]["year"]:
                        earliest[country] = row

            total_population = 0
            total_people_with_access = 0
            total_people_without_access = 0
            biggest_gap = None
            highest_access = None
            most_people_without_access = None
            fastest_improver = None
            latest_year = None

            for country in latest:
                latest_row = latest[country]
                earliest_row = earliest[country]
                population = latest_row["population"]
                people_with_access = population * latest_row["access_rate"] / 100.0
                people_without_access = latest_row["people_without_access"]
                change_pp = (
                    latest_row["access_rate"] - earliest_row["access_rate"]
                )

                total_population += population
                total_people_with_access += people_with_access
                total_people_without_access += people_without_access
                if latest_year is None or latest_row["year"] > latest_year:
                    latest_year = latest_row["year"]

                if (
                    biggest_gap is None
                    or latest_row["access_rate"] < biggest_gap["access_rate"]
                ):
                    biggest_gap = latest_row
                if (
                    highest_access is None
                    or latest_row["access_rate"] > highest_access["access_rate"]
                ):
                    highest_access = latest_row
                if (
                    most_people_without_access is None
                    or people_without_access
                    > most_people_without_access["people_without_access"]
                ):
                    most_people_without_access = latest_row
                if (
                    fastest_improver is None
                    or change_pp > fastest_improver["change_pp"]
                ):
                    fastest_improver = {
                        "country_name": country,
                        "change_pp": change_pp,
                    }

            summary = {
                "overall_access_rate": (
                    total_people_with_access / total_population * 100.0
                ),
                "total_people_without_access": total_people_without_access,
                "biggest_gap_country": biggest_gap["country_name"],
                "biggest_gap_rate": biggest_gap["access_rate"],
                "highest_access_country": highest_access["country_name"],
                "highest_access_rate": highest_access["access_rate"],
                "spread_between_countries": (
                    highest_access["access_rate"] - biggest_gap["access_rate"]
                ),
                "most_people_country": most_people_without_access["country_name"],
                "most_people_without_access": (
                    most_people_without_access["people_without_access"]
                ),
                "fastest_improver_country": fastest_improver["country_name"],
                "fastest_improver_change": fastest_improver["change_pp"],
                "latest_year": latest_year,
            }

        return summary

    def access_by_country(subregion, indicator_code, start_year):
        before_row = connection.execute(
            """
            SELECT COUNT(*)
            FROM observations AS a
            JOIN countries AS c ON a.country_code = c.country_code
            WHERE c.subregion = ?
              AND a.indicator_code = ?
              AND a.year >= ?
            """,
            [subregion, indicator_code, start_year],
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
            JOIN observations AS p
              ON a.country_code = p.country_code
             AND a.year = p.year
            WHERE c.subregion = ?
              AND a.indicator_code = ?
              AND p.indicator_code = 'SP.POP.TOTL'
              AND a.year >= ?
            ORDER BY c.name, a.year
            """,
            [subregion, indicator_code, start_year],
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
        print(f"{subregion} before population join:", before_count)
        print(f"{subregion} after population join:", after_count)

        return {"rows": rows, "summary": summarize_rows(rows)}

    def access_by_neighbours(country_code, indicator_code, start_year):
        before_row = connection.execute(
            """
            SELECT COUNT(*)
            FROM borders AS b
            JOIN observations AS a ON b.neighbour_code = a.country_code
            JOIN countries AS c ON a.country_code = c.country_code
            WHERE b.country_code = ?
              AND a.indicator_code = ?
              AND a.year >= ?
            """,
            [country_code, indicator_code, start_year],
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
            FROM borders AS b
            JOIN observations AS a ON b.neighbour_code = a.country_code
            JOIN countries AS c ON a.country_code = c.country_code
            JOIN observations AS p
              ON a.country_code = p.country_code
             AND a.year = p.year
            WHERE b.country_code = ?
              AND a.indicator_code = ?
              AND p.indicator_code = 'SP.POP.TOTL'
              AND a.year >= ?
            ORDER BY c.name, a.year
            """,
            [country_code, indicator_code, start_year],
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

        return {"rows": rows, "summary": summarize_rows(rows)}

    return access_by_country, access_by_neighbours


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
        start_year,
        controls=None,
        country_name=None,
        group_label=None,
        group_summary=None,
        second_subregion=None,
        second_subregion_rows=None,
    ):
        from html import escape

        comparison_mode = second_subregion is not None
        if comparison_mode:
            if second_subregion_rows is None:
                raise ValueError(
                    "Rows for the second subregion are required for comparison."
                )

            def aggregate_subregion_rows(subregion_name, source_rows):
                totals_by_year = {}
                latest_year_by_country = {}
                for source_row in source_rows:
                    year = source_row["year"]
                    country = source_row["country_name"]
                    if (
                        country not in latest_year_by_country
                        or year > latest_year_by_country[country]
                    ):
                        latest_year_by_country[country] = year
                    if year not in totals_by_year:
                        totals_by_year[year] = {
                            "population": 0,
                            "people_with_access": 0,
                            "people_without_access": 0,
                            "countries": [],
                        }
                    year_totals = totals_by_year[year]
                    year_totals["population"] += source_row["population"]
                    year_totals["people_with_access"] += (
                        source_row["population"]
                        * source_row["access_rate"]
                        / 100.0
                    )
                    year_totals["people_without_access"] += (
                        source_row["people_without_access"]
                    )
                    if country not in year_totals["countries"]:
                        year_totals["countries"].append(country)

                aggregates = {}
                for year in totals_by_year:
                    year_totals = totals_by_year[year]
                    if year_totals["population"] == 0:
                        raise ValueError(
                            f"Population total is zero for {subregion_name} "
                            f"in {year}."
                        )
                    aggregates[year] = {
                        "country_name": subregion_name,
                        "year": year,
                        "access_rate": (
                            year_totals["people_with_access"]
                            / year_totals["population"]
                            * 100.0
                        ),
                        "population": year_totals["population"],
                        "people_without_access": (
                            year_totals["people_without_access"]
                        ),
                        "countries": len(year_totals["countries"]),
                    }
                return aggregates, latest_year_by_country

            first_subregion = group_label
            first_aggregates, first_latest_year_by_country = (
                aggregate_subregion_rows(first_subregion, rows)
            )
            second_aggregates, second_latest_year_by_country = (
                aggregate_subregion_rows(
                    second_subregion,
                    second_subregion_rows,
                )
            )
            latest_year = None
            for year in first_aggregates:
                if year in second_aggregates and (
                    latest_year is None or year > latest_year
                ):
                    latest_year = year
            if latest_year is None:
                raise ValueError(
                    "The two subregions have no years with data in common."
                )

            left_out_countries = []
            total_countries_by_subregion = {
                first_subregion: len(first_latest_year_by_country),
                second_subregion: len(second_latest_year_by_country),
            }
            for country in first_latest_year_by_country:
                country_latest_year = first_latest_year_by_country[country]
                if country_latest_year < latest_year:
                    left_out_countries.append(
                        (country, country_latest_year)
                    )
            for country in second_latest_year_by_country:
                country_latest_year = second_latest_year_by_country[country]
                if country_latest_year < latest_year:
                    left_out_countries.append(
                        (country, country_latest_year)
                    )
            availability_note = None
            if left_out_countries:
                left_out_details = ""
                for country, country_latest_year in left_out_countries:
                    if left_out_details:
                        left_out_details += ", "
                    left_out_details += (
                        f"{country} (latest figure {int(country_latest_year)})"
                    )
                availability_note = (
                    f"Only countries with a {int(latest_year)} figure are "
                    f"counted. Left out: {left_out_details}."
                )

            latest_rows = [
                first_aggregates[latest_year],
                second_aggregates[latest_year],
            ]
            rows = []
            for year in first_aggregates:
                rows.append(first_aggregates[year])
            for year in second_aggregates:
                rows.append(second_aggregates[year])
        else:
            latest_rows = latest_by_country(rows)
            availability_note = None

        table_rows = []
        if comparison_mode:
            for row in latest_rows:
                table_rows.append(
                    {
                        "Subregion": row["country_name"],
                        "Year": str(int(row["year"])),
                        "Countries": (
                            f'{row["countries"]} of '
                            f'{total_countries_by_subregion[row["country_name"]]}'
                        ),
                        "Overall access rate (%)": round(
                            row["access_rate"], 1
                        ),
                        "Population": f'{round(row["population"]):,}',
                        "People without access (estimate)": (
                            f'{round(row["people_without_access"]):,}'
                        ),
                    }
                )
        else:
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

        def make_card(label, value, note, card_class, number_class=""):
            return (
                '<div class="glance-card '
                + card_class
                + '"><div class="glance-card-title">'
                + escape(label)
                + '</div><div class="glance-card-number '
                + number_class
                + '">'
                + escape(value)
                + '</div><div class="glance-card-note">'
                + escape(note)
                + "</div></div>"
            )

        def card_grid(cards, card_count, title_labels, extra_class=None):
            card_markup = ""
            for card_markup_item in cards:
                card_markup += card_markup_item
            titles_need_two_lines = False
            for title in title_labels:
                if len(title) > 28:
                    titles_need_two_lines = True
                    break
            grid_class = "glance-grid"
            if extra_class is not None:
                grid_class += " " + extra_class
            if titles_need_two_lines:
                grid_class += " has-two-line-titles"
            return mo.Html(
                '<div class="'
                + grid_class
                + '" style="--card-count: '
                + str(card_count)
                + ';">'
                + card_markup
                + "</div>"
            )

        glance_styles = mo.Html(
            """
            <style>
            .glance-grid {
              display: grid;
              grid-template-columns: repeat(var(--card-count), minmax(0, 1fr));
              gap: 12px;
            }
            .glance-card {
              min-width: 0;
              padding: 14px;
              background: white;
              border: 1.5px solid #E2DEEA;
              border-radius: 12px;
              overflow-wrap: anywhere;
            }
            .glance-card-title, .glance-card-note {
              color: #6B6878;
              font-size: 0.78rem;
            }
            .glance-card-title {
              font-size: 0.78rem;
              font-weight: 600;
              margin-bottom: 8px;
              white-space: normal;
              overflow-wrap: anywhere;
            }
            .glance-grid.has-two-line-titles .glance-card-title {
              height: 2.4em;
              line-height: 1.2;
            }
            .glance-card-number {
              color: #17151C;
              font-size: 1.6rem;
              font-weight: 700;
              line-height: 1.15;
              margin-bottom: 6px;
            }
            .country-glance-card {
              border-left: 4px solid #F2A900;
              border-radius: 12px;
            }
            @media (max-width: 900px) {
              .glance-grid {
                grid-template-columns: repeat(3, minmax(0, 1fr));
              }
            }
            @media (max-width: 600px) {
              .glance-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
              }
            }
            .glance-grid.five-card-grid {
              grid-template-columns: repeat(5, minmax(0, 1fr));
            }
            </style>
            """
        )

        glance_rows = []
        if comparison_mode:
            first_row = latest_rows[0]
            second_row = latest_rows[1]
            latest_year = int(first_row["year"])
            group_heading = (
                f"{first_row['country_name']} vs {second_row['country_name']} "
                f"· {indicator_short_name} · Latest Year {latest_year}"
            )
            glance_rows.append(
                mo.md(group_heading).style(
                    {
                        "color": "#6B6878",
                        "font-size": "0.78rem",
                    }
                )
            )

            difference = first_row["access_rate"] - second_row["access_rate"]
            if difference > 0:
                difference_note = f"{first_row['country_name']} higher"
            elif difference < 0:
                difference_note = f"{second_row['country_name']} higher"
            else:
                difference_note = "Equal access rates"

            comparison_cards = []
            comparison_card_titles = []
            first_rate_title = (
                f"{first_row['country_name']} Overall Access Rate"
            )
            comparison_card_titles.append(first_rate_title)
            comparison_cards.append(
                make_card(
                    first_rate_title,
                    f'{round(first_row["access_rate"], 1):.1f}%',
                    "weighted by population",
                    "group-glance-card",
                )
            )
            second_rate_title = (
                f"{second_row['country_name']} Overall Access Rate"
            )
            comparison_card_titles.append(second_rate_title)
            comparison_cards.append(
                make_card(
                    second_rate_title,
                    f'{round(second_row["access_rate"], 1):.1f}%',
                    "weighted by population",
                    "group-glance-card",
                )
            )
            comparison_card_titles.append("Gap Between Subregions")
            comparison_cards.append(
                make_card(
                    "Gap Between Subregions",
                    f"{difference:+.1f} points",
                    difference_note,
                    "group-glance-card",
                )
            )
            first_people_title = (
                f"{first_row['country_name']} People Without Access"
            )
            comparison_card_titles.append(first_people_title)
            comparison_cards.append(
                make_card(
                    first_people_title,
                    (
                        f'{first_row["people_without_access"] / 1_000_000:.1f} '
                        "million"
                    ),
                    "estimate",
                    "group-glance-card",
                )
            )
            second_people_title = (
                f"{second_row['country_name']} People Without Access"
            )
            comparison_card_titles.append(second_people_title)
            comparison_cards.append(
                make_card(
                    second_people_title,
                    (
                        f'{second_row["people_without_access"] / 1_000_000:.1f} '
                        "million"
                    ),
                    "estimate",
                    "group-glance-card",
                )
            )
            glance_rows.append(glance_styles)
            glance_rows.append(
                card_grid(
                    comparison_cards,
                    len(comparison_cards),
                    comparison_card_titles,
                    "five-card-grid",
                )
            )
        elif group_summary is not None:
            latest_year = int(group_summary["latest_year"])
            group_heading = (
                f"{group_label} · {indicator_short_name} · Latest Year "
                f"{latest_year}"
            )
            glance_rows.append(
                mo.md(group_heading).style(
                    {
                        "color": "#6B6878",
                        "font-size": "0.78rem",
                    }
                )
            )

            group_cards = []
            group_card_titles = []
            group_card_titles.append("Overall Access Rate")
            group_cards.append(
                make_card(
                    "Overall Access Rate",
                    f'{round(group_summary["overall_access_rate"], 1):.1f}%',
                    "weighted by population",
                    "group-glance-card",
                ),
            )
            group_card_titles.append("People Without Access")
            group_cards.append(
                make_card(
                    "People Without Access",
                    (
                        f'{group_summary["total_people_without_access"] / 1_000_000:.1f} million'
                    ),
                    "estimate",
                    "group-glance-card",
                ),
            )
            group_card_titles.append("Spread Between Countries")
            group_cards.append(
                make_card(
                    "Spread Between Countries",
                    (
                        f'{group_summary["spread_between_countries"]:.1f} points'
                    ),
                    (
                        f'{group_summary["highest_access_country"]} '
                        f'{group_summary["highest_access_rate"]:.1f}% · '
                        f'{group_summary["biggest_gap_country"]} '
                        f'{group_summary["biggest_gap_rate"]:.1f}%'
                    ),
                    "group-glance-card",
                ),
            )
            group_card_titles.append("Most People Without Access")
            group_cards.append(
                make_card(
                    "Most People Without Access",
                    (
                        f'{group_summary["most_people_without_access"] / 1_000_000:.1f} million'
                    ),
                    group_summary["most_people_country"],
                    "group-glance-card",
                ),
            )
            group_card_titles.append("Biggest Improvement")
            group_cards.append(
                make_card(
                    "Biggest Improvement",
                    (
                        f'{group_summary["fastest_improver_change"]:+.1f} points'
                    ),
                    (
                        f'{group_summary["fastest_improver_country"]}, '
                        f'since {start_year}'
                    ),
                    "group-glance-card",
                ),
            )
            glance_rows.append(glance_styles)
            glance_rows.append(
                card_grid(
                    group_cards,
                    len(group_cards),
                    group_card_titles,
                )
            )

        if country_name is not None and not comparison_mode:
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

                country_start = None
                for row in rows:
                    if row["country_name"] == country_name:
                        if country_start is None:
                            country_start = row
                        elif row["year"] < country_start["year"]:
                            country_start = row

                change_points = None
                if country_start is not None:
                    change_points = (
                        country_result["access_rate"]
                        - country_start["access_rate"]
                    )
                    country_start_year = int(country_start["year"])
                else:
                    country_start_year = int(start_year)

                if change_points is None:
                    change_text = "N/A"
                else:
                    change_text = f"{change_points:+.1f} points"

                country_vs_group = (
                    country_result["access_rate"]
                    - group_summary["overall_access_rate"]
                )
                if country_vs_group > 0:
                    vs_group_text = f"{country_vs_group:+.1f} above"
                elif country_vs_group < 0:
                    vs_group_text = f"{country_vs_group:.1f} below"
                else:
                    vs_group_text = "0.0 at average"

                glance_rows.append(
                    mo.md(f"### {country_name}").style(
                        {
                            "font-weight": "400",
                            "margin-top": "8px",
                        }
                    )
                )
                country_cards = []
                country_card_titles = []
                country_card_titles.append("Access Rate")
                country_cards.append(
                    make_card(
                        "Access Rate",
                        f'{round(country_result["access_rate"], 1):.1f}%',
                        f'latest year {int(country_result["year"])}',
                        "country-glance-card",
                    ),
                )
                country_card_titles.append("People Without Access")
                country_cards.append(
                    make_card(
                        "People Without Access",
                        (
                            f'{country_result["people_without_access"] / 1_000_000:.1f} million'
                        ),
                        "estimate",
                        "country-glance-card",
                    ),
                )
                country_card_titles.append(f"Rank in {group_label}")
                country_cards.append(
                    make_card(
                        f"Rank in {group_label}",
                        f"{country_rank} of {len(latest_rows)}",
                        "1 = highest access",
                        "country-glance-card",
                    ),
                )
                country_card_titles.append(f"Change Since {int(start_year)}")
                country_cards.append(
                    make_card(
                        f"Change Since {int(start_year)}",
                        change_text,
                        (
                            f'from {country_start_year} to '
                            f'{int(country_result["year"])}'
                        ),
                        "country-glance-card",
                    )
                )
                country_card_titles.append(f"Vs {group_label}")
                country_cards.append(
                    make_card(
                        f"Vs {group_label}",
                        vs_group_text,
                        "compared with weighted group rate",
                        "country-glance-card",
                    )
                )
                glance_rows.append(
                    card_grid(
                        country_cards,
                        len(country_cards),
                        country_card_titles,
                    )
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

        chart_palette = [
            "#4B2E83",
            "#F2A900",
            "#6B6878",
            "#8E7CC3",
            "#2F4858",
            "#C97B2B",
            "#B5A8D6",
            "#5E8B7E",
            "#9C4F6B",
            "#D9B44A",
            "#3E5C9A",
            "#A67B5B",
            "#7A6F9B",
            "#C4A1C9",
            "#4F6D7A",
            "#E0A890",
            "#8C6D46",
            "#5B5470",
        ]
        chart_rows = []
        for row in rows:
            chart_row = dict(row)
            chart_row["country"] = row["country_name"]
            chart_rows.append(chart_row)

        sorted_latest_rows = []
        for row in latest_rows:
            sorted_latest_rows.append(row)
        for i in range(len(sorted_latest_rows)):
            for j in range(i + 1, len(sorted_latest_rows)):
                if (
                    sorted_latest_rows[j]["access_rate"]
                    > sorted_latest_rows[i]["access_rate"]
                ):
                    temp = sorted_latest_rows[i]
                    sorted_latest_rows[i] = sorted_latest_rows[j]
                    sorted_latest_rows[j] = temp

        country_sort = []
        for row in sorted_latest_rows:
            country_sort.append(row["country_name"])

        overlap_threshold = 1.0
        if rows:
            highest_access = rows[0]["access_rate"]
            lowest_access = rows[0]["access_rate"]
            for row in rows:
                if row["access_rate"] > highest_access:
                    highest_access = row["access_rate"]
                if row["access_rate"] < lowest_access:
                    lowest_access = row["access_rate"]
            if highest_access != lowest_access:
                overlap_threshold = 6 * (highest_access - lowest_access) / 450

        overlap_groups = []
        current_overlap_group = []
        for row in sorted_latest_rows:
            if not current_overlap_group:
                current_overlap_group.append(row)
            elif (
                current_overlap_group[-1]["access_rate"] - row["access_rate"]
                <= overlap_threshold
            ):
                current_overlap_group.append(row)
            else:
                if len(current_overlap_group) >= 2:
                    overlap_groups.append(current_overlap_group)
                current_overlap_group = [row]
        if len(current_overlap_group) >= 2:
            overlap_groups.append(current_overlap_group)

        chart_notes = [
            "Source: World Bank World Development Indicators.",
            (
                "Where the World Bank has no figure for a country in a year, "
                "that year is skipped and the line joins the years either side."
            ),
        ]
        if comparison_mode:
            chart_notes.append(
                "Subregions in the legend are listed from highest to lowest "
                "access in the latest year."
            )
            chart_notes.append(
                "Each line is the population-weighted rate of the subregion's countries."
            )
            if availability_note is not None:
                chart_notes.append(availability_note)
        else:
            chart_notes.append(
                "Countries in the legend are listed from highest to lowest "
                "access in the latest year."
            )
        latest_chart_year = None
        for row in sorted_latest_rows:
            if latest_chart_year is None or row["year"] > latest_chart_year:
                latest_chart_year = int(row["year"])
        for overlap_group in overlap_groups:
            group_countries = []
            for row in overlap_group:
                access_rate = row["access_rate"]
                if access_rate == round(access_rate):
                    access_text = f"{round(access_rate):.0f}%"
                else:
                    access_text = f"{access_rate:.1f}%"
                group_countries.append(
                    f'{row["country_name"]} ({access_text})'
                )
            if len(group_countries) == 2:
                country_list = group_countries[0] + " and " + group_countries[1]
            else:
                country_list = ", ".join(group_countries[:-1])
                country_list += " and " + group_countries[-1]

            chart_notes.append(
                f"Lines close together in {latest_chart_year}: "
                f"{country_list}."
            )

        wide_notes = "\n".join(chart_notes)
        narrow_note_lines = []
        for note in chart_notes:
            words = note.split()
            current_line = ""
            for word in words:
                if current_line and len(current_line) + 1 + len(word) > 60:
                    narrow_note_lines.append(current_line)
                    current_line = word
                elif current_line:
                    current_line += " " + word
                else:
                    current_line = word
            if current_line:
                narrow_note_lines.append(current_line)
        narrow_notes = "\n".join(narrow_note_lines)

        focus_country_condition = None
        default_point_size = 30
        if country_name is not None and not comparison_mode:
            focus_country_condition = alt.datum.country == country_name
        else:
            default_point_size = 36
        series_label = "Subregion" if comparison_mode else "Country"

        line_opacity = alt.value(1)
        line_width = alt.value(2)
        point_size = alt.value(default_point_size)
        if focus_country_condition is not None:
            line_opacity = alt.condition(
                focus_country_condition,
                alt.value(1),
                alt.value(0.8),
            )
            line_width = alt.condition(
                focus_country_condition,
                alt.value(2.4),
                alt.value(2),
            )
            point_size = alt.condition(
                focus_country_condition,
                alt.value(36),
                alt.value(30),
            )

        line_chart = (
            alt.Chart(alt.Data(values=chart_rows))
            .mark_line()
            .encode(
                x=alt.X(
                    "year:Q",
                    title="Year",
                    axis=alt.Axis(format="d", tickMinStep=1),
                ),
                y=alt.Y(
                    "access_rate:Q",
                    title="Access rate (%)",
                    scale=alt.Scale(zero=False, nice=True),
                ),
                color=alt.Color(
                    "country:N",
                    title=series_label,
                    legend=alt.Legend(
                        orient="right",
                        symbolType="circle",
                    ),
                    scale=alt.Scale(
                        domain=country_sort,
                        range=chart_palette,
                    ),
                ),
                opacity=line_opacity,
                size=line_width,
                tooltip=[
                    alt.Tooltip("country:N", title=series_label),
                    alt.Tooltip("year:Q", title="Year", format="d"),
                    alt.Tooltip(
                        "access_rate:Q",
                        title="Access rate (%)",
                        format=".1f",
                    ),
                ],
            )
        )

        point_chart = (
            alt.Chart(alt.Data(values=chart_rows))
            .mark_circle()
            .encode(
                x=alt.X(
                    "year:Q",
                    title="Year",
                    axis=alt.Axis(format="d", tickMinStep=1),
                ),
                y=alt.Y(
                    "access_rate:Q",
                    title="Access rate (%)",
                    scale=alt.Scale(zero=False, nice=True),
                ),
                color=alt.Color(
                    "country:N",
                    title=series_label,
                    scale=alt.Scale(
                        domain=country_sort,
                        range=chart_palette,
                    ),
                    legend=None,
                ),
                opacity=line_opacity,
                size=point_size,
                tooltip=[
                    alt.Tooltip("country:N", title=series_label),
                    alt.Tooltip("year:Q", title="Year", format="d"),
                    alt.Tooltip(
                        "access_rate:Q",
                        title="Access rate (%)",
                        format=".1f",
                    ),
                ],
            )
        )
        chart_source = (
            alt.Chart(
                alt.Data(
                    values=[
                        {
                            "wide_notes": wide_notes,
                            "narrow_notes": narrow_notes,
                        }
                    ]
                )
            )
            .transform_calculate(
                notes="width > 700 ? datum.wide_notes : datum.narrow_notes"
            )
            .mark_text(
                align="left",
                baseline="top",
                clip=False,
                fontSize=11,
                color="#6B6878",
                lineBreak="\n",
            )
            .encode(
                x=alt.value(0),
                y=alt.value(450 + 45),
                text="notes:N",
            )
        )
        chart = alt.layer(line_chart, point_chart, chart_source).properties(
            title=chart_title,
            width="container",
            height=450,
            autosize=alt.AutoSizeParams(type="fit-x", contains="padding"),
        )

        contents = []
        if controls is not None:
            contents.append(controls)
        contents.extend(
            [
                mo.md("## At a Glance").style(
                    {"margin-top": "36px", "margin-bottom": "12px"}
                ),
            ]
        )
        if glance_rows:
            contents.append(mo.vstack(glance_rows, gap=0.75))
        contents.extend(
            [
                mo.md("## Latest Year").style(
                    {"margin-top": "36px", "margin-bottom": "12px"}
                ),
            ]
        )
        table_justify_columns = {
            "Year": "right",
            "Population": "right",
            "People without access (estimate)": "right",
        }
        if comparison_mode:
            table_justify_columns["Countries"] = "right"
            table_justify_columns["Overall access rate (%)"] = "right"
        else:
            table_justify_columns["Access rate (%)"] = "right"
        contents.append(
            mo.ui.table(
                table_rows,
                selection=None,
                show_search=False,
                show_column_summaries=False,
                show_data_types=False,
                show_download=False,
                text_justify_columns=table_justify_columns,
            )
        )
        if comparison_mode and availability_note is not None:
            contents.append(
                mo.md(availability_note).style(
                    {
                        "color": "#6B6878",
                        "font-size": "0.78rem",
                    }
                )
            )
        contents.append(
            mo.md("## Access Over Time").style(
                {"margin-top": "36px", "margin-bottom": "12px"}
            )
        )
        return mo.vstack(contents), chart

    return (render_access_results,)


@app.cell
def _(ask_button, get_selection, mo, question):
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
        "Type a question and click **Ask**, or choose from the lists below: a subregion, a service, a start year and, optionally, a country. **Compare with** sets the group: the subregion, the country's land neighbours, or another subregion. Each answer shows key figures, the latest year in a table and the trend in a chart."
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
    _selection = get_selection()
    if _selection["read_as"] is not None:
        ask_panel_contents.append(
            mo.md(_selection["read_as"]).style(
                {
                    "color": "#6B6878",
                    "font-size": "0.78rem",
                    "margin-top": "6px",
                }
            )
        )

    ask_panel = mo.vstack(ask_panel_contents).style(
        {
            "background": "#F5F3F8",
            "border": "1px solid #E2DEEA",
            "border-radius": "12px",
            "padding": "20px",
        }
    )

    banner_intro = mo.vstack([header_band, intro, how_to_use, ask_panel])
    banner_intro
    return (banner_intro,)


@app.cell
def _(
    ask_button,
    connection,
    country_names,
    get_selection,
    indicator_labels,
    nearest_start_year,
    question,
    set_selection,
    start_years,
    subregions,
    ask_for_values,
    check_values,
    instructions,
    mo,
):
    import anthropic

    ai_view = None
    if ask_button.value:
        _selection = get_selection()
        _selection["read_as"] = None
        set_selection(_selection)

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
            requested_start_year = values.get("start_year")
            start_year_was_adjusted = False
            if (
                isinstance(requested_start_year, int)
                and not isinstance(requested_start_year, bool)
                and requested_start_year not in start_years
            ):
                values["start_year"] = nearest_start_year(requested_start_year)
                start_year_was_adjusted = True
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
                _selected_subregion = values["subregion"]
                second_subregion = values.get("second_subregion")
                if second_subregion is not None:
                    country = None
                if country is not None:
                    _country_row = connection.execute(
                        """
                        SELECT subregion, country_code
                        FROM countries
                        WHERE name = ?
                        """,
                        [country],
                    ).fetchone()
                    if _country_row is None or _country_row[0] is None:
                        raise ValueError(
                            f"No subregion found for country {country!r}."
                        )
                    _selected_subregion = _country_row[0]

                _selected_country = country
                if _selected_country is None:
                    _selected_country = "(none)"
                _selected_compare_with = "Subregion"
                selected_comparison_note = None
                question_lower = question.value.lower()
                if second_subregion is not None:
                    _selected_compare_with = "Another subregion"
                elif "neighbour" in question_lower or "neighbor" in question_lower:
                    _selected_compare_with = "Neighbours"
                    if country is None:
                        selected_comparison_note = (
                            "Choose a country to compare with its neighbours."
                        )
                    else:
                        _neighbour_row = connection.execute(
                            """
                            SELECT COUNT(*)
                            FROM borders AS b
                            WHERE b.country_code = ?
                              AND b.neighbour_code <> b.country_code
                            """,
                            [_country_row[1]],
                        ).fetchone()
                        if _neighbour_row[0] == 0:
                            _selected_compare_with = "Subregion"
                            selected_comparison_note = (
                                f"{country} has no African land neighbours, "
                                "so its subregion is shown."
                            )
                selected_read_as = (
                    f"Read as: {_selected_subregion}; {values['indicator']}; "
                    f"from {values['start_year']}"
                )
                if start_year_was_adjusted:
                    selected_read_as += (
                        f" (adjusted from {requested_start_year} to the nearest "
                        "allowed year)"
                    )
                if country is not None:
                    selected_read_as += f"; country {country}"
                if _selected_compare_with == "Neighbours":
                    selected_read_as += "; compared with Neighbours"
                elif second_subregion is not None:
                    selected_read_as += f" vs {second_subregion}"
                set_selection(
                    {
                        "subregion": _selected_subregion,
                        "indicator": values["indicator"],
                        "start_year": values["start_year"],
                        "country": _selected_country,
                        "compare_with": _selected_compare_with,
                        "second_subregion": second_subregion,
                        "comparison_note": selected_comparison_note,
                        "read_as": selected_read_as,
                    }
                )

    ai_output = None
    if ask_button.value:
        ai_output = ai_view
    ai_output
    return (ai_view,)


@app.cell
def _(
    connection,
    get_selection,
    indicator_labels,
    mo,
    nearest_start_year,
    set_selection,
    start_years,
    subregions,
):
    def country_has_neighbours(country_name):
        country_row = connection.execute(
            "SELECT country_code FROM countries WHERE name = ?",
            [country_name],
        ).fetchone()
        if country_row is None:
            raise ValueError(f"No country code found for {country_name!r}.")
        neighbour_row = connection.execute(
            """
            SELECT COUNT(*)
            FROM borders AS b
            WHERE b.country_code = ?
              AND b.neighbour_code <> b.country_code
            """,
            [country_row[0]],
        ).fetchone()
        return neighbour_row[0] > 0

    def update_subregion(value):
        _selection = get_selection()
        comparison_note = None
        if _selection["compare_with"] == "Neighbours":
            comparison_note = "Choose a country to compare with its neighbours."
        second_subregion = None
        for candidate in subregions:
            if candidate != value:
                second_subregion = candidate
                break
        if second_subregion is None:
            raise ValueError("A second subregion is not available.")
        set_selection(
            {
                "subregion": value,
                "indicator": _selection["indicator"],
                "start_year": _selection["start_year"],
                "country": "(none)",
                "compare_with": _selection["compare_with"],
                "second_subregion": second_subregion,
                "comparison_note": comparison_note,
                "read_as": None,
            }
        )

    def update_indicator(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": value,
                "start_year": _selection["start_year"],
                "country": _selection["country"],
                "compare_with": _selection["compare_with"],
                "second_subregion": _selection["second_subregion"],
                "comparison_note": _selection["comparison_note"],
                "read_as": None,
            }
        )

    def update_start_year(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": _selection["indicator"],
                "start_year": value,
                "country": _selection["country"],
                "compare_with": _selection["compare_with"],
                "second_subregion": _selection["second_subregion"],
                "comparison_note": _selection["comparison_note"],
                "read_as": None,
            }
        )

    def update_country(value):
        _selection = get_selection()
        compare_with = _selection["compare_with"]
        comparison_note = None
        if compare_with == "Neighbours":
            if value == "(none)":
                comparison_note = (
                    "Choose a country to compare with its neighbours."
                )
            elif not country_has_neighbours(value):
                compare_with = "Subregion"
                comparison_note = (
                    f"{value} has no African land neighbours, "
                    "so its subregion is shown."
                )
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": _selection["indicator"],
                "start_year": _selection["start_year"],
                "country": value,
                "compare_with": compare_with,
                "second_subregion": _selection["second_subregion"],
                "comparison_note": comparison_note,
                "read_as": None,
            }
        )

    def update_second_subregion(value):
        _selection = get_selection()
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": _selection["indicator"],
                "start_year": _selection["start_year"],
                "country": _selection["country"],
                "compare_with": _selection["compare_with"],
                "second_subregion": value,
                "comparison_note": _selection["comparison_note"],
                "read_as": None,
            }
        )

    def update_compare_with(value):
        _selection = get_selection()
        comparison_note = None
        if value == "Neighbours":
            if _selection["country"] == "(none)":
                comparison_note = (
                    "Choose a country to compare with its neighbours."
                )
            elif not country_has_neighbours(_selection["country"]):
                value = "Subregion"
                comparison_note = (
                    f"{_selection['country']} has no African land neighbours, "
                    "so its subregion is shown."
                )
        second_subregion = _selection["second_subregion"]
        if value == "Another subregion":
            second_subregion = None
            for candidate in subregions:
                if candidate != _selection["subregion"]:
                    second_subregion = candidate
                    break
            if second_subregion is None:
                raise ValueError("A second subregion is not available.")
        set_selection(
            {
                "subregion": _selection["subregion"],
                "indicator": _selection["indicator"],
                "start_year": _selection["start_year"],
                "country": (
                    "(none)"
                    if value == "Another subregion"
                    else _selection["country"]
                ),
                "compare_with": value,
                "second_subregion": second_subregion,
                "comparison_note": comparison_note,
                "read_as": None,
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
        options=start_years,
        value=(
            _selection["start_year"]
            if _selection["start_year"] in start_years
            else nearest_start_year(_selection["start_year"])
        ),
        label="Start year",
        on_change=update_start_year,
    )

    return (
        subregion_dropdown,
        indicator_dropdown,
        start_year_dropdown,
        update_country,
        update_compare_with,
        update_second_subregion,
    )


@app.cell
def _(
    connection,
    get_selection,
    indicator_dropdown,
    mo,
    start_year_dropdown,
    subregions,
    subregion_dropdown,
    update_compare_with,
    update_country,
    update_second_subregion,
):
    _selection = get_selection()
    _country_rows = connection.execute(
        "SELECT name FROM countries WHERE subregion = ? ORDER BY name",
        [subregion_dropdown.value],
    ).fetchall()
    _country_options = ["(none)"]
    for _row in _country_rows:
        _country_options.append(_row[0])

    country_dropdown = mo.ui.dropdown(
        options=_country_options,
        value=_selection["country"],
        label="Country",
        on_change=update_country,
    )

    second_subregion_options = []
    for _subregion in subregions:
        if _subregion != subregion_dropdown.value:
            second_subregion_options.append(_subregion)
    if not second_subregion_options:
        raise ValueError("A second subregion is not available.")
    second_subregion_value = _selection["second_subregion"]
    if second_subregion_value not in second_subregion_options:
        second_subregion_value = second_subregion_options[0]
    second_subregion_dropdown = mo.ui.dropdown(
        options=second_subregion_options,
        value=second_subregion_value,
        label="Second subregion",
        on_change=update_second_subregion,
    )

    compare_dropdown = mo.ui.dropdown(
        options=["Subregion", "Neighbours", "Another subregion"],
        value=_selection["compare_with"],
        label="Compare with",
        on_change=update_compare_with,
    )

    control_items = [
        subregion_dropdown,
        indicator_dropdown,
        start_year_dropdown,
    ]
    if _selection["compare_with"] != "Another subregion":
        control_items.append(country_dropdown)
    control_items.append(compare_dropdown)
    if _selection["compare_with"] == "Another subregion":
        control_items.append(second_subregion_dropdown)

    controls_row = mo.hstack(
        control_items,
        justify="start",
        gap=1,
        wrap=True,
    )
    controls = mo.vstack(
        [
            mo.md("### Or Choose from the Lists"),
            controls_row,
        ]
    )

    return (
        controls,
        country_dropdown,
        compare_dropdown,
        second_subregion_dropdown,
    )


@app.cell
def _(
    controls,
    indicators,
    mo,
    access_by_country,
    access_by_neighbours,
    connection,
    get_selection,
    render_access_results,
    subregion_dropdown,
    indicator_dropdown,
    start_year_dropdown,
    country_dropdown,
    compare_dropdown,
    second_subregion_dropdown,
):
    _selected_subregion = subregion_dropdown.value
    _selected_indicator = indicator_dropdown.value
    _selected_start_year = start_year_dropdown.value
    _selected_country = country_dropdown.value
    _selected_compare_with = compare_dropdown.value
    _selected_second_subregion = second_subregion_dropdown.value

    _use_neighbours = False
    _group_label = _selected_subregion
    _selection = get_selection()
    _controls_note = None
    if _selected_compare_with == "Another subregion":
        if _selected_second_subregion == _selected_subregion:
            raise ValueError("The two selected subregions must be different.")
    elif _selected_compare_with == "Neighbours" and _selected_country != "(none)":
        _country_code_row = connection.execute(
            "SELECT country_code FROM countries WHERE name = ?",
            [_selected_country],
        ).fetchone()
        if _country_code_row is None:
            raise ValueError(f"No country code found for {_selected_country!r}.")
        _neighbour_count_row = connection.execute(
            """
            SELECT COUNT(*)
            FROM borders AS b
            WHERE b.country_code = ?
              AND b.neighbour_code <> b.country_code
            """,
            [_country_code_row[0]],
        ).fetchone()
        if _neighbour_count_row[0] > 0:
            _use_neighbours = True
            _group_label = _selected_country + " and Neighbours"
        else:
            _controls_note = (
                f"{_selected_country} has no African land neighbours, "
                "so its subregion is shown."
            )
    elif (
        _selected_compare_with == "Neighbours"
        and _selected_country == "(none)"
    ):
        _controls_note = (
            f"No country chosen, so all of {_selected_subregion} is "
            "shown. Choose a country to compare it with its neighbours."
        )
    elif _selection["comparison_note"] is not None:
        _controls_note = _selection["comparison_note"]

    controls_contents = [controls]
    if _controls_note is not None:
        controls_contents.append(
            mo.md(_controls_note).style(
                {
                    "color": "#6B6878",
                    "font-size": "0.85rem",
                    "margin-top": "0px",
                }
            )
        )
    controls_with_note = mo.vstack(controls_contents).style(
        {
            "background": "#F5F3F8",
            "border": "1px solid #E2DEEA",
            "border-radius": "12px",
            "padding": "20px",
            "margin-top": "0px",
        }
    )

    indicator_code = None
    for _indicator_label, _indicator_code in indicators:
        if _indicator_label == _selected_indicator:
            indicator_code = _indicator_code

    if indicator_code is None:
        raise ValueError(
            f"No database code found for indicator {_selected_indicator!r}."
        )

    if _selected_compare_with == "Another subregion":
        access_results = access_by_country(
            _selected_subregion,
            indicator_code,
            _selected_start_year,
        )
        second_access_results = access_by_country(
            _selected_second_subregion,
            indicator_code,
            _selected_start_year,
        )
    elif _use_neighbours:
        _country_row = connection.execute(
            "SELECT country_code FROM countries WHERE name = ?",
            [_selected_country],
        ).fetchone()
        if _country_row is None:
            raise ValueError(
                f"No country code found for {_selected_country!r}."
            )
        access_results = access_by_neighbours(
            _country_row[0],
            indicator_code,
            _selected_start_year,
        )
    else:
        access_results = access_by_country(
            _selected_subregion,
            indicator_code,
            _selected_start_year,
        )

    focus_country = _selected_country
    if focus_country == "(none)" or _selected_compare_with == "Another subregion":
        focus_country = None

    view, chart = render_access_results(
        access_results["rows"],
        _selected_indicator,
        _selected_start_year,
        controls_with_note,
        country_name=focus_country,
        group_label=_group_label,
        group_summary=access_results["summary"],
        second_subregion=(
            _selected_second_subregion
            if _selected_compare_with == "Another subregion"
            else None
        ),
        second_subregion_rows=(
            second_access_results["rows"]
            if _selected_compare_with == "Another subregion"
            else None
        ),
    )

    view
    return view, chart


@app.cell
def _(chart):
    chart
    return


@app.cell
def _(banner_intro, chart, mo, view):
    mo.vstack(
        [
            mo.md("## About the Data").style({"margin-bottom": "0"}),
            mo.md(
                "### Sources\n\n"
                "- World Bank, World Development Indicators: access to electricity "
                "(EG.ELC.ACCS.ZS), basic drinking water (SH.H2O.BASW.ZS), basic sanitation "
                "(SH.STA.BASS.ZS), internet use (IT.NET.USER.ZS), clean cooking fuels "
                "(EG.CFT.ACCS.ZS) and total population (SP.POP.TOTL). Downloaded through "
                "the World Bank API on 14 December 2026.\n"
                "- Subregions: United Nations Statistics Division, "
                "[M49 standard](https://unstats.un.org/unsd/methodology/m49/).\n"
                "- Land borders: GeoNames country information ([GeoNames](https://www.geonames.org/), CC BY 4.0). The Botswana–Zambia border at Kazungula, missing from GeoNames, was added by hand.\n"
                "- Typed questions are read by a DeepSeek model through OpenRouter, which "
                "turns them into the list choices. It does not produce any of the numbers; "
                "every number comes from the World Bank data."
            ).style({"margin-top": "0"}),
            mo.accordion(
                {
                    "How the Numbers Are Calculated": mo.md(
                        "- People without access = (100 − access rate) ÷ 100 × population, "
                        "for the same country and year. It is an estimate.\n"
                        "- Overall access rate = total people with access ÷ total population "
                        "of the countries shown, so larger countries count for more. It is "
                        "not a simple average of country rates.\n"
                        "- Spread between countries = highest minus lowest country rate in "
                        "the latest year.\n"
                        "- Biggest improvement = the largest rise in percentage points from the "
                        "start year to the latest year.\n"
                        "- Rank: 1 = highest access among the countries shown in the latest "
                        "year.\n"
                        "- Neighbours = the chosen country and the African countries it shares a land border with.\n"
                        "- Another subregion: each subregion's rate is weighted by population, using only countries with a figure for the latest year; any country left out is named under the table and chart."
                    ),
                    "Limitations": mo.md(
                        '- Water and sanitation figures are "basic" service, a lower bar than '
                        'the "safely managed" level used in the UN Sustainable Development '
                        "Goals.\n"
                        "- Clean cooking figures are published rounded to whole numbers, so "
                        "small changes may not show.\n"
                        "- Some countries have missing years, and some series stop early. "
                        "Missing years are skipped.\n"
                        "- World Bank figures are estimates and are revised over time; people "
                        "without access combines two estimates (access rate and population).\n"
                        '- The AI step can misread a question. The "Read as" line shows what '
                        "it understood, and the lists can be used to correct it.\n"
                        '- Country names are shown as the World Bank publishes them, for '
                        'example Egypt appears as "Egypt, Arab Rep.".\n'
                        "- Neighbours include only African countries, so borders with countries outside Africa (for example Egypt and Israel) are not shown.\n"
                        "- Countries with the same rate share no rank; they are listed in table order.\n"
                        '- The "Lines close together" note compares each country\'s latest figure, which can be from an earlier year when recent data is missing.'
                    ),
                }
            ),
        ],
        gap=0.5
    )
    return


@app.cell
def _(banner_intro, chart, mo, view):
    mo.vstack(
        [
            mo.Html(
                '<footer style="background:#231F2E; color:white; border-radius:12px; '
                'padding:20px 28px; width:100%; box-sizing:border-box;">'
                '<div style="font-weight:700;">Basic Services in Africa · Maatla Mothelesi</div>'
                "<div>Final Project, OIM 7510 Programming for Business Analytics · MBA "
                "Program, Babson College</div>"
                "<div>Independent student project. Not affiliated with the World Bank or the "
                "United Nations.</div>"
                '<div><a href="https://github.com/MaatlaM/africa-basic-services" '
                'style="color:white; text-decoration:underline;">GitHub Repository</a> · '
                '<a href="https://data.worldbank.org" '
                'style="color:white; text-decoration:underline;">World Bank Data</a></div>'
                "</footer>"
            )
        ]
    )
    return


if __name__ == "__main__":
    app.run()
