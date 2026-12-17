import time

from pymongo import MongoClient

from atguigu.config.config import MongoConfig

mongo_client = None


def get_mongo_client():
    global mongo_client
    if mongo_client is None:
        mongo_client = MongoClient(MongoConfig.mongo_url)

    return mongo_client

mongo_tool = None
def get_mongo_tool():
    global mongo_tool
    if mongo_tool is None:
        mongo_client = get_mongo_client()
        db = mongo_client[MongoConfig.mongo_db_message]
        mongo_tool = db['chat_history']
        mongo_tool.create_index([('session_id', 1), ('ts', -1)]) # 创建索引

    return mongo_tool


def get_recent_messages_bak(session_id,n=10):
    mongo_tool = get_mongo_tool()
    res = mongo_tool.find({'session_id':session_id}).sort("ts",-1).limit(n)
    return res

def add_or_update_message_bak(session_id, role, text, ts=None, message_id=None , rewritten_query=None, item_name=None):
    mongo_tool = get_mongo_tool()
    if message_id:
        res = mongo_tool.update_one({'_id':message_id}, {'$set':{
            'session_id': session_id,
            'role': role,
            'text': text,
            "rewritten_query": rewritten_query,
            'item_name': item_name,
            'ts': ts if ts else time.time()
        }})
    else:
        res = mongo_tool.insert_one({
            'session_id': session_id,
            'role': role,
            'text': text,
            "rewritten_query": rewritten_query,
            'item_name': item_name,
            'ts': ts if ts else time.time()
        })

def clear_history_bak(session_id):
    mongo_tool = get_mongo_tool()
    res = mongo_tool.delete_many({'session_id':session_id})

def update_history_item_names_bak(ids,item_names,rewritten_query = None):
    mongo_tool = get_mongo_tool()
    mongo_tool.update_many({'_id':{'$in':ids}},
                           {'$set':{'item_names':item_names,'rewritten_query':rewritten_query}}
                           )