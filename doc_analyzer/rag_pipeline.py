from .embeddings import generate_embeddings, embedding_model
from .chroma_store import store_embeddings, search_embeddings
import ollama


def chunk_text(text, chunk_size=300, overlap=50):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size - 1")

    chunks = []
    start = 0
    text = text.strip()

    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap

    return chunks


def index_document(text, collection_name):

    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("The document contains no extractable text.")

    embeddings = generate_embeddings(chunks)

    store_embeddings(chunks, embeddings, collection_name)


def retrieve_context(question, collection_name):

    query_embedding = embedding_model.encode([question])[0]

    docs = search_embeddings(query_embedding, collection_name, k=2)

    return docs


# 🔥 Optimized LLM call
def generate_answer(context, question):

    # limit context size
    context = "\n".join(context)[:1500]

    prompt = f"""
You are a helpful AI assistant.

Answer ONLY from the given context.
If answer is not in context, say "Not found in document".

Context:
{context}

Question:
{question}

Answer:
"""

    response = ollama.chat(
        model="phi3",   # ✅ lightweight model
        options={
            "num_ctx": 1024   # reduce memory usage
        },
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    return response["message"]["content"]


def ask_question(question, collection_name):

    docs = retrieve_context(question, collection_name)

    answer = generate_answer(docs, question)

    return answer
