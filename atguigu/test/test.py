import time

class TokenBucket:
    def __init__(self, capacity: float, rate: float):
        """
        :param capacity: 桶最大容量（最多可以攒多少令牌，控制突发流量上限）
        :param rate: 令牌生成速率，单位：令牌/秒
        """
        self.capacity = capacity
        self.rate = rate
        self.tokens = 0.0  # 当前桶内令牌数量
        self.last_time = time.time()

    def consume(self, token_num: float = 1.0) -> bool:
        """
        尝试消耗token_num个令牌
        返回 True：拿到令牌，可以执行请求；False：令牌不足，限流
        """
        now = time.time()
        # 1. 计算距离上次，这段时间新增多少令牌
        delta = now - self.last_time
        self.tokens += delta * self.rate
        # 令牌不能超过桶上限
        self.tokens = min(self.tokens, self.capacity)
        self.last_time = now

        # 2. 判断令牌是否足够
        if self.tokens >= token_num:
            self.tokens -= token_num
            return True
        return False

if __name__ == "__main__":
    # 配置：RPM=3000，每分钟3000请求
    rpm = 3000
    rate = rpm / 60  # 每秒生成 50 个令牌
    bucket = TokenBucket(capacity=100, rate=rate)  # 桶最大存100个令牌，支持突发100个

    # 模拟循环调用大模型API
    for i in range(120):
        if bucket.consume(1):
            print(f"第{i}次请求：放行，执行大模型调用")
        else:
            print(f"第{i}次请求：令牌不足，限流，等待")
            time.sleep(0.02)