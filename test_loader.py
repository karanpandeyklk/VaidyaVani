from rag.document_loader import load_pdf_documents

documents = load_pdf_documents()

print("Total pages loaded:", len(documents))

for doc in documents[:3]:
    print("\nSource:", doc["source"])
    print("Page:", doc["page"])
    print("Text:", doc["text"][:300])