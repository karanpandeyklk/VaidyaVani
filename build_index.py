
from dotenv import load_dotenv
load_dotenv(override=True)

from rag.document_loader import load_pdf_documents
from rag.chunker import chunk_documents
from rag.embeddings import generate_embeddings
from rag.vector_store import save_vectors


def build_index():

    print("Loading medical documents...")

    documents = load_pdf_documents()

    print("Total pages:", len(documents))

    print("Creating chunks...")

    chunks = chunk_documents(documents)

    print("Total chunks:", len(chunks))

    records = []

    batch_size = 50

    print("Generating embeddings...")

    for start in range(0, len(chunks), batch_size):

        batch = chunks[start:start + batch_size]

        texts = [chunk["text"] for chunk in batch]

        vectors = generate_embeddings(texts)

        for chunk, vector in zip(batch, vectors):

            records.append({
                "text": chunk["text"],
                "source": chunk["source"],
                "page": chunk["page"],
                "embedding": vector
            })

        print(
            f"Processed {len(records)}/{len(chunks)} chunks"
        )

    save_vectors(records)

    print("Medical knowledge index created successfully!")


if __name__ == "__main__":
    build_index()
