
import os
from pypdf import PdfReader

DOCUMENTS_FOLDER = "medical_documents"


def load_pdf_documents():
    documents = []

    if not os.path.exists(DOCUMENTS_FOLDER):
        os.makedirs(DOCUMENTS_FOLDER)
        return documents

    for filename in os.listdir(DOCUMENTS_FOLDER):

        if not filename.lower().endswith(".pdf"):
            continue

        file_path = os.path.join(DOCUMENTS_FOLDER, filename)

        reader = PdfReader(file_path)

        for page_number, page in enumerate(reader.pages, start=1):

            text = page.extract_text()

            if text and text.strip():

                documents.append({
                    "text": text.strip(),
                    "source": filename,
                    "page": page_number
                })

    return documents
