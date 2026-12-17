# atguigu/query_process/nodes/node_rrf.py

from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeRrf(NodeBase):
    """
    节点功能：Reciprocal Rank Fusion
    将多路召回的结果（向量、HyDE、Web）进行加权融合排序。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_rrf"

    def process(self, state: QueryGraphState):
        embedding_chunks = state.get('embedding_chunks')
        hyde_embedding_chunks = state.get('hyde_embedding_chunks')

        weight_embedding_chunks = [
            (embedding_chunks, 1),
            (hyde_embedding_chunks, 1)
        ]
        k = 60
        # 以chunk_id为键 chunk为值 算出的分数也放到chunk中
        rrf_dict = {}
        for chunks, weight in weight_embedding_chunks:
            for idx, chunk in enumerate(chunks, start=1):
                # 准备一个容器 rrf_dict
                # 如果无重复 直接放入容器
                # 如果有重复 需要将分数相加之后放入容器
                chunk_id = chunk.get('id')
                score = weight / (k + idx)
                if chunk_id in rrf_dict.keys():
                    rrf_dict[chunk_id]['score'] += score
                else:
                    chunk['score'] = score
                    rrf_dict[chunk_id] = chunk

        rrf_chunks = sorted(rrf_dict.values(),key = lambda x :x['score'],reverse=True)[:10]


        return {
            'rrf_chunks': rrf_chunks
        }


if __name__ == '__main__':
    init_state = {}
    node = NodeRrf()
    res = node(init_state)
    logger.info(json_format(res))








