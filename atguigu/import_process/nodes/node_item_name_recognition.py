# atguigu/import_process/nodes/node_item_name_recognition.py
import json

from langchain.chat_models import init_chat_model
from pymilvus import DataType

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import ITEM_NAME_SYSTEM_PROMPT, ITEM_NAME_USER_PROMPT_TEMPLATE
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bge_m3_tool import get_bge_m3_embedding
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import get_milvus_client


class NodeItemNameRecognition(NodeBase):
    """
    主体识别节点：主体识别与标签提取
    """

    name = "node_item_name_recognition"

    def process(self, state: ImportGraphState):

        # 防御性编程 切分20个chunk
        chunks = state.get('chunks', [])
        file_title = state.get('file_title', '')
        if not chunks:
            logger.error("No chunks provided")
            raise ValueError("No chunks provided")
        if not file_title:
            logger.error("No file title provided")
            raise ValueError("No file title provided")

        # chunks是一个字典列表 取其中的20个 并且加上各种素材拼接成字符串 这里注意字符串限制在10000个字符以内
        chunk_list = chunks[:20]
        chunk_str = ''
        for idx, chunk in enumerate(chunk_list, start=1):
            content = chunk.get('content')
            title = chunk.get('title')
            chunk_str += f"[切片{idx}]\n[标题：]{title}\n[内容：]{content}\n\n"
            if len(chunk_str) > 10000:
                break
        chunk_str = chunk_str[:10000]

        # 构造大模型 构造message 得到item
        llm = init_chat_model(
            model=LLMConfig.llm_default_model,
            model_provider='openai',
            temperature=LLMConfig.llm_default_temperature,
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_base_url
        )
        message = [
            {
                'role': 'system',
                'content': ITEM_NAME_SYSTEM_PROMPT
            },
            {
                'role': 'user',
                'content': ITEM_NAME_USER_PROMPT_TEMPLATE.format(file_title=file_title, context=chunk_str)
            }
        ]

        response = llm.invoke(input=message)
        item_name = response.content
        item_name = item_name.replace('\n', '').replace(' ', '').replace('\t', '')
        if not item_name:
            item_name = file_title
        # print(item_name)
        # 建表
        milvus_client = get_milvus_client()
        collection_name = MilvusConfig.item_name_collection
        if not milvus_client.has_collection(collection_name=collection_name):
            # 表结构
            schema = milvus_client.create_schema(
                auto_id=True
            )
            schema.add_field(
                field_name = 'id',
                datatype = DataType.INT64,
                is_primary = True
            ).add_field(
                field_name = 'item_name',
                datatype = DataType.VARCHAR,
                max_length = 200
            ).add_field(
                field_name = 'file_title',
                datatype=DataType.VARCHAR,
                max_length=200
            ).add_field(
                field_name = 'dense_vector',
                datatype = DataType.FLOAT_VECTOR,
                dim=1024
            ).add_field(
                field_name = 'sparse_vector',
                datatype = DataType.SPARSE_FLOAT_VECTOR
            )

            # 索引 index_params
            index_params =milvus_client.prepare_index_params()
            index_params.add_index(
                field_name='dense_vector',
                index_name='dense_vector_index',
                index_type='IVF_FLAT',
                metric_type='COSINE',
                params={
                    'nlist': 128, # 一共分成128簇
                    'nprobe': 10 # 查询时拿最有可能的10簇来找
                }
            )
            index_params.add_index(
                field_name='sparse_vector',
                index_name='sparse_vector_index',
                index_type='SPARSE_INVERTED_INDEX',
                metric_type='IP',
                params={
                    "inverted_index_algo": "DAAT_MAXSCORE" # 控制用何种方式查询倒排表
                    # 高效的稀疏检索算法
                }
            )
            # 建表
            milvus_client.create_collection(
                collection_name=collection_name,
                schema=schema,
                index_params=index_params
            )

        # 转向量 插入milvus表
        embeddings = get_bge_m3_embedding([item_name])
        dense_vector = embeddings.get('dense')[0]
        sparse_vector = embeddings.get('sparse')[0]
        data = {
            'item_name': item_name,
            'file_title': file_title,
            'dense_vector': dense_vector,
            'sparse_vector': sparse_vector
        }
        # 插入数据前需要对item_name相同的数据做幂等性删除
        # 删除数据前需要对表进行加载
        milvus_client.load_collection(collection_name=collection_name)
        item_name = item_name.replace('\\','\\\\').replace("'","\\'").replace('"','\\"')
        filter = f'item_name=="{item_name}"'
        milvus_client.delete(
            collection_name=collection_name,
            filter=filter
        )

        milvus_client.insert(collection_name=collection_name,data=data)

        # 回填数据
        for chunk in chunks:
            chunk['item_name'] = item_name

        # # 下一个节点还需要使用
        # with open(r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\item_chunks.json','w',encoding='utf-8') as f:
        #     f.write(json_format(chunks))

        return {
            'chunks':chunks,
            'item_name':str(item_name)
        }


if __name__ == '__main__':
    with open(
            r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\md_chunks.json',
            'r', encoding='utf-8') as f:
        chunks = f.read()
    chunks = json.loads(chunks)
    node = NodeItemNameRecognition()
    init_state = {
        'file_title': 'hak180产品安全手册',
        'chunks': chunks
    }
    res = node(init_state)
    logger.info(json_format(res))
