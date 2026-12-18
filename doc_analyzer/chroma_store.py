import chromadb
from pathlib import Path

CHROMA_PATH = Path(__file__).resolve().parent.parent / "data" / "chroma"
CHROMA_PATH.mkdir(parents=True, exist_ok=True)
client = chromadb.PersistentClient(path=str(CHROMA_PATH))


def store_embeddings(chunks, embeddings, collection_name):
    collection = client.get_or_create_collection(name=collection_name)

    ids = [str(i) for i in range(len(chunks))]

    collection.upsert(
        documents=chunks,
        embeddings=embeddings.tolist(),
        ids=ids
    )


def search_embeddings(query_embedding, collection_name, k=2):
    collection = client.get_collection(name=collection_name)

    results = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=k
    )

    documents = results.get("documents") or []
    return documents[0] if documents else []


def delete_collection(collection_name):
    client.delete_collection(name=collection_name)
