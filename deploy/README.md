# 掌柜智库 RAG 双机部署

从 [逐步操作手册](RAG项目部署.md) 开始。两台 Ubuntu 22.04 主机通过可信私网或 VPN 通信。默认 GPU 模型目录为 /data/models，代码目录为 /opt/kd。

| 部署位置 | 进程与端口 | 用途 |
| --- | --- | --- |
| CVM 4 核 16 GB | kb-import 8000、kb-query 8001 | 仅绑定宿主回环地址。单进程保留任务队列及 SSE 状态 |
| Compose 内网 | MongoDB 27017、Milvus 19530、etcd 2379、MinIO 9000 | 消息、向量、元数据、对象。对应卷 messages、vectors、metadata、objects |
| GPU 0 | 6001、6003 | Qwen3.5-9B 副本一、BGE-M3 |
| GPU 1 | 6002、6004 | Qwen3.5-9B 副本二、Qwen3-Reranker-0.6B |
| GPU Nginx | 6006、6008 | /v1/ 按最少连接分配，关闭响应缓冲。6008 按路径转发 |

## 配置和接口

- docker-compose.yaml 从 deploy/.env 读取 GPU_HOST（不带协议和端口）、两个存储密码、MinerU 与 MCP 参数。镜像排除根 .env，避免 config.py 覆盖容器变量。只在镜像中切换至 remote.py、独立 MCP_API_KEY 并移除未使用的 SymPy 导入。原项目保持原调用方式。
- Dockerfile 以项目根为上下文，从根 uv.lock 导出 CPU 依赖并校验哈希，排除模型工具链。GPU reference 用单独的 uv sync --locked，vLLM 在 .llm 中独立安装。根锁的 CUDA 13 运行库不参与推理。
- POST /embed 接收 {"texts":["示例"]}，返回 dense（每条 1024 维）与 sparse（词元 ID 到权重的映射）。JSON 对象键是字符串，remote.py 会恢复整数键。
- POST /reranker 接收 {"query":"问题","documents":["文档"],"top_n":1}，返回按相关度降序的 [{"index":0,"score":0.9}]，分数为示例。索引从零开始。两接口每次最多 128 条，客户端按 32 条分批。长输入截断到 8192 tokens，重排包含提示词。
- 6003 和 6004 均支持 GET /healthy 检查进程，GET /ready 同步加载并试推理，失败返回非 2xx。代理路径加 /embed 或 /reranker 前缀。首次业务请求也会加载。每服务用进程锁串行推理。
- 生成模型统一别名 qwen3.5-9b。gpu.sh 默认每卡给 vLLM 70% 显存预算，最大上下文 16384，并发序列 4。按实际显存和文档长度调整。模型快照首次取 ModelScope 默认版本，复现时请保存模型目录及 .llm 的 uv pip freeze 结果。
- 当前 MinIO 工具会为图片桶配置匿名读策略，仅容器网络可达。浏览器无法直接解析 minio:9000。需要外部图片展示时应另配鉴权代理和 URL 转换。备份时停止写入，并一起备份四个卷与密码文件。

参考 [Qwen 重排示例](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B/blob/main/README.md)、[vLLM 安装](https://docs.vllm.ai/en/v0.17.0/getting_started/installation/gpu/) 和 [vLLM 服务参数](https://docs.vllm.ai/en/v0.17.1/cli/serve/)。
