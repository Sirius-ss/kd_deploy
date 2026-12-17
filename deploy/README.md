# 掌柜智库 RAG 双机部署

从 [逐步操作手册](RAG项目部署.md) 开始。两台 Ubuntu 22.04 主机通过可信私网或 VPN 通信。默认 GPU 模型目录为 /data/models，代码目录为 /opt/kd。

| 部署位置 | 进程与端口 | 用途 |
| --- | --- | --- |
| CVM 建议 8 核 32 GB | kb-import 8000、kb-query 8001 | 发布到宿主机所有 IPv4 地址。单进程保留任务队列及 SSE 状态 |
| Langfuse | Web 3000、Worker、PostgreSQL、Redis、ClickHouse | 复用 MinIO 独立桶 langfuse，Web 发布至所有 IPv4 接口，安全组限制管理员 IP |
| Compose 内网 | MongoDB 27017、Milvus 19530、etcd 2379、MinIO 9000 | 消息、向量、元数据、对象。对应卷 messages、vectors、metadata、objects |
| GPU 0 | 6001、6003 | Qwen3.5-9B 副本一、BGE-M3 |
| GPU 1 | 6002、6004 | Qwen3.5-9B 副本二、Qwen3-Reranker-0.6B |
| GPU Nginx | 6006、6008 | /v1/ 按最少连接分配，关闭响应缓冲。6008 按路径转发 |

启动前在 CVM 安全组中仅对测试电脑的公网出口 IP 放行 TCP:8000、TCP:8001。来源可选当前登录 IP，策略选允许。确认其他规则未向全网放行。两个端口直接提供 HTTP 页面，无业务鉴权，请勿传输敏感数据。浏览器打开 http://服务器公网IP:8000/ 导入，打开 http://服务器公网IP:8001/ 问答。

## Langfuse 追踪

在腾讯云安全组仅对管理员当前公网出口 IP 放行 TCP:3000，检查没有其他全网放行规则。在 deploy/.env 设置 LF_PUBLIC_URL=http://CPU服务器公网IP:3000，把地址替换为 CVM 实例公网 IPv4。保留 LANGFUSE_BASE_URL=http://langfuse-web:3000 供业务容器内部访问。HTTP 不加密，长期使用建议配置 HTTPS。

已部署的实例在 deploy/.env 追加 LF_PUBLIC_URL 后，从 deploy 目录执行 `sudo bash start.sh up -d --no-deps --wait langfuse-web langfuse-worker`。新地址优先于旧版 langfuse/.env 的 LF_NEXTAUTH_URL，不用重新生成密钥。

在 deploy 目录执行 `sudo bash start.sh`。脚本将两个 Compose 文件合并到 kd 项目，使用同一个默认网络。11 个常驻服务和一个短时初始化任务 lf-bucket。后者用 MinIO 管理凭据创建独立桶、账号 kdlangfuse 和限桶策略。Web 和 Worker 只获得专用对象存储凭据。没有启用 AI Gateway，模型请求仍然直达 GPU Nginx。

- deploy/.env 存放业务配置。先以 LANGFUSE_ENABLED=false 启动，按手册创建项目并填入项目密钥后开启。已有 .env 需要手动追加新字段。
- deploy/langfuse/.env 由脚本首次生成，保存数据库密码、加密密钥和登录会话配置。不要在已有数据卷时重新生成。LF_IMAGE_TAG 默认跟随 4 系列，生产升级前将 Web、Worker 固定为同一已验证版本。两个 env 文件都不应提交或上传到镜像。
- LangGraph 每次调用独立注册回调，保留链路名、节点及耗时，SDK 掩码隐藏输入、输出和元数据，容器禁用媒体上传。异常内容仍可能含敏感信息。自定义 HTTP、Milvus 调用随所在节点计时，未逐个埋点。SDK 异步发送，初始化失败跳过追踪，不重试业务。追踪服务不可用时可能丢失记录。
- ClickHouse 初始限制 2 核、6 GiB，结合实际导入和查询负载调整。定期检查数据增长，备份原四个卷、lfpg、lfch、lfredis 和两个环境文件。当前没有自动清理历史追踪。

配置依据见 [官方 Compose](https://github.com/langfuse/langfuse/blob/main/docker-compose.yml) 和 [LangGraph 集成](https://langfuse.com/integrations/frameworks/langgraph)。

## 配置和接口

- docker-compose.yaml 从 deploy/.env 读取 GPU_HOST（不带协议和端口）、两个存储密码、MinerU 与 MCP 参数。镜像排除根 .env，避免 config.py 覆盖容器变量。只在镜像中切换至 remote.py、独立 MCP_API_KEY 并移除未使用的 SymPy 导入。原项目保持原调用方式。
- Dockerfile 以项目根为上下文，从根 uv.lock 导出 CPU 依赖并校验哈希，排除模型工具链。GPU reference 用单独的 uv sync --locked，vLLM 在 .llm 中独立安装。根锁的 CUDA 13 运行库不参与推理。
- POST /embed 接收 {"texts":["示例"]}，返回 dense（每条 1024 维）与 sparse（词元 ID 到权重的映射）。JSON 对象键是字符串，remote.py 会恢复整数键。
- POST /reranker 接收 {"query":"问题","documents":["文档"],"top_n":1}，返回按相关度降序的 [{"index":0,"score":0.9}]，分数为示例。索引从零开始。两接口每次最多 128 条，客户端按 32 条分批。长输入截断到 8192 tokens，重排包含提示词。
- 6003 和 6004 均支持 GET /healthy 检查进程，GET /ready 同步加载并试推理，失败返回非 2xx。代理路径加 /embed 或 /reranker 前缀。首次业务请求也会加载。每服务用进程锁串行推理。
- 生成模型统一别名 qwen3.5-9b。gpu.sh 默认每卡给 vLLM 70% 显存预算，最大上下文 16384，并发序列 4。按实际显存和文档长度调整。模型快照首次取 ModelScope 默认版本，复现时请保存模型目录及 .llm 的 uv pip freeze 结果。
- 当前 MinIO 工具会为图片桶配置匿名读策略，仅容器网络可达。浏览器无法直接解析 minio:9000。需要外部图片展示时应另配鉴权代理和 URL 转换。备份时停止写入，并一起备份四个卷与密码文件。

参考 [Qwen 重排示例](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B/blob/main/README.md)、[vLLM 安装](https://docs.vllm.ai/en/v0.17.0/getting_started/installation/gpu/) 和 [vLLM 服务参数](https://docs.vllm.ai/en/v0.17.1/cli/serve/)。
