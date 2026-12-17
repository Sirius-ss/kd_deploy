# atguigu/import_process/nodes/node_pdf_to_md.py
import time
from pathlib import Path
from shutil import rmtree
from zipfile import ZipFile

from atguigu.config.config import MineruConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodePDFToMD(NodeBase):
    """
    PDF 转 Markdown 节点：PDF结构化解析
    """

    name = "node_pdf_to_md"

    def process(self, state: ImportGraphState):

        # 确定pdf_path是否存在 防御性编程
        pdf_path = state.get('pdf_path','')
        pdf_path_obj = Path(pdf_path)
        if not pdf_path:
            logger.error(f"{pdf_path}文件地址为空")
            raise ValueError(f"{pdf_path}文件地址为空")

        if not pdf_path_obj.exists():
            logger.error(f"{pdf_path}文件不存在")
            raise ValueError(f"{pdf_path}文件不存在")

        # 确定local_dir是否存在 防御性编程
        local_dir = state.get('local_dir','')
        local_dir_obj = Path(local_dir)

        if not local_dir:
            logger.error(f"{local_dir}本地输出目录未设置")
            raise ValueError(f"{local_dir}本地输出目录未设置")

        if not local_dir_obj.exists():
            local_dir_obj.mkdir(parents=True, exist_ok=True)  # parents=True 递归创建，exist_ok=True 如果目录存在不报错
            logger.info(f"{local_dir}本地输出目录不存在，已自动创建目录")




        # 上传pdf到mineru 获取batch_id,代码从官网复制修改
        import requests
        token = MineruConfig.mineru_token
        url = "https://mineru.net/api/v4/file-urls/batch"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }
        data = {
            "files": [
                {"name": f"{pdf_path_obj.name}", "data_id": "abcd"}
            ],
            "model_version": "vlm" # 模型类型为视觉模型
        }
        file_path = [f"{pdf_path}"]

        # 发请求上传文件
        response = requests.post(url, headers=header, json=data)
        # 1 请求成功还是失败 状态码 2 请求成功后判断数据返回是否成功 3 数据返回成功判断数据拿得对不对 三层判断
        if response.status_code != 200:
            logger.error(f'请求失败，请求状态码为：{response.status_code}')
            raise Exception(f'请求失败，请求状态码为：{response.status_code}')

        result = response.json() # 原始返回 反序列化 为python字典
        if result["code"] != 0:
            logger.error(f'获取数据失败：{result["msg"]}')
            raise Exception(f'获取数据失败：{result["msg"]}')

        batch_id = result["data"]["batch_id"]
        urls = result["data"]["file_urls"]
        for i in range(0, len(urls)):
            with open(file_path[i], 'rb') as f:
                res_upload = requests.put(urls[i], data=f)
                if res_upload.status_code == 200:
                    logger.info(f"{urls[i]}上传成功")
                else:
                    logger.error(f"{urls[i]}上传失败")
                    raise Exception(f"{urls[i]}上传失败")

        print(batch_id)

        # 使用batch_id轮询mineru服务器获取md压缩包的的url地址
        import requests
        token = MineruConfig.mineru_token
        batch_id = batch_id
        url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }

        total_time = 0
        start_time = time.time()
        max_time = 120
        while True:
            try:
                start_time = time.time()
                res = requests.get(url, headers=header)
                if res.status_code != 200:
                    logger.error(f'轮询请求失败,状态码为：{res.status_code}')
                    raise Exception(f'轮询请求失败，状态码为：{res.status_code}')

                result = res.json()
                if result['code'] != 0:
                    logger.error(f'轮询获取数据失败')
                    raise Exception(f'轮询获取数据失败')

                data = result['data']
                if data['extract_result'][0].get('state') != 'done':
                    logger.info(f'轮询获取数据中...')
                    raise Exception(f'轮询获取数据中...')

                url = data['extract_result'][0].get('full_zip_url')
                print(url)
                break
            except Exception as e:
                logger.error(f'{e}')
                end_time = time.time()
                total_time += (end_time - start_time) # TODO 在哪个节点记录end_time和total_time
                if total_time > max_time:     # TODO：是在这里跳出吗
                    logger.error(f'轮询请求超时')
                    raise Exception(f'轮询请求超时')
                continue

        # 根据url下载压缩包保存到本地
        import requests
        res = requests.get(url)
        if res.status_code !=200:
            logger.error(f'下载压缩包失败{res.status_code}')
            raise Exception(f'下载压缩包失败{res.status_code}')
        # 把下载到的content保存在本地文件
        # C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册
        zip_file_path = local_dir_obj / f'{pdf_path_obj.stem}.zip'
        with open(zip_file_path, 'wb') as f:
            f.write(res.content)

        # 创建解压后文件存放地址，且做判断该文件存在则删除
        unzip_file_path_obj = local_dir_obj / f'{pdf_path_obj.stem}'
        if unzip_file_path_obj.exists():
            rmtree(unzip_file_path_obj)
        unzip_file_path_obj.mkdir(parents=True, exist_ok=True)
        # 开始解压
        with ZipFile(zip_file_path, 'r') as f:
            f.extractall(unzip_file_path_obj)
        # 开始修改名字
        origin_md_path_obj = unzip_file_path_obj / 'full.md'
        # 修改名字，但只是在内存当中修改了，没有落盘，返回的是path对象
        new_md_path_obj  = origin_md_path_obj.with_name(f'{pdf_path_obj.stem}.md')
        # 真正的修改文件并落盘
        origin_md_path_obj.rename(new_md_path_obj)

        # 拿md的content
        with open(new_md_path_obj,'r',encoding='utf-8') as f:
            md_content = f.read()


        return {
            'md_path':str(new_md_path_obj),
            'md_content':md_content
        }



if __name__ == '__main__': # __main__ 有两个值 __main__ 和 包名.文件名,
    init_state= {'pdf_path':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\input\hak180产品安全手册.pdf',
                 'local_dir':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output'}

    # init_state= {'pdf_path':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\input\万用表RS-12的使用.pdf',
    #              'local_dir':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output'}
    node = NodePDFToMD()
    res = node(init_state)
    logger.info(json_format(res))