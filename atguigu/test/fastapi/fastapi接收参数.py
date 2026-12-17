import shutil

from fastapi import FastAPI, Path, Query, Body, Request, UploadFile
from pydantic import BaseModel, Field
from pathlib import Path as FilePath
app = FastAPI(
    title="atguigu",
    description="A fast API for machine learning models",
    version="1.0",
)


@app.get("/")
def test():
    return {'msg': 'ok'}


# 路径参数
@app.get("/testpath/{id}/{name}")  # 装饰器，表示这个函数是一个路由，路由是根目录
def index(id: int = Path(..., description='用户id', gt=0, lt=101),
          name: str = Path(..., description='用户名称')):
    return {"id": id, 'name': name}


# 查询参数
@app.get("/testquery")
def query(
        id: int,
        name: str = Query(..., description='用户名称'),
        age: int = 20):
    return {"id": id, 'name': name, 'age': age}


class User(BaseModel):
    name: str = Field(..., description='用户名称')
    age: int = Field(..., description='用户年龄')


class UserInfo(BaseModel):
    name: str = Field(description='用户名称', default='atguigu', max_length=10)
    gender: int = Field(description='用户性别', default=0, le=1, ge=0)


# 请求体参数
@app.post("/testbody")
def testbody(user: UserInfo = Body(..., description='用户信息')):
    return user


# 接收混合参数
@app.post("/testmix/{user_id}")
def testmix(
        user_id: int = Path(..., description='用户id'),
        age: int = Query(..., description='用户年龄'),
        user: UserInfo = Body(..., description='用户信息')
):
    return {"user_id": user_id, "age": age, "user": user}

# 接收请求头信息
@app.get("/testheader")
def testheader(request: Request):
    token = request.headers.get("token")
    host = request.headers.get("host")
    return {"token": token, "host": host}

# 文件上传
@app.post("/uploadfile")
def upload_file(file: UploadFile):
    file_name = file.filename
    file_path = FilePath(__file__).parent / file_name
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f, length=1024*1024)
    return {"file_name": file_name}



if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
