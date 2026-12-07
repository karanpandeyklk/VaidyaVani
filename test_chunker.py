
from rag.document_loader import load_pdf_documents
from rag.chunker import chunk_documents

documents = load_pdf_documents()

chunks = chunk_documents(documents)

print("Total pages:", len(documents))
print("Total chunks:", len(chunks))

for i, chunk in enumerate(chunks[:3]):

    print(f"\nChunk {i + 1}")
    print("Source:", chunk["source"])
    print("Page:", chunk["page"])
    print("Text:", chunk["text"][:200])
