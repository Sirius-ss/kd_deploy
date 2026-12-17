import json

from bson import ObjectId


def json_format(data):
    return json.dumps(data, ensure_ascii=False, indent=4, cls=MongoEncoder)


class MongoEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, ObjectId):
            return str(obj)  # 转为 24 位十六进制字符串
        return super().default(obj)
