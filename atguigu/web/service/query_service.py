import json
import uuid

import uvicorn
from pathlib import Path as FilePath
from fastapi.responses import FileResponse
from fastapi import FastAPI, Path, Body, BackgroundTasks
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

from atguigu.query_process.main_graph import QueryMainGraphRunner
from atguigu.tool.mongo_tool import get_recent_messages, clear_history
from atguigu.tool.task_utils import update_task_status, TASK_STATUS_PROCESSING, get_queue, put_data, get_task_info, \
    TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, get_data

# 1. 创建应用
app = FastAPI(
    title="掌柜智库-导入API",
    description="此文档是掌柜智库导入流程的API接口说明"
)

# 2. 跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许的源
    allow_credentials=True,  # 允许携带cookie
    allow_methods=["*"],  # 允许的请求方法
    allow_headers=["*"],  # 允许的请求头
)


class BodyParams(BaseModel):
    session_id: str = Field(..., description="会话ID")
    query: str = Field(..., description="查询问题")


# 健康检测 看前后端是否连通
@app.get("/", include_in_schema=False)
@app.get("/chat.html", include_in_schema=False)
def chat_page():
    return FileResponse(FilePath(__file__).resolve().parents[1] / "page" / "chat.html")


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# 获取历史对话
@app.get("/history/{session_id}")
def history(session_id: str = Path(..., description="会话ID")):
    history_list = get_recent_messages(session_id)
    history_list = [{
        **item,
        "_id": str(item.get("_id"))  # 覆盖
    } for item in history_list]
    history_list.sort(key=lambda x: x.get("ts"))
    return {"items": history_list}


# 点击按钮 清空历史对话
@app.delete("/history/{session_id}")
def delete_history(session_id: str = Path(..., description="会话ID")):
    clear_history(session_id)
    return {"message": "ok"}


def run_main_graph(task_id, query, session_id):
    init_state = {
        "task_id": task_id,
        "original_query": query,
        "session_id": session_id
    }

    try:
        # 全局实时状态修改的位置
        # 前面我们使用轮询的时候只需要改变状态 前端会自己轮询
        # 现在我们使用sse 需要手动推送状态数据到队列
        update_task_status(task_id, TASK_STATUS_PROCESSING)
        put_data(task_id, 'progress', get_task_info(task_id))
        #
        QueryMainGraphRunner.create_and_run(init_state)

        update_task_status(task_id, TASK_STATUS_COMPLETED)
        put_data(task_id, 'progress', get_task_info(task_id))

    except:
        update_task_status(task_id, TASK_STATUS_FAILED)
        put_data(task_id, 'error', get_task_info(task_id))
        raise


@app.post("/query")
def query(
        background_tasks: BackgroundTasks,
        body_params: BodyParams = Body(..., description="请求体参数")):
    query = body_params.query
    session_id = body_params.session_id

    task_id = str(uuid.uuid4())
    # 准备队列
    get_queue(task_id)
    # 后台任务
    background_tasks.add_task(run_main_graph, task_id, query, session_id)

    return {"task_id": task_id}

# sse使用流式响应推送数据
@app.get("/stream/{task_id}")
def stream(task_id: str = Path(..., description="任务ID")):

    def generate_data():
        while True:
            item = get_data(task_id)
            yield f"event: {item.get("event")}\n"
            yield f"data: {json.dumps(item.get("data"), ensure_ascii=False)}\n\n"

    return StreamingResponse(generate_data(), media_type="text/event-stream")


# 7. 启动项目
if __name__ == '__main__':
    uvicorn.run("query_service:app", host="0.0.0.0", port=8001,reload=True)

