# post请求+异步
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

queue_dict = {}

async def make_email(session_id):
    if session_id not in queue_dict:
        queue_dict[session_id] = Queue()
    q = queue_dict[session_id]
    # print("开始")
    await q.put("我爱龚俊1")
    await q.put("我爱龚俊2")
    await q.put("我爱龚俊3")
    await q.put("我爱龚俊4")
    await q.put("我爱龚俊5")
    await q.put(None)
    # print("结束")


class ParamsEmail(BaseModel):
    query: str = Field(..., description="The query of the email"),
    session_id: str = Field(..., description="The session id of the email")


@app.post("/send_email")
async def send_email(
        background_tasks: BackgroundTasks,
        body_params: ParamsEmail = Body(..., description="The email parameters")):
    query = body_params.query
    session_id = body_params.session_id
    background_tasks.add_task(make_email, session_id)
    # print(f"Query: {query}, Session ID: {session_id}")
    return {"message": "开始发送邮件"}

async def generate_email(session_id):
    while session_id not in queue_dict:
        await asyncio.sleep(1)

    q = queue_dict[session_id]

    while True:
        data = await q.get()
        if data is None:
            break
        yield f"data: {data}\n\n"
        await asyncio.sleep(1)

@app.get("/sse02")
async def sse02(session_id :str=Query(...,description="The session id of the email")):

    return StreamingResponse(generate_email(session_id),media_type="text/event-stream")


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
