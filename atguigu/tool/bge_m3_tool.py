# 两个函数 一个是拿模型对象 一个是数据做向量化
from pymilvus.model.hybrid import BGEM3EmbeddingFunction
# 不再直接使用flagembedding 使用pymilvus给我们封装的类 后期和milvus兼容性更好。pymilvus中也使用了flagembedding，做了一层封装

from atguigu.config.config import BGEM3Config
from atguigu.tool.json_format_tool import json_format

# 单例 统一写法第十先置为null 然后再做if判断有则返回无侧创建 实现单例
bge_m3_model = None


def get_bge_m3_model():
    global bge_m3_model
    if bge_m3_model is None:
        bge_m3_model = BGEM3EmbeddingFunction(
            model_name=BGEM3Config.bge_m3_path,
            device=BGEM3Config.bge_device,
            use_fp16=BGEM3Config.bge_fp16
        )
    return bge_m3_model


def get_bge_m3_embedding(texts:list[str]):
    model = get_bge_m3_model()
    result = model.encode_documents(texts)

    # dense
    # print(result,type(result)) # <class 'dict'>
    # print(result.get('dense'),type(result.get('dense')))  # <class 'list'>
    # print(result.get('dense')[0],type(result.get('dense')[0])) # <class 'numpy.ndarray'>
    # print(result.get('dense')[0][0],type(result.get('dense')[0][0]))

    # sparse
    # print(result.get('sparse'),type(result.get('sparse'))) # <class 'scipy.sparse._csr.csr_array'>
    # print(result.get('sparse').data[0],type(result.get('sparse').data[0])) # 对象不直接展示data这些数据 但是可以调用方法获取
    # print(result.get('sparse').indices)
    # print(result.get('sparse').indptr)
    # print(result.get('sparse').__dict__)
    # for item in result.get('sparse'):
    #     print(item)

    return {
        'dense':[item.tolist() for item in result.get('dense')],
        'sparse':[dict(zip(item.indices.tolist(), item.data.tolist())) for item in result.get('sparse')]
    }

def get_tokenizer(embedding_vector):
    bge_m3_model = get_bge_m3_model()
    tokenizer = bge_m3_model.model.tokenizer
    token_id_list = [[int(int_k) for int_k in items.keys()] for items in embedding_vector.get('sparse')]
    text=[]
    token_list = []
    for token_id in token_id_list:
        text.append(tokenizer.decode(token_id))
        token_list.append(tokenizer.convert_ids_to_tokens(token_id))
    return text, token_list

if __name__ == '__main__':
    texts = ['杨幂', '赵丽颖','中国','美国','hello']
    embedding = get_bge_m3_embedding(texts)
    print(json_format(embedding))
    print(get_tokenizer(embedding))




