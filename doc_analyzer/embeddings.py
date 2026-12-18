from sentence_transformers import SentenceTransformer

# Lightweight embedding model
embedding_model = SentenceTransformer("all-MiniLM-L6-v2")


def generate_embeddings(chunks):
    return embedding_model.encode(chunks)
