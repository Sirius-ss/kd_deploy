# atguigu/query_process/nodes/node_search_embedding.py
import json

from atguigu.config.config import MilvusConfig
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.bge_m3_tool import get_bge_m3_embedding
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import create_search_request, hybrid_search


class NodeSearchEmbedding(NodeBase):
    """
   节点功能：基于已确认主体名+改写后的用户问题，执行Milvus向量数据库混合检索
   """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_search_embedding"

    def process(self, state: QueryGraphState):
        """
        节点逻辑
        拿到上个节点的rewritten_query 向量化做混合检索 item_names主要做做过滤用的 拿10个chunk
        """
        rewritten_query = state.get("rewritten_query")
        item_names = state.get("item_names")
        if not rewritten_query:
            logger.error("rewritten_query is None")
            raise ValueError("rewritten_query is None")
        if not item_names:
            logger.error("item_names is None")
            raise ValueError("item_names is None")

        embedding_query = get_bge_m3_embedding([rewritten_query])
        # print(embedding_query)
        dense = embedding_query.get('dense')[0]
        sparse = embedding_query.get('sparse')[0]
        item_names = [item_name.replace(' ', '').replace('\n', '').replace('\t', '')
                      for item_name in item_names]

        expr = f"item_name in {json.dumps(item_names)}"

        reqs = create_search_request(dense, sparse, 'dense_vector', 'sparse_vector', expr=expr)
        res = hybrid_search(collection_name=MilvusConfig.chunk_collection,
                               reqs=reqs,
                               ranker=(0.85, 0.15),
                               output_fields=['id','item_name', 'file_title', 'title', 'content']
                               )
        # print(json_format(chunks))
        chunks = []
        if res:
            for item in res[0]:
                chunks.append({
                    **item.get('entity'),
                    'score': item.get('distance'),
                    'source':'local'
                })


        return {
            'embedding_chunks': chunks
        }


if __name__ == '__main__':
    node = NodeSearchEmbedding()
    init_state = {
        'rewritten_query': '关于hak180烫金机如何使用',
        'item_names': ['兄弟HAK180烫金机']
    }
    res = node(init_state)
    logger.info(json_format(res))
