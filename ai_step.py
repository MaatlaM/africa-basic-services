import json
import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv


env_file = Path(__file__).resolve().parent / ".env"
load_dotenv(env_file, override=True)

MODEL = "deepseek/deepseek-v4.1-flash-1017"
client = anthropic.Anthropic(
    api_key=os.environ["OPENROUTER_API_KEY"],
    base_url="https://openrouter.ai/api",
)


def text_of(model_reply):
    return "".join(block.text for block in model_reply.content if block.type == "text")


def read_json(text):
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    return json.loads(text)


def make_instructions(subregions, indicator_labels, country_names):
    return (
        "Read the user's question. Reply with JSON only, with exactly five keys: "
        '"country", one of these country names or null: '
        + ", ".join(country_names)
        + '. If the user names a country, "country" must be that exact name, '
        "including when the question asks about its neighbours. Do not set it "
        "to null just because the user also names a subregion or comparison group."
        + '; "subregion", one of these subregions or null: '
        + ", ".join(subregions)
        + '; "second_subregion", one of these subregions or null: '
        + ", ".join(subregions)
        + ". When the user names two subregions to compare, put the first named "
        "subregion in subregion and the second named subregion in "
        "second_subregion. Otherwise use null for second_subregion."
        + '; "indicator", one of these indicator labels: '
        + ", ".join(indicator_labels)
        + '; "start_year", a whole number from 2010 to 2024. Use 2015 if the '
        "user gives no year. At least one of country and subregion must be given."
    )


def ask_for_values(sentence, instructions):
    model_reply = client.messages.create(
        model=MODEL,
        max_tokens=300,
        thinking={"type": "disabled"},
        system=instructions,
        messages=[{"role": "user", "content": sentence}],
    )
    try:
        values = read_json(text_of(model_reply))
    except json.JSONDecodeError:
        return {"not JSON": text_of(model_reply)}, model_reply
    if not isinstance(values, dict):
        return {"not a JSON object": text_of(model_reply)}, model_reply
    return values, model_reply


def check_values(values, subregions, indicator_labels, country_names):
    problems = []

    indicator = values.get("indicator")
    if indicator not in indicator_labels:
        problems.append(f"not an indicator in the database: {indicator!r}")

    start_year = values.get("start_year")
    if not isinstance(start_year, int) or isinstance(start_year, bool):
        problems.append(f"the start year is not a whole number: {start_year!r}")
    elif not 2010 <= start_year <= 2024:
        problems.append(
            f"the start year is outside 2010 to 2024: {start_year}"
        )

    country = values.get("country")
    if country is not None and country not in country_names:
        problems.append(f"not a country in the database: {country!r}")

    subregion = values.get("subregion")
    if subregion is not None and subregion not in subregions:
        problems.append(f"not a subregion in the database: {subregion!r}")

    second_subregion = values.get("second_subregion")
    if second_subregion is not None:
        if second_subregion not in subregions:
            problems.append(
                f"not a subregion in the database: {second_subregion!r}"
            )
        elif subregion is None:
            problems.append(
                "a first subregion is required for a second subregion"
            )
        elif second_subregion == subregion:
            problems.append("the two subregions must be different")

    if country is None and subregion is None:
        problems.append("the question does not name a country or subregion")

    return problems
