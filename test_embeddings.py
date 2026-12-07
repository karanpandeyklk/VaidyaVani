
from dotenv import load_dotenv
load_dotenv(override=True)

from rag.embeddings import generate_embeddings

texts = [
    "Dengue is a mosquito-borne viral infection.",
    "Common symptoms of dengue include fever and headache."
]

vectors = generate_embeddings(texts)

print("Total embeddings:", len(vectors))
print("Vector dimensions:", len(vectors[0]))
print("First vector values:", vectors[0][:5])
