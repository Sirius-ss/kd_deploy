# atguigu/import_process/nodes/node_entry.py
from pathlib import Path

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class NodeEntry(NodeBase):
    """
    入口节点：任务分发
    """

    name = "node_entry"

    def process(self, state: ImportGraphState):
        local_file_path = state.get('local_file_path','')
        local_file_path_obj = Path(local_file_path)
        suffix = local_file_path_obj.suffix
        file_title = local_file_path_obj.stem
        # print(suffix)  '.pdf'
        # print(local_file_path_obj,type(local_file_path_obj)) <class 'pathlib.WindowsPath'>
        # 判断文件路径是否为空
        if not local_file_path: # 空字符串也是空
            logger.info('文件路径不能为空，请检查')
            raise ValueError('文件路径不能为空，请检查')
        # 判断文件是否存在
        if not local_file_path_obj.exists():
            logger.info('文件不存在，请检查')
            raise ValueError('文件不存在，请检查')

        if suffix.lower() == '.pdf':
            return {
                'is_pdf_read_enabled':True,
                'file_title':file_title,
                'pdf_path':local_file_path
            }
        elif suffix.lower() == '.md':
            return {
                'is_md_read_enabled': True,
                'file_title': file_title,
                'md_path': local_file_path
            }
        else:
            logger.error('不支持文件类型')
            raise ValueError('不支持文件类型')

if __name__ == '__main__':
    node = NodeEntry()
    result = node({'local_file_path':r'C:\Users\Win10_wss\Desktop\学习通下载\刘渊老师\掌柜智库01\资料\05-设备手册汇总\doc\hak180产品安全手册.pdf'})
    logger.info(result)