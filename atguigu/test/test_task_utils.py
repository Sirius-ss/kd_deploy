import json
import time
import uuid

import uvicorn
from fastapi import FastAPI, Query, Body, BackgroundTasks, Path
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

from atguigu.query_process.main_graph import QueryMainGraphRunner
from atguigu.tool.mongo_tool import get_recent_messages, clear_history
from atguigu.tool.task_utils import add_running_task, update_task_status, TASK_STATUS_PROCESSING, get_task_info, \
    TASK_STATUS_COMPLETED, TASK_STATUS_FAILED

app = FastAPI(
    title='Test Task Utils',
    description='This is a test task utils',
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许的源
    allow_credentials=True,  # 允许携带cookie
    allow_methods=["*"],  # 允许的请求方法
    allow_headers=["*"],  # 允许的请求头
)


@app.get("/health")
def health_check():
    return {"msg": "ok"}


@app.get("/history/{session_id}")
def get_history(session_id: str = Path(..., description='task_id')):
    history_list = get_recent_messages(session_id)
    history_list = [
        {
            **item,
            "_id": str(item.get("_id"))
        }
        for item in history_list]
    return {"items":"history_list"}


@app.delete("/history/{session_id")
def delete_history(session_id: str = Path(..., description='task_id')):
    clear_history(session_id)
    return {"message": 'ok'}


class BodyParams(BaseModel):
    query: str = Field(..., description="查询问题")
    session_id: str = Field(..., description="会话id")


def run_main_graph(task_id, session_id, query):
    init_state = {
        "task_id":task_id,
        "session_id":session_id,
        "query":query
    }

    try:
        update_task_status(task_id,TASK_STATUS_PROCESSING)
        add_data(task_id,'progress',get_task_info(task_id))

        res = QueryMainGraphRunner.run(init_state)

        update_task_status(task_id, TASK_STATUS_COMPLETED)
        add_data(task_id, 'progress', get_task_info(task_id))
    except:
        update_task_status(task_id, TASK_STATUS_FD)
        add_data(task_id, 'error', get_task_info(task_id))
        raise


@app.post("/query")
def query(
        background_tasks: BackgroundTasks,
        body_params: BodyParams = Body(..., description='body')):
    query = body_params.query
    session_id = body_params.session_id

    task_id = str(uuid.uuid4())

    get_queue(task_id)

    background_tasks.add_task(run_main_graph, task_id, session_id, query)
    return {"task_id": task_id}


query_dict = {}


def get_queue(task_id):
    if task_id not in query_dict:
        query_dict[task_id] = Query()
    return query_dict[task_id]


def add_data(task_id, event, data):
    while task_id not in query_dict:
        time.sleep(1)

    q = query_dict[task_id]
    q.put({
        "event": event,
        "data": data
    })


def get_data(task_id):
    while task_id not in query_dict:
        time.sleep(1)
    q = query_dict[task_id]
    return q.get()


@app.get("/stream/{task_id}")
def stream(task_id:str = Path(...,description="task_id")):
    def generate_stram():
        while True:
            item = get_data(task_id)
            yield f"event: {item.get("event")}\n"
            yield f"data: {json.dumps(item.get("data"),ensure_ascii=False)}\n\n"

    return StreamingResponse(generate_stram(),media_type="text/event-stream")


if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", post=8001)
