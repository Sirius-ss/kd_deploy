from pymilvus import MilvusClient, AnnSearchRequest, WeightedRanker

from atguigu.config.config import MilvusConfig

milvus_client = None


def get_milvus_client():
    global milvus_client
    if milvus_client is None:
        milvus_client = MilvusClient(uri=MilvusConfig.milvus_url)
    return milvus_client


# 准备 稠密向量和稀疏向量检索请求对象

def create_search_request_bak(dense_data, dense_anns_field,
                          sparse_data, sparse_anns_field, dense_param=None, sparse_param=None,
                          limit=10, expr=None):
    if dense_param is None:
        dense_param = {
            "metric_type": "CONSINE"
        }

    if sparse_param is None:
        sparse_param = {
            "metric_type": "IP"
        }

    dense_res = AnnSearchRequest(
        data=dense_data,
        anns_field=dense_anns_field,
        param=dense_param,
        limit=limit,
        expr=expr
    )
    sparse_res = AnnSearchRequest(
        data=sparse_data,
        anns_field=sparse_anns_field,
        param=sparse_param,
        limit=limit,
        expr=expr
    )
    return [dense_res, sparse_res]


def hybrid_search_bak(collection_name,reqs ,rerank, limit =10,output_field=None):
    milvus_client = get_milvus_client()
    weighter_ranker = WeightedRanker(*rerank)
    res = milvus_client.hybrid_search(
        collection_name = collection_name,
        reqs = reqs,
        ranker = weighter_ranker,
        limit = limit,
        output_fields = output_field
    )
    return res