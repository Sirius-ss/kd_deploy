import os

import httpx


def call(path, payload):
    response = httpx.post(os.environ["INFERENCE_URL"].rstrip("/") + path,
                          json=payload, timeout=590, trust_env=False)
    response.raise_for_status()
    return response.json()


def get_bge_m3_embedding(texts):
    dense, sparse = [], []
    for i in range(0, len(texts), 32):
        data = call("/embed", {"texts": texts[i:i+32]})
        dense.extend(data["dense"])
        sparse.extend({int(k): v for k, v in row.items()} for row in data["sparse"])
    return {"dense": dense, "sparse": sparse}


def text_rerank(query, texts, limit=20):
    rows = []
    for i in range(0, len(texts), 32):
        result = call("/reranker", {"query": query, "documents": texts[i:i+32], "top_n": 32})
        rows.extend({"index": i + r["index"], "score": r["score"]} for r in result)
    return sorted(rows, key=lambda r: r["score"], reverse=True)[:limit]
