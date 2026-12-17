import os
from threading import Lock

import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer

app = FastAPI()
lock = Lock()
model = None


class Request(BaseModel):
    query: str = Field(min_length=1)
    documents: list[str] = Field(min_length=1, max_length=128)
    top_n: int = Field(default=20, ge=1)


class Reranker:
    def __init__(self):
        path = os.getenv("RERANK_PATH", "/data/models/Qwen3-Reranker-0.6B")
        self.tok = AutoTokenizer.from_pretrained(path, padding_side="left")
        self.net = AutoModelForCausalLM.from_pretrained(path, torch_dtype=torch.float16).cuda().eval()
        self.labels = self.tok.convert_tokens_to_ids(["no", "yes"])
        self.prefix = self.tok.encode(
            '<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n',
            add_special_tokens=False)
        self.suffix = self.tok.encode("<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
                                      add_special_tokens=False)

    @torch.inference_mode()
    def scores(self, query, documents):
        scores = []
        for i in range(0, len(documents), 4):
            prompts = [f"<Instruct>: Given a web search query, retrieve relevant passages that answer the query\n<Query>: {query}\n<Document>: {doc}"
                       for doc in documents[i:i+4]]
            ids = self.tok(prompts, add_special_tokens=False, truncation=True,
                           max_length=8192-len(self.prefix)-len(self.suffix))["input_ids"]
            batch = self.tok.pad({"input_ids": [self.prefix+x+self.suffix for x in ids]},
                                 padding=True, return_tensors="pt").to("cuda")
            logits = self.net(**batch, use_cache=False, logits_to_keep=1).logits
            scores.extend(logits[:, -1, self.labels].float().softmax(-1)[:, 1].tolist())
        return scores


def load():
    global model
    if model is None:
        engine = Reranker()
        engine.scores("测试", ["预热"])
        model = engine
    return model


@app.get("/healthy")
async def healthy():
    return {"alive": True}


@app.get("/ready")
def ready():
    with lock:
        load()
    return {"ready": True}


@app.post("/reranker")
def rerank(body: Request):
    with lock:
        scores = load().scores(body.query, body.documents)
    return [{"index": i, "score": scores[i]}
            for i in sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:body.top_n]]
