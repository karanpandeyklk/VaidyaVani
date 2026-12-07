
from dotenv import load_dotenv

load_dotenv(override=True)

from rag.rag_service import get_relevant_context

question = "What are the common symptoms of dengue?"

context, sources = get_relevant_context(question)

print("\nRetrieved Medical Context:\n")
print(context)

print("\nSources:\n")
for source in sources:
    print(source)
