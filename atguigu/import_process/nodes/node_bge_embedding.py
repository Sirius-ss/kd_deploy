# atguigu/import_process/nodes/node_bge_embedding.py
# TODO : chunk 如何保证唯一，当同一个文件多次切片时 多个chunk入库如何去重
# 若有重复chunk 在检索的时候可能就会有多个相同答案进入top k 抢占前k名额 召回上下文大量重复
# 冗余信息挤占有限上下文窗口 给到大模型 导致 答案啰嗦 信息密度低
# 解决方案：
# 事前预防（对chunk做MD5，如果检测到该chunk已经入库了 就不再插入）
# 事后去重（召回之后MD5去重过滤 近似去重  限流：召回时对单文本数量做限制）
import json

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bge_m3_tool import get_bge_m3_embedding
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeBGEEmbedding(NodeBase):
    """
    混合向量化节点：使用 BGE-M3 模型将文本转换为向量
    """

    name = "node_bge_embedding"

    def process(self, state: ImportGraphState):
        # 上一个步骤做了item主题识别的向量化和向量数据入库 这个节点需要把chunk数据向量话
        # 向量化数据入库为字典 包括包括标量和向量数据的字典 这是下一个节点的事情
        # 那么这里我们需要做的就是先构造出list[str]的数据给到embedding工具得到向量数据 并把这个数据回填到chunks中
        # 这里有一个很重要的的操作是批处理 本身BGEM3EmbeddingFunction有批处理 这里我们自己写批处理来掌握方法
        chunks = state.get('chunks')
        if not chunks:
            logger.error(f'没有获得chunks')
            raise ValueError('没有获得chunks')

        # print(chunks,type(chunks)) # list[dict] 想要的类型是 list[str]

        for i in range(0,len(chunks),3):
            chunk_list = chunks[i:i+3]
            chunk_content_list=[f"{item.get('title')}-{item.get('content')}" for item in chunk_list]
            chunk_embedding = get_bge_m3_embedding(chunk_content_list)
            for idx,chunk in enumerate(chunk_list):
                chunk['dense_vector'] = chunk_embedding.get('dense')[idx]
                chunk['sparse_vector'] = chunk_embedding.get('sparse')[idx]

        # with open(r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\embedding_chunks.json','w',encoding='utf-8') as f:
        #     f.write(json_format(chunks))

        logger.info('向量化完成')

        return {
            'chunks': chunks,
        }

if __name__ == '__main__':
    node = NodeBGEEmbedding()
    with open(r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\item_chunks.json','r',encoding='utf-8') as f:
        chunks = f.read()
    init_state = {
        'chunks': json.loads(chunks)
    }
    res = node(init_state)
    logger.info(json_format(res))