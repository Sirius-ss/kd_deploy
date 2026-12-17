# atguigu/query_process/nodes/node_search_embedding_hyde.py
import json

from langchain.chat_models import init_chat_model
from openai import api_key, base_url

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import HYDE_PROMPT
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.bge_m3_tool import get_bge_m3_embedding
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import create_search_request, hybrid_search


class NodeSearchEmbeddingHyde(NodeBase):
    """
    节点功能：HyDE (Hypothetical Document Embedding)
    先让 LLM 生成假设性答案，再对答案进行向量检索，提高召回率。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_search_embedding_hyde"

    def process(self, state: QueryGraphState):
        # 从上一个节点获得问题和item_names了 拿着问题 去大模型得到答案 用答案向量化 再去混合检索 item_names依旧组为过滤条件

        rewritten_query = state.get("rewritten_query")
        item_names = state.get("item_names")
        if not rewritten_query:
            logger.error("rewritten_query is None")
            raise ValueError("rewritten_query is None")
        if not item_names:
            logger.error("item_names is None")
            raise ValueError("item_names is None")

        llm = init_chat_model(
            model=LLMConfig.item_model,
            model_provider='openai',
            temperature=LLMConfig.llm_default_temperature,
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_base_url
        )

        message = [{
            'role': 'user',
            'content': HYDE_PROMPT.format(rewritten_query=rewritten_query)
        }]
        res = llm.invoke(message)
        hyde_answer = rewritten_query + '\n' + res.content # 注意这里还需要和问题拼接

        embedding_query = get_bge_m3_embedding([hyde_answer])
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
                            output_fields=['id', 'item_name', 'file_title', 'title', 'content']
                            )
        # print(json_format(chunks))
        chunks = []
        if res:
            for item in res[0]:
                chunks.append({
                    **item.get('entity'),
                    'score': item.get('distance'),
                    'source': 'local'
                })

        return {
            'hyde_embedding_chunks': chunks
        }


if __name__ == '__main__':
    node = NodeSearchEmbeddingHyde()
    init_state = {
        'rewritten_query': '关于hak180烫金机如何使用',
        'item_names': ['兄弟HAK180烫金机']
    }
    res = node(init_state)
    logger.info(json_format(res))
