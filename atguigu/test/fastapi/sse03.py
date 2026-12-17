# 构造不同的事件类型
import asyncio
from asyncio import Queue

from fastapi import FastAPI, Query, BackgroundTasks, Body
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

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

class ParamsEmail(BaseModel):
    query:str=Field(..., description="Query string")
    session_id:str= Field(..., description="Session ID")

queue_dict = {}

async def make_email(session_id: str):
    if session_id not in queue_dict:
        queue_dict[session_id] = Queue()
    q = queue_dict[session_id]
    await q.put({"event":"process","data":"我爱龚俊"})
    await q.put({"event": "process", "data": "我爱pooh"})
    await q.put({"event": "process", "data": "我爱帕维尔"})
    await q.put({"event": "final", "data": "我最爱我自己"})


@app.post("/send_email")
async def send_email(
        background_tasks: BackgroundTasks,
        params_email:ParamsEmail = Body(..., description="Email parameters")):
    query = params_email.query
    session_id =  params_email.session_id
    background_tasks.add_task(make_email, session_id)
    return {'message': '开始发送邮件'}

async def generate_email(session_id):
    while session_id not in queue_dict:
        await asyncio.sleep(1)

    q = queue_dict[session_id]
    try:
        while True:
            data = await q.get()
            await asyncio.sleep(1)
            yield f"event: {data.get('event')}\n"
            yield f"data: {data.get('data')}\n\n"
    except Exception:
        yield f"event: error\n"
        yield f"data: {Exception}\n\n"


@app.get("/sse03")
async def sse03(session_id: str=Query(..., description="Session ID")):
    return StreamingResponse(generate_email(session_id), media_type="text/event-stream")


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
