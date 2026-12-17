# atguigu/import_process/nodes/node_md_img.py
import base64
import datetime
import os
import re
import time
from collections import deque
from pathlib import Path

from langchain.chat_models import init_chat_model
from minio.deleteobjects import DeleteObject
from openai import api_key, base_url

from atguigu.config.config import LLMConfig, MinioConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.minio_client_tool import get_minio_client


class NodeMDImg(NodeBase):
    """
    MarkDown图片处理节点：多模态图片理解
    """

    name = "node_md_img"

    def process(self, state: ImportGraphState):
        # 当前已经获得md的路径 找到image文件夹，判断文件夹是否存在 是否为空 不存在或为空都直接返回 防御性编程
        # 否则遍历文件夹中的图片（需识别是否是图片 continue），用正则的方法去md原文中找到图片所在的位置
        # 找到位置即可定位上下文，返回图片名称、path、上、下文 暂存起来
        # 遍历图片信息，给到大模型让大模型生成摘要。这里需要注意频限问题
        # 令牌桶 deque 设置30个，上来先无脑清一波，然后判断是否有空 ，有空则插入time.time 开始调用大模型 无空则计算需要睡眠多少时间 睡眠后清理queuq 之后塞入time.time调大模型
        # 调用大模型时 message模板需要上传图片url，此时还没有minio，使用base64活得图片url给到大模型。拿到返回的摘要并暂存
        # 上传本地image给minio 获得url暂存 此处需要注意做幂等性判断 先删后上传
        # 得到url之后把url和summary通过正则表达式替换md中的内容
        md_path, md_path_obj = self.check_md_path(state)

        img_path = md_path_obj.parent / 'images'
        img_path_obj = Path(img_path)

        with open(md_path_obj, 'r', encoding='utf-8') as f:
            md_content = f.read()
        if not img_path_obj.exists():
            logger.info(f"图片文件夹不存在")
            return {
                'md_path': md_path,
                'md_content': md_content
            }
        # 获取图片文件夹中的所有图片list
        images_list = os.listdir(img_path_obj)
        if not images_list:
            logger.info(f"图片文件夹为空")
            return {
                'md_path': md_path,
                'md_content': md_content
            }

        images_info_list = self.get_image_with_context_list(images_list, img_path_obj, md_content)

        image_with_summary_list = self.get_image_with_summary_list(images_info_list)

        image_with_summary_url_list = self.upload_image(image_with_summary_list, md_path_obj)

        md_content, new_md_path_obj = self.replace_summary_and_url(image_with_summary_url_list, md_content, md_path_obj)

        return {
            'md_path': str(new_md_path_obj),
            'md_content': md_content
        }

    def replace_summary_and_url(self, image_with_summary_url_list, md_content, md_path_obj):
        # 开始替换
        for image_with_summary_url in image_with_summary_url_list:
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_with_summary_url["image_name"]) + r"\)")
            md_content = pattern.sub(
                lambda _: f"![{image_with_summary_url.get('summary')}]({image_with_summary_url.get('image_url')})",
                md_content)
        # 备份md文件给下一个环节使用
        new_md_path_obj = md_path_obj.parent / f'{md_path_obj.stem}_new.md'
        with open(new_md_path_obj, 'w', encoding='utf-8') as f:
            f.write(md_content)
        return md_content, new_md_path_obj

    def upload_image(self, image_with_summary_list, md_path_obj):
        # 幂等性判断
        logger.info(f"开始进行幂等性判断")
        minio_client = get_minio_client()
        bucket_name = MinioConfig.minio_bucket_name
        upload_dir = MinioConfig.minio_img_dir + '/' + f'{datetime.datetime.now().strftime(
            "%Y%m%d")}' + '/' + f'{md_path_obj.stem}'
        # print(upload_dir)
        # 获取老图片生成器对象
        old_object_list = minio_client.list_objects(
            bucket_name=bucket_name,
            prefix=upload_dir,
            recursive=True
        )
        delete_object_list = [DeleteObject(delete_object.object_name) for delete_object in old_object_list]
        # 真正删除老图片
        errors = minio_client.remove_objects(bucket_name, delete_object_list)
        for error in errors:  # 上一步返回的是生成器 需要遍历才会去删除
            pass
        # 开始上传
        image_with_summary_url_list = []
        for image_with_summary in image_with_summary_list:
            minio_client.fput_object(
                bucket_name=bucket_name,
                object_name=upload_dir + '/' + image_with_summary.get('image_name'),
                file_path=image_with_summary.get('image_path')
            )
            logger.info(f"{image_with_summary.get('image_name')}图片上传完成")
            # 拼接url
            image_url = f'http://{MinioConfig.minio_endpoint}/{bucket_name}/{upload_dir}/{image_with_summary.get('image_name')}'
            # print(image_url)
            image_with_summary_url_list.append({
                **image_with_summary,
                'image_url': image_url}
            )
        # print(json_format(image_with_summary_url_list))
        return image_with_summary_url_list

    def get_image_with_summary_list(self, images_info_list):
        q = deque(maxlen=30)  # 定义双端队列 并且定义在for外边 只定义一次多次调用
        llm = init_chat_model(
            model=LLMConfig.vl_model,
            model_provider='openai',
            temperature=LLMConfig.llm_default_temperature,
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_base_url
        )
        image_with_summary_list = []
        for image_info in images_info_list:
            current_time = time.time()
            while q and current_time - q[0] >= 60:  # 上来先暴力清理一波，腾出位置
                q.popleft()

            if len(q) >= q.maxlen:
                sleep_time = 60 - (current_time - q[0])
                time.sleep(sleep_time)
                while q and current_time - q[0] >= 60:  # 再清一波留位置
                    q.popleft()
                current_time = time.time()

            q.append(current_time)

            # 构建图片base64编码 得到url 给大模型使用
            with open(image_info.get('image_path'), 'rb') as f:
                bate_image = f.read()
                b64_str = 'data:image/jpeg;base64,' + base64.b64encode(bate_image).decode('utf-8')

            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": b64_str
                            },
                        },
                        {"type": "text", "text": f"""这是一张图片，图片上文部分为"{image_info.get("pre_text")}"，
                                下文部分为"{image_info.get("post_text")}"，请用中文简要总结这张图片的摘要,字数在50字以内。"""},
                    ],
                }
            ]
            res = llm.invoke(messages)
            image_with_summary_list.append({
                'image_name': str(image_info.get('image_name')),
                'image_path': str(image_info.get('image_path')),
                'summary': res.content
            })
        return image_with_summary_list

    def get_image_with_context_list(self, images_list, img_path_obj, md_content):
        valid_image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        images_info_list = []
        for image in images_list:
            if Path(image).suffix.lower() not in valid_image_extensions:
                logger.info(f'{image} 不是有效图片，已跳过')
                continue

            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image) + r"\)")
            match = pattern.search(md_content)
            if not match:
                logger.info(f'{image} 不在md内容中，已跳过')
                continue
            # print(match,type(match)) # <class 're.Match'>
            start_index, end_index = match.span()
            pre_text = md_content[max(start_index - 288, 0):start_index]
            post_text = md_content[end_index:min(end_index + 288, len(md_content))]
            images_info_list.append({
                'image_name': image,
                'image_path': img_path_obj / image,
                'pre_text': pre_text,
                'post_text': post_text
            })
        return images_info_list

    def check_md_path(self, state):
        md_path = state.get('md_path')
        md_path_obj = Path(md_path)
        if not md_path:
            logger.info(f"md路径为空")
            raise Exception("md路径为空")
        if not md_path_obj.exists():
            logger.info(f"md文件不存在")
            raise Exception("md文件不存在")
        return md_path, md_path_obj


if __name__ == '__main__':
    node = NodeMDImg()
    init_state = {
        'md_path': r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\hak180产品安全手册.md'
    }
    res = node(init_state)
    logger.info(json_format(res))

