# atguigu/import_process/nodes/node_import_milvus.py
import json

from pymilvus import DataType

from atguigu.config.config import MilvusConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import get_milvus_client


class NodeImportMilvus(NodeBase):
    """
    导入向量库节点：数据持久化
    """

    name = "node_import_milvus"

    def process(self, state: ImportGraphState):
        chunks = state.get('chunks', [])
        if not chunks:
            logger.error('No chunks provided')
            raise ValueError('No chunks provided')

        file_title = chunks[0].get('file_title', '')

        # 建表
        milvus_client = get_milvus_client()
        collection_name = MilvusConfig.chunk_collection
        if not milvus_client.has_collection(collection_name):
            schema = milvus_client.create_schema(
                auto_id=True
            )
            schema.add_field(
                field_name='id',
                datatype=DataType.INT64,
                is_primary=True
            ).add_field(
                field_name='item_name',
                datatype=DataType.VARCHAR,
                max_length=100
            ).add_field(
                field_name='file_title',
                datatype=DataType.VARCHAR,
                max_length=100
            ).add_field(
                field_name='title',
                datatype=DataType.VARCHAR,
                max_length=100
            ).add_field(
                field_name='content',
                datatype=DataType.VARCHAR,
                max_length=5000
            ).add_field(
                field_name='part',
                datatype=DataType.INT64
            ).add_field(
                field_name='dense_vector',
                datatype=DataType.FLOAT_VECTOR,
                dim=1024
            ).add_field(
                field_name='sparse_vector',
                datatype=DataType.SPARSE_FLOAT_VECTOR
            )

            index_params = milvus_client.prepare_index_params()
            index_params.add_index(
                field_name='dense_vector',
                index_name='dense_vector_index',
                index_type='IVF_FLAT',
                metric_type='COSINE',
                params={'nlist': 128, 'nprobe': 10}
            )
            index_params.add_index(
                field_name='sparse_vector',
                index_name='sparse_vector_index',
                index_type='SPARSE_INVERTED_INDEX',
                metric_type='IP',
                params={"inverted_index_algo": "DAAT_MAXSCORE"}
            )

            milvus_client.create_collection(
                collection_name=collection_name,
                schema=schema,
                index_params=index_params
            )
            print('表创建完成')
        # 幂等性删除 记得删除前要load collection
        milvus_client.load_collection(collection_name)
        file_title = file_title.replace("\\", "\\\\").replace("'", "\\'").replace('"', '\\"')
        filter = f'file_title=="{file_title}"'
        milvus_client.delete(collection_name=collection_name, filter=filter)

        # 插入数据
        res = milvus_client.insert(collection_name=collection_name, data=chunks)
        ids = res.get('ids')
        # 回填id数据
        for idx, chunk in enumerate(chunks):
            chunk['id'] = ids[idx]

        return {
            'chunks': chunks
        }


if __name__ == '__main__':
    node = NodeImportMilvus()
    with open(
            r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output\hak180产品安全手册\embedding_chunks.json',
            'r', encoding='utf-8') as f:
        chunks = json.load(f)
    init_state = {
        'chunks': chunks
    }
    res = node(init_state)
    logger.info(json_format(res))
