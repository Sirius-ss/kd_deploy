# atguigu/import_process/nodes/node_document_split.py
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeDocumentSplit(NodeBase):
    """
    文档切分节点：智能文档切片
    """

    name = "node_document_split"

    def process(self, state: ImportGraphState):

        file_title, md_content, md_path_obj = self.get_md_content(state)

        md_trunk_list = self.get_final_section_list(file_title, md_content)

        chunks = self.get_final_trunk_list(file_title, md_path_obj, md_trunk_list)

        return {
            "chunks": chunks
        }

    def get_final_trunk_list(self, file_title, md_path_obj, md_trunk_list):
        # 细切
        chunks = []
        max_len = 300
        spliter = RecursiveCharacterTextSplitter(
            separators=["\n\n", "\n", "。", "！", "？", "；", "!", "?", ";", " "],
            chunk_size=max_len,
            chunk_overlap=50
        )
        for md_trunk in md_trunk_list:
            content = md_trunk["content"]
            title = md_trunk["title"]
            real_content = content[len(title) + 2:] if content.startswith('#') else content
            if len(real_content) <= max_len:
                chunks.append({
                    **md_trunk,
                    'part': 0
                })
                continue

            if '<table' in real_content:
                chunks.append({
                    **md_trunk,
                    'part': 0
                })
                continue

            for idx, section in enumerate(spliter.split_text(real_content), start=1):
                chunks.append({
                    'title': str(title),
                    'file_title': str(file_title),
                    'content': title + '\n\n' + section,
                    'part': idx
                })
        # print(json_format(chunks))
        # 保存给下一个节点用
        # md_json_path = md_path_obj.parent / 'md_chunks.json'
        # with open(md_json_path, 'w', encoding='utf-8') as f:
        #     f.write(json_format(chunks))
        return chunks

    def get_final_section_list(self, file_title, md_content):
        # 粗切
        md_content_list = md_content.split('\n')
        code_pattern = r'^(`{3,}|~{3,})'
        title_pattern = r'^\s*#{1,6}\s+.+'  # TODO 确认 .一个或多个 * 0个或多个 ? 0个或一个?
        code_flag = False
        mark = None
        start = 0
        md_trunk_list = []
        for index, md_content_item in enumerate(md_content_list):
            md_content_item = md_content_item.strip()
            code_match = re.match(code_pattern, md_content_item)
            if code_match:
                if not code_flag:
                    code_flag = True
                    mark = code_match.group(1)
                elif code_flag and mark in code_match.group(1):
                    code_flag = False
                    mark = None

            title_match = re.match(title_pattern, md_content_item)
            if code_flag is False and title_match:
                section_list = md_content_list[start:index]
                section_content = '\n'.join(section_list)
                title = section_list[0] if section_list[0].strip()[0] == '#' else '无标题'
                md_trunk_list.append({
                    "title": title,
                    "content": section_content,
                    'file_title': file_title
                })
                start = index
        md_trunk_list.append({
            "title": md_content_list[start],
            "content": '\n'.join(md_content_list[start:]),
            'file_title': file_title
        })
        # print(json_format(md_trunk_list))
        return md_trunk_list

    def get_md_content(self, state):
        # 防御性编程 拿到内容
        md_path = state.get("md_path")
        md_path_obj = Path(md_path)
        file_title = state.get("file_title")
        if not md_path:
            logger.error("md_path is None")
            raise ValueError("md_path is None")
        if not md_path_obj.exists():
            logger.error("md_path not exists")
            raise ValueError("md_path not exists")
        if not file_title:
            logger.error("file_title is None")
            raise ValueError("file_title is None")
        with open(md_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        md_content = md_content.replace('\r\n', '\n').replace('\r', '\n')
        return file_title, md_content, md_path_obj


if __name__ == '__main__':
    node = NodeDocumentSplit()
    init_state = {
        "md_path":r"C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\hak180产品安全手册_new.md",
        "file_title":"hak180产品安全手册"
    }
    result = node(init_state)
    logger.info(json_format(result))