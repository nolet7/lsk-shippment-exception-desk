"""Measure scoped TF-IDF against a labeled set and compare vector backends."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from uuid import uuid4

from sklearn.feature_extraction.text import TfidfVectorizer

from src.rag.evidence import PROCEDURES

QUERIES = Path(__file__).resolve().parents[2] / "data" / "curriculum_retrieval.json"


def evaluate(search):
    rows = json.loads(QUERIES.read_text())
    counts = Counter()
    for row in rows:
        result = search(row["domain"], row["query"])
        counts["correct"] += result == row["expected"]
        counts["abstentions"] += result is None
        counts["unsupported_answers"] += row["expected"] is None and result is not None
    return {"cases": len(rows), **counts}


def corpus(domain):
    return {
        code: doc["action"]
        for code, doc in PROCEDURES.items()
        if (code == "FREIGHT") == (domain == "freight")
    }


def vectors(documents, query):
    encoder = TfidfVectorizer(ngram_range=(1, 2), stop_words="english").fit(documents.values())
    return encoder.transform(documents.values()).toarray(), encoder.transform([query]).toarray()[0]


def lexical(domain, query):
    documents = corpus(domain)
    matrix, vector = vectors(documents, query)
    scores = matrix @ vector
    return list(documents)[scores.argmax()] if scores.max() >= 0.12 else None


def chroma(domain, query):
    import chromadb

    documents = corpus(domain)
    matrix, vector = vectors(documents, query)
    if max(matrix @ vector) < 0.12:
        return None
    client = chromadb.EphemeralClient()
    collection = client.create_collection(f"lsk-{uuid4().hex}")
    try:
        collection.add(ids=list(documents), embeddings=matrix.tolist())
        return collection.query(query_embeddings=[vector.tolist()], n_results=1)["ids"][0][0]
    finally:
        client.delete_collection(collection.name)


def pinecone(domain, query):
    from pinecone import Pinecone

    documents = corpus(domain)
    matrix, vector = vectors(documents, query)
    if max(matrix @ vector) < 0.12:
        return None
    dimension = int(os.environ["PINECONE_DIMENSION"])
    vectors_by_id = {code: padded(row, dimension) for code, row in zip(documents, matrix, strict=True)}
    index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index(host=os.environ["PINECONE_HOST"])
    namespace = "lsk-curriculum-" + uuid4().hex
    index.upsert(
        vectors=[{"id": code, "values": values} for code, values in vectors_by_id.items()],
        namespace=namespace,
    )
    try:
        import time

        for _ in range(6):
            matches = index.query(vector=padded(vector, dimension), top_k=1, namespace=namespace).matches
            if matches:
                return matches[0].id
            time.sleep(2)
        raise TimeoutError("Pinecone did not return the test vectors within the polling budget")
    finally:
        index.delete(delete_all=True, namespace=namespace)


def padded(row, dimension):
    if len(row) > dimension:
        raise ValueError("Use a larger dedicated Pinecone index")
    return row.tolist() + [0.0] * (dimension - len(row))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("lexical", "chroma", "pinecone"), default="lexical")
    args = parser.parse_args()
    print(json.dumps(evaluate({"lexical": lexical, "chroma": chroma, "pinecone": pinecone}[args.backend])))
