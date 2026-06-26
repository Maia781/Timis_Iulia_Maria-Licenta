import os
from openai import OpenAI


DEFAULT_MODEL = "gpt-4o-mini"


def generate_text(prompt: str, model: str = DEFAULT_MODEL) -> str:
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "Cheia OPENAI_API_KEY nu este setată. "
            "Pornește aplicația dintr-un terminal care are variabila setată "
            "sau configureaz-o permanent în sistem / PyCharm."
        )

    client = OpenAI(api_key=api_key)

    response = client.responses.create(
        model=model,
        input=prompt,
        max_output_tokens = 1000
    )

    return response.output_text.strip()