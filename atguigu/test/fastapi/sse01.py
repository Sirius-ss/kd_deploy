# 客户端发ajax请求 携带session_id请求后端发邮件，服务端回复收到 开始制造邮件
# 服务端开始执行backgroundtask当中制造邮件函数，造的邮件全部放到队列中
# 客户端想直接拿到造的邮件内容，造一个拿一个实现流式输出 那么客户端就需要去发送订阅sse请求
# 服务端需要写sse回复接口，流式返回，流式返回就是把一个生成器对象返回
#    生成器函数当中就是从queue_dict当中获取自己的session_id的队列，从队列中一个个的yield数据
# 注意每个session_id对应自己的邮件队列
#TODO post 请求和异步队列

import asyncio
import time

from fastapi import FastAPI, Query, BackgroundTasks
from starlette.middleware.cors import CORSMiddleware
from queue import Queue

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

# 队列字典
queue_dict = {}


async def make_email(session_id: str):
    print('后台任务开始执行')
    if session_id not in queue_dict:
        queue_dict[session_id] = Queue()  # 实例化一个队列对象
    q = queue_dict[session_id]
    # 给队列中添加邮件
    q.put("我爱龚俊1")
    q.put("我爱龚俊2")
    q.put("我爱龚俊3")
    q.put("我爱龚俊4")
    q.put("我爱龚俊5")
    q.put(None)
    print('后台任务执行完毕')


@app.get("/send_email")
async def send_email(
        background_tasks: BackgroundTasks,
        session_id: str = Query(..., description="Session ID")):
    background_tasks.add_task(make_email, session_id)
    return {'message': '开始制造邮件'}


# 处理sse流式返回
@app.get("/sse01")
async def sse01(session_id: str = Query(..., description="Session ID")):
    async def generate_email():  # 下面需要返回生成器对象 所以就必须有生成器函数 函数可以定义在这个函数内这样是闭包 不然就是定义在外面 是函数嵌套
        # 获取对应的队列，通过yield一个一个返回队列中的邮件数据
        # 得先判断队列是否存在 没有睡一秒
        while queue_dict.get(session_id) is None:
            await asyncio.sleep(1)

        q = queue_dict[session_id]
        while True:
            data = q.get()
            if data is None:
                break
            yield f"data: {data}\n\n"  # sse推送数据语法，不能随便修改
            await asyncio.sleep(1)

    return StreamingResponse(generate_email(), media_type="text/event-stream")  # 返回的是生成器对象


if __name__ == '__main__':
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",  # 代表谁可以访问我 0.0.0.0谁都可以访问
        port=8000,  # 端口号
    )
