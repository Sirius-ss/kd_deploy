import shutil

from fastapi import FastAPI, Path, Query, Body, Request, UploadFile
from pydantic import BaseModel, Field
from pathlib import Path as FilePath

from starlette.responses import FileResponse

app = FastAPI(
    title="atguigu",
    description="A fast API for machine learning models",
    version="1.0",
)

from fastapi.responses import JSONResponse

@app.get("/api/user")
async def get_user():
    # 等价于直接 return {"name": "张三", "age": 20}（FastAPI 自动转 JSONResponse）
    return JSONResponse(
        content={"name": "张三", "age": 20},
        status_code=200,  # 可选，默认 200
        headers={"X-Custom-Header": "custom-value"}  # 可选，自定义响应头
    )


@app.get("/download")
async def download():
    return FileResponse(r"C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\test\fastapi\116ccca4-535e-4202-acd1-be88a76d98db.png",
                        media_type="image/png",
                        # headers={
                        #     "Content-Disposition": "attachment; filename=mylove03.png"
                        # }
                        )


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
