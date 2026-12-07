
import json
import math
import os

VECTOR_FILE = "data/medical_vectors.json"

# Minimum cosine similarity required for a result
SIMILARITY_THRESHOLD = 0.50


def save_vectors(records):
    os.makedirs("data", exist_ok=True)

    with open(VECTOR_FILE, "w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False)

    print(f"Saved {len(records)} vectors successfully!")


def load_vectors():
    if not os.path.exists(VECTOR_FILE):
        return []

    with open(VECTOR_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))

    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


def search_vectors(query_vector, top_k=3):
    records = load_vectors()
    results = []

    for record in records:
        score = cosine_similarity(
            query_vector,
            record["embedding"]
        )

        # Ignore irrelevant medical information
        if score >= SIMILARITY_THRESHOLD:
            results.append({
                "text": record["text"],
                "source": record["source"],
                "page": record["page"],
                "score": score
            })

    results.sort(key=lambda x: x["score"], reverse=True)

    return results[:top_k]
