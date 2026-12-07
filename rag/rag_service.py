
from rag.embeddings import generate_embeddings
from rag.vector_store import search_vectors


def get_relevant_context(question, top_k=3):

    query_vector = generate_embeddings([question])[0]

    results = search_vectors(query_vector, top_k=top_k)

    context_parts = []
    sources = []

    for result in results:

        context_parts.append(
            f"Source: {result['source']}, "
            f"Page: {result['page']}\n"
            f"Information: {result['text']}"
        )

        sources.append({
            "source": result["source"],
            "page": result["page"],
            "similarity": round(result["score"], 4)
        })

    context = "\n\n".join(context_parts)

    return context, sources

from rag.embeddings import generate_embeddings
from rag.vector_store import search_vectors


def get_relevant_context(question, top_k=3):

    query_vector = generate_embeddings([question])[0]

    results = search_vectors(query_vector, top_k=top_k)

    context_parts = []
    sources = []

    for result in results:

        context_parts.append(
            f"Source: {result['source']}, "
            f"Page: {result['page']}\n"
            f"Information: {result['text']}"
        )

        sources.append({
            "source": result["source"],
            "page": result["page"],
            "similarity": round(result["score"], 4)
        })

    context = "\n\n".join(context_parts)

    return context, sources
