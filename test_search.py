
from dotenv import load_dotenv

load_dotenv(override=True)

from rag.embeddings import generate_embeddings
from rag.vector_store import search_vectors

question = "What are the common symptoms of dengue?"

print("Generating query embedding...")

query_vector = generate_embeddings([question])[0]

print("Searching medical knowledge base...")

results = search_vectors(query_vector, top_k=3)

print("\nQuestion:", question)

for i, result in enumerate(results, start=1):
    print(f"\nResult {i}")
    print("Similarity:", round(result["score"], 4))
    print("Source:", result["source"])
    print("Page:", result["page"])
    print("Information:", result["text"][:300])
