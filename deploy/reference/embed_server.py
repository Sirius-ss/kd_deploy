import os
from threading import Lock

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()
lock = Lock()
model = None


class Request(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=128)


@app.get("/healthy")
async def healthy():
    return {"alive": True}


def encode(engine, texts):
    out = engine.encode(texts, batch_size=2, max_length=8192,
                        return_dense=True, return_sparse=True, return_colbert_vecs=False)
    return {"dense": out["dense_vecs"].tolist(),
            "sparse": [{str(k): float(v) for k, v in row.items()}
                       for row in out["lexical_weights"]]}


def load():
    global model
    if model is None:
        from FlagEmbedding import BGEM3FlagModel
        engine = BGEM3FlagModel(os.getenv("BGE_PATH", "/data/models/bge-m3"),
                                devices=["cuda:0"], use_fp16=True)
        encode(engine, ["预热"])
        model = engine
    return model


@app.get("/ready")
def ready():
    with lock:
        load()
    return {"ready": True}


@app.post("/embed")
def embed(body: Request):
    with lock:
        return encode(load(), body.texts)
