# atguigu\web\service\import_service
# TODO　明天来全局调一遍done　然后再逻辑看一遍done　代码敲一遍done　import.html import_service.py task_utils.py
# TODO 然后想一下如何一个接口 异步实现导入和显示功能
    # 上传文件是post请求  实时显示进度用 轮询、sse? 不能用sse sse只能get请求 异步？
    # 前端需要一起修改吗？ 肯定一样接口都二合一了
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi.responses import FileResponse
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, Path as fastapi_Path
from starlette.middleware.cors import CORSMiddleware

from atguigu.config.config import MinioConfig
from atguigu.import_process.main_graph import MainGraphRunner
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.minio_client_tool import get_minio_client
from atguigu.tool.task_utils import get_task_info, update_task_status, TASK_STATUS_PROCESSING, TASK_STATUS_COMPLETED, \
    TASK_STATUS_FAILED, add_running_task, add_done_task, add_node_duration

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


def run_main_graph(task_id, local_dir, local_file_path):
    init_state = {
        "task_id": task_id,
        "local_dir": local_dir,
        "local_file_path": local_file_path
    }
    # 在这里修改全局状态
    try:
        update_task_status(task_id, TASK_STATUS_PROCESSING)  # 设置全局状态为处理中
        res = MainGraphRunner.create_and_run(state=init_state)
        logger.info(res)
        update_task_status(task_id, TASK_STATUS_COMPLETED)  # 设置全局状态为完成
    except Exception as e:
        update_task_status(task_id, TASK_STATUS_FAILED)  # 设置全局状态为失败
        raise e


@app.get("/", include_in_schema=False)
@app.get("/import.html", include_in_schema=False)
def import_page():
    return FileResponse(Path(__file__).resolve().parents[1] / "page" / "import.html")


@app.post("/upload")
def upload_file(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(..., description="上传文件")):
    task_id = str(uuid.uuid4())
    # 把上传文件也当成一个节点对待 传递运行状态与执行时间
    add_running_task(task_id, "upload_file")
    start_time = time.time()

    local_dir = r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output'
    local_dir_obj = Path(local_dir)
    local_dir_obj.mkdir(parents=True, exist_ok=True)
    local_file_path = local_dir_obj.parent / 'input' / file.filename
    print(local_file_path)
    with open(local_file_path, "wb") as f:
        shutil.copyfileobj(file.file, f, 1024 * 1024)
    minio_client = get_minio_client()
    minio_client.fput_object(
        bucket_name=MinioConfig.minio_bucket_name,
        object_name=f"pdf_file/{datetime.now().strftime('%Y%m%d')}/{file.filename}",
        file_path=local_file_path
    )

    add_done_task(task_id, "upload_file")
    end_time = time.time()
    add_node_duration(task_id, "upload_file", end_time - start_time)

    background_tasks.add_task(run_main_graph, task_id, local_dir, local_file_path)
    return {"task_id": task_id}


@app.get("/status/{task_id}")
def get_status(task_id: str = fastapi_Path(..., description="任务ID")):
    return get_task_info(task_id)


# 7. 启动项目
if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8000)
