# 使用sse 调大模型实现流式输出
# TODO 加队列 queue
import asyncio
import uuid

from fastapi import FastAPI, Body, Query
from langchain.chat_models import init_chat_model

from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

from atguigu.config.config import LLMConfig

app = FastAPI(
    title="atguigu",
    description="A fast API for machine learning models",
    version="1.0",
)

# 解决跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许跨域 *所有资源
    allow_credentials=True,  # 允许携带信息
    allow_methods=["*"],  # 允许所有方法
    allow_headers=["*"]  # 允许所有头
)

llm = init_chat_model(
    model=LLMConfig.item_model,
    model_provider='openai',
    api_key=LLMConfig.openai_api_key,
    base_url=LLMConfig.openai_base_url
)

session_queue:dict[str,asyncio.Queue]={}

class ParamsPredict(BaseModel):
    query: str = Field(..., description="The input query")

# 后台任务 调用大模型，把分片写入队列
async def llm_task(session_id:str,query:str):
    q = session_queue[session_id]
    message = [{"role": "user", "content": query}]
    async for chunk in llm.astream(message):
        if chunk.content:
            await q.put(chunk.content)
    await q.put(None)

@app.post("/predict")
async def predict(params: ParamsPredict = Body(..., description="The input query")):
    session_id = str(uuid.uuid4())
    q = asyncio.Queue()
    session_queue[session_id] = q
    asyncio.create_task(llm_task(session_id, params.query))
    return {"message": "开始生成","session_id":session_id}

@app.get("/stream")
async def stream(session_id:str=Query(..., description="The input session")):
    if session_id not in session_queue:
        async def empty_gen():
            yield "data: 会话不存在\n\n"
        return StreamingResponse(empty_gen(), media_type="text/event-stream")
    q = session_queue[session_id]

    async def generate():
        while True:
            data = await q.get()
            yield f"data: {data}\n\n"
            if data is None:
                del session_queue[session_id]
                break
    return StreamingResponse(generate(), media_type="text/event-stream")



if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
