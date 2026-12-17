from pathlib import Path

import duckdb

from ai_step import ask_for_values, check_values, make_instructions


TEST_SENTENCES = [
    (
        "How does Botswana compare with its neighbours on electricity since 2015?",
        "Electricity",
        2015,
        "country",
        "Botswana",
    ),
    (
        "Water access in Eastern Africa from 2018",
        "Basic drinking water",
        2018,
        "subregion",
        "Eastern Africa",
    ),
    (
        "Is internet use growing in Nigeria?",
        "Internet use",
        2015,
        "country",
        "Nigeria",
    ),
    (
        "How has sanitation changed in Rwanda since 2020?",
        "Basic sanitation",
        2020,
        "country",
        "Rwanda",
    ),
    (
        "Electricity access in Western Africa from 2012",
        "Electricity",
        2012,
        "subregion",
        "Western Africa",
    ),
    (
        "Compare clean cooking fuels in Middle Africa since 2016",
        "Clean cooking fuels",
        2016,
        "subregion",
        "Middle Africa",
    ),
    (
        "Basic drinking water access in Southern Africa since 2019",
        "Basic drinking water",
        2019,
        "subregion",
        "Southern Africa",
    ),
    (
        "Internet use in Morocco since 2022",
        "Internet use",
        2022,
        "country",
        "Morocco",
    ),
    (
        "Clean cooking access in Eastern Africa since 2014",
        "Clean cooking fuels",
        2014,
        "subregion",
        "Eastern Africa",
    ),
    (
        "Sanitation in Western Africa since 2011",
        "Basic sanitation",
        2011,
        "subregion",
        "Western Africa",
    ),
    (
        "What about the Ivory Coast and clean water?",
        "Basic drinking water",
        2015,
        "country",
        "Cote d'Ivoire",
    ),
    (
        "How is Zambia doing on sanitation?",
        "Basic sanitation",
        2015,
        "country",
        "Zambia",
    ),
    (
        "Compare Madagascar and its neighbours on sanitation",
        "Basic sanitation",
        2015,
        "country",
        "Madagascar",
    ),
    (
        "How does Rwanda compare with its neighbours on electricity?",
        "Electricity",
        2015,
        "country",
        "Rwanda",
    ),
    (
        "Compare Southern Africa and East Africa regarding water",
        "Basic drinking water",
        2015,
        "subregion",
        "Southern Africa",
        "Eastern Africa",
    ),
]


def get_database_options(connection):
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
    indicator_labels = []
    for row in indicator_rows:
        indicator_labels.append(label_by_short_name[row[0]])

    country_rows = connection.execute(
        "SELECT name FROM countries ORDER BY name"
    ).fetchall()
    country_names = []
    for row in country_rows:
        country_names.append(row[0])

    return subregions, indicator_labels, country_names


def main():
    root = Path(__file__).resolve().parent
    database_path = root / "db" / "database.duckdb"
    connection = duckdb.connect(str(database_path), read_only=True)
    try:
        subregions, indicator_labels, country_names = get_database_options(
            connection
        )
    finally:
        connection.close()

    instructions = make_instructions(
        subregions,
        indicator_labels,
        country_names,
    )

    input_tokens = 0
    output_tokens = 0
    results = []
    for test in TEST_SENTENCES:
        sentence = test[0]
        expected_indicator = test[1]
        expected_year = test[2]
        selector = test[3]
        expected_place = test[4]
        expected_second_subregion = None
        if len(test) > 5:
            expected_second_subregion = test[5]

        values, model_reply = ask_for_values(sentence, instructions)
        input_tokens += (
            model_reply.usage.input_tokens
            + (model_reply.usage.cache_read_input_tokens or 0)
        )
        output_tokens += model_reply.usage.output_tokens

        problems = check_values(
            values,
            subregions,
            indicator_labels,
            country_names,
        )
        right = (
            not problems
            and values.get("indicator") == expected_indicator
            and values.get("start_year") == expected_year
            and values.get(selector) == expected_place
            and values.get("second_subregion") == expected_second_subregion
        )
        expected = (
            f"{expected_indicator}, {expected_year}, "
            f"{selector}: {expected_place}"
        )
        if expected_second_subregion is not None:
            expected += f", second_subregion: {expected_second_subregion}"
        results.append((sentence, expected, values, right))

    sentence_width = max(len(row[0]) for row in results)
    expected_width = max(len(row[1]) for row in results)
    model_width = max(len(str(row[2])) for row in results)
    print(
        f"{'Sentence':<{sentence_width}} | "
        f"{'Expected':<{expected_width}} | "
        f"{'Model values':<{model_width}} | Right"
    )
    print(
        f"{'-' * sentence_width}-+-"
        f"{'-' * expected_width}-+-"
        f"{'-' * model_width}-+------"
    )
    right_count = 0
    for sentence, expected, values, right in results:
        print(
            f"{sentence:<{sentence_width}} | "
            f"{expected:<{expected_width}} | "
            f"{str(values):<{model_width}} | {right}"
        )
        if right:
            right_count += 1

    total_cost = (
        input_tokens / 1_000_000 * 0.60
        + output_tokens / 1_000_000 * 2.40
    )
    print(f"{right_count} of {len(TEST_SENTENCES)} right")
    print(f"Total input tokens: {input_tokens}")
    print(f"Total output tokens: {output_tokens}")
    print(
        "Total cost at $0.60 per million input tokens and "
        f"$2.40 per million output tokens: ${total_cost:.6f}"
    )


if __name__ == "__main__":
    main()
