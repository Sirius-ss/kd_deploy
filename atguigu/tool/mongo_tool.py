import time

from pymongo import MongoClient

from atguigu.config.config import MongoConfig
from atguigu.tool.json_format_tool import json_format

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
        client = get_mongo_client()
        db = client[MongoConfig.mongo_db_message]  # 没有就创建数据库
        mongo_tool = db['chat_history']  # 没有就创建集合
        mongo_tool.create_index([("session_id", 1), ("ts", -1)])  # 创建联合索引 1：升序，-1：降序  可以按照session_id 查询和session_id+ts

    return mongo_tool

# 查
# 根据session_id查询最近的n条消息
def get_recent_messages(session_id,n=10):
    mongo_tool = get_mongo_tool()
    res = mongo_tool.find({"session_id":session_id}).sort("ts", -1).limit(n)
    return list(res)

# 增 改
def add_or_update_message(session_id,role,text,rewritten_query=None,item_names=None,ts=None,message_id=None):
    # 添加的时候无_id,修改（全量）时有_id ；处_id外添加和修改其他字段一样。
    mongo_tool = get_mongo_tool()
    if not message_id: # 添加
        res = mongo_tool.insert_one({
            "session_id": session_id,
            "role": role,
            "text": text,
            "rewritten_query": rewritten_query,
            "item_names": item_names,
            "ts": ts or int(time.time()),
        })
        return res.inserted_id
    else: # 修改
        res = mongo_tool.update_one({"_id": message_id},{
            "$set": {
                "session_id": session_id,
                "role": role,
                "text": text,
                "rewritten_query": rewritten_query,
                "item_names": item_names,
                "ts": ts or int(time.time()),
            }
        })
        return res.modified_count

# 删 清空某个session_id下的所有消息
def clear_history(session_id):
    mongo_tool = get_mongo_tool()
    mongo_tool.delete_many({'session_id':session_id})

def update_history_item_names(ids,item_names,rewritten_query = None):
    mongo_tool = get_mongo_tool()
    mongo_tool.update_many({'_id':{'$in':ids}},{'$set':{'item_names':item_names,'rewritten_query':rewritten_query}})



if __name__ == '__main__':
    # res = add_or_update_message("test_001", "user", "咨询下烫金机。")
    # print(res,type(res))
    # res2 = add_or_update_message("test_001", "assistant", "您好。请问是哪个型号")
    # print(res2)
    # add_or_update_message("test_001", "user", "hak180")
    # add_or_update_message("test_001", "assistant", "具体有什么问题呢？")


    # clear_history("test_001")

    res = get_recent_messages("test_001")
    print(json_format(res))





























