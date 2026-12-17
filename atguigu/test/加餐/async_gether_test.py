# 协程 单协程任务 多协程任务

def get_url(url):
    import requests
    return requests.get(url)


# 单协程任务
async def get_url(url):
    import requests
    res = requests.get(url)
    return res.status_code


async def main_task(urls):
    tasks = [asyncio.create_task(get_url(url)) for url in urls]
    result_list = await asyncio.gather(*tasks) # 并发执行所有的并发任务 高效率返回返回每个协程任务执行代码的返回值组成的列表
    return result_list

if __name__ == '__main__':
    url = 'https://www.baidu.com'
    urls = [
        'https://www.baidu.com',
        'https://www.toutiao.com',
        'https://www.163.com',
        'https://www.sohu.com'
    ]
    # print(get_url(url).status_code)

    import asyncio

    # # 单协程任务
    # res = asyncio.run(get_url(url))
    # print(res)

    # 多协程任务
    print(asyncio.run(main_task(urls)))