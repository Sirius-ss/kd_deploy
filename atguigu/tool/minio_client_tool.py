# 只要是工具，代表就是一个函数。而且工具一般都是单例的
import json

from minio import Minio

from atguigu.config.config import MinioConfig
# 单例模式，确保minio_client只被创建一次
minio_client = None


def get_minio_client():
    global minio_client
    if minio_client is None:
        minio_client = Minio(
            endpoint=MinioConfig.minio_endpoint,
            access_key=MinioConfig.minio_access_key,
            secret_key=MinioConfig.minio_secret_key,
            secure=False  # 如果是https则设置为True 若为false 则发请求的时候用的是http
        )

        # 因为minio上传文件前提是必须要有桶，而且每个项目以后对应的都是同一个桶，
        # 所以我们在这里可以提前把桶创建好 ，否则就会出现很多文件中都要判断桶存不存在，不存在就创建

        # 创建桶
        bucket_name = MinioConfig.minio_bucket_name
        if not minio_client.bucket_exists(bucket_name):
            minio_client.make_bucket(bucket_name)

        # 桶的读写权限
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": "*"},
                    "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
                    "Resource": f"arn:aws:s3:::{bucket_name}",
                },
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": "*"},
                    "Action": "s3:GetObject",
                    "Resource": f"arn:aws:s3:::{bucket_name}/*",
                },
            ],
        }
        minio_client.set_bucket_policy(bucket_name, json.dumps(policy))
    return minio_client




if __name__ == '__main__':
    clent = get_minio_client()




























