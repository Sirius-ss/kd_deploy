# 这个文件就是把各种配置全部变成配置类，后期只需要在这个文件中写一遍dotenv即可
# 后期哪个文件用到相关配置 只需把相关配置类导进来获取配置项即可
import os

from dotenv import load_dotenv

env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../.env'))

load_dotenv(dotenv_path=env_path, override=True)  # override=True 可覆盖系统环境变量


class MineruConfig:
    mineru_token = os.getenv('MINERU_TOKEN')


class LLMConfig:
    openai_api_key = os.getenv('OPENAI_API_KEY')
    openai_base_url = os.getenv('OPENAI_BASE_URL')
    llm_default_model = os.getenv('LLM_DEFAULT_MODEL')
    llm_default_temperature = os.getenv('LLM_DEFAULT_TEMPERATURE')
    vl_model = os.getenv('VL_MODEL')
    item_model = os.getenv('ITEM_MODEL')


class MinioConfig:
    minio_endpoint = os.getenv('MINIO_ENDPOINT')
    minio_access_key = os.getenv('MINIO_ACCESS_KEY')
    minio_secret_key = os.getenv('MINIO_SECRET_KEY')
    minio_bucket_name = os.getenv('MINIO_BUCKET_NAME')
    minio_img_dir = os.getenv('MINIO_IMG_DIR')


class BGEM3Config:
    bge_m3_path = os.getenv('BGE_M3_PATH')
    bge_m3 = os.getenv('BGE_M3')
    bge_device = os.getenv('BGE_DEVICE')
    # 配置文件中获得的都是字符串 这里我们要的是布尔值 需要转换一下
    bge_fp16 = True if os.getenv('BGE_FP16') in ('True', '1', 'true') else False

class MilvusConfig:
    milvus_url = os.getenv('MILVUS_URL')
    chunk_collection = os.getenv('CHUNK_COLLECTION')
    item_name_collection = os.getenv('ITEM_NAME_COLLECTION')

class MongoConfig:
    mongo_url = os.getenv('MONGO_URL')
    mongo_db_message = os.getenv('MONGO_DB_MESSAGE')

class MCPConfig:
    mcp_base_url = os.getenv('MCP_DASHSCOPE_BASE_URL')
    mcp_api_key = os.getenv('OPENAI_API_KEY')


class LangfuseConfig:
    enabled = os.getenv("LANGFUSE_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    base_url = os.getenv("LANGFUSE_BASE_URL", "")


class RerankConfig:
    rerank_base_url = os.getenv('RERANK_BASE_URL')
    rerank_api_key = os.getenv('RERANK_API_KEY')

if __name__ == '__main__':
    print(MineruConfig.mineru_token)

    # ABC 大小写切换 CTRL+ shift + u
