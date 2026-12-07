
import os
import httpx

OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")

EMBEDDING_MODEL = "text-embedding-3-small"


def generate_embeddings(texts):

    if not OPENAI_KEY:
        raise ValueError("OPENAI_API_KEY is missing")

    response = httpx.post(
        "https://api.openai.com/v1/embeddings",
        headers={
            "Authorization": f"Bearer {OPENAI_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": EMBEDDING_MODEL,
            "input": texts
        },
        timeout=60
    )

    response.raise_for_status()

    data = response.json()["data"]

    return [item["embedding"] for item in data]
