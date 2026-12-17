# RAG 项目部署操作手册

两台 x86_64 Ubuntu 22.04 主机均使用有 sudo 权限的普通用户。GPU 主机需要 systemd、两张 L20 或 L40S 和已安装的 NVIDIA 驱动。合并部署建议 CVM 8 核 32 GB，Docker 数据目录预留 200 GB SSD，GPU 预留 100 GB。先打通两台主机的私网或 VPN，从 CPU 到 GPU 只放行 TCP 6006、6008。HTTP 未加密，禁止直接向全网放行。以下命令按主机分段执行。

## 1. 传文件

两台服务器各执行一次。

```bash
sudo mkdir -p /opt/kd
sudo chown "$USER" /opt/kd
```

本机 PowerShell 在项目根执行。输入可通过 SSH 登录的 user@地址。使用工作区文件，包含未提交修改。不要上传根 .env 或已有的 deploy/.env。

```powershell
$cpu = Read-Host 'CPU SSH'
$gpu = Read-Host 'GPU SSH'
tar.exe -czf "$env:TEMP/kd-cpu.tar.gz" --exclude=.env --exclude=.venv --exclude=.llm --exclude=__pycache__ atguigu deploy pyproject.toml uv.lock
scp "$env:TEMP/kd-cpu.tar.gz" "${cpu}:/opt/kd/"
tar.exe -czf "$env:TEMP/kd-gpu.tar.gz" --exclude=.venv --exclude=.llm deploy/reference deploy/nginx deploy/gpu.sh
scp "$env:TEMP/kd-gpu.tar.gz" "${gpu}:/opt/kd/"
```

## 2. GPU 安装和启动

系统 CUDA Toolkit 可保留 12.8。嵌入和重排使用 cu128，vLLM 0.17.1 单独安装 cu129。要求 nvidia-smi 显示驱动支持 CUDA 12.9 或更高。若仅显示 12.8，先通过云平台升级驱动或更换驱动镜像。执行脚本前确认两张卡空闲。

```bash
cd /opt/kd
tar -xzf kd-gpu.tar.gz
nvidia-smi
df -h /opt
sudo apt-get update
sudo apt-get install -y curl nginx ca-certificates libgomp1 build-essential
sudo mkdir -p /data/models
sudo chown "$USER" /data/models
df -h /data/models
curl -fsSL https://astral.sh/uv/0.12.10/install.sh -o /tmp/kd-uv.sh
sh /tmp/kd-uv.sh
export PATH="$HOME/.local/bin:$PATH"
uv python install 3.12
sed -i 's/\r$//' deploy/gpu.sh
bash deploy/gpu.sh
```

脚本同步环境、下载三套权重、写入并启用四个 systemd 单元，先预热小模型，再启动两个 vLLM。首次下载可能耗时较长。看到两份模型列表后继续。输入 GPU 实际看到的 CPU 来源 IPv4，经过 NAT 时使用转换后的地址。

```bash
read -rp 'CPU 来源 IPv4: ' CPU_IP
python3 -c 'import ipaddress,sys; print(ipaddress.IPv4Address(sys.argv[1]))' "$CPU_IP" && printf 'allow 127.0.0.1;\nallow %s;\ndeny all;\n' "$CPU_IP" | sudo tee /etc/nginx/kd-access.inc
sudo install -m 644 deploy/nginx/nginx-gpu.conf /etc/nginx/conf.d/nginx-gpu.conf
sudo nginx -t && sudo systemctl enable --now nginx && sudo systemctl reload nginx
curl -fsS http://127.0.0.1:6006/v1/models
for m in embed reranker; do for p in healthy ready; do curl -fsS "http://127.0.0.1:6008/$m/$p"; done; done
```

## 3. CPU 安装 Docker 和 Compose

适用于全新 CVM。已安装 Docker Engine 和 Compose v2 可直接检查版本。

```bash
cd /opt/kd
tar -xzf kd-cpu.tar.gz
sudo apt-get update
sudo apt-get install -y ca-certificates curl openssl nano python3
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo 'deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu jammy stable' | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker compose version
```

## 4. CPU 验证 GPU 并启动 RAG 和 Langfuse

在腾讯云安全组仅对管理员当前公网出口 IP 放行 TCP:3000，检查没有其他全网放行规则。在 deploy/.env 设置 LF_PUBLIC_URL=http://CPU服务器公网IP:3000，把地址替换为 CVM 实例公网 IPv4。保留 LANGFUSE_BASE_URL=http://langfuse-web:3000 供业务容器内部访问。HTTP 不加密，长期使用建议配置 HTTPS。

启动前在 CVM 安全组中仅对测试电脑的公网出口 IP 放行 TCP:8000、TCP:8001。来源可选当前登录 IP，策略选允许。确认其他规则未向全网放行。两个端口直接提供 HTTP 页面，无业务鉴权，请勿传输敏感数据。浏览器打开 http://服务器公网IP:8000/ 导入，打开 http://服务器公网IP:8001/ 问答。

```bash
cd /opt/kd/deploy
read -rp 'GPU 私网 IP 或域名: ' GPU
curl -fsS "http://$GPU:6006/v1/chat/completions" -H 'Content-Type: application/json' -d '{"model":"qwen3.5-9b","messages":[{"role":"user","content":"你好"}],"max_tokens":64}'
curl -fsS "http://$GPU:6008/embed" -H 'Content-Type: application/json' -d '{"texts":["北京"]}' | python3 -c 'import json,sys; d=json.load(sys.stdin); assert len(d["dense"][0])==1024 and d["sparse"][0]; print("embedding OK")'
curl -fsS "http://$GPU:6008/reranker" -H 'Content-Type: application/json' -d '{"query":"中国首都","documents":["北京","苹果"],"top_n":1}'
umask 077
if [ ! -e .env ]; then
  sed -e "s/^GPU_HOST=.*/GPU_HOST=$GPU/" -e "s/^MINIO_PASSWORD=.*/MINIO_PASSWORD=$(openssl rand -hex 24)/" -e "s/^MONGO_PASSWORD=.*/MONGO_PASSWORD=$(openssl rand -hex 24)/" .env.example > .env
fi
nano .env
```

填入 MINERU_TOKEN 用于 PDF 解析，填入 MCP_DASHSCOPE_BASE_URL 和 MCP_API_KEY 用于百炼 bailian_web_search。缺失时容器仍可启动，调用对应节点会失败。PDF 和搜索词会发往对应第三方，确认文档允许外发。保存退出，已有数据卷时保持原密码。

```bash
chmod 600 .env
sed -i 's/\r$//' start.sh langfuse/.env.example
sudo bash start.sh
curl -fsS http://127.0.0.1:8000/openapi.json >/dev/null
curl -fsS http://127.0.0.1:8001/health
```

首次启动会在 deploy/langfuse/.env 生成独立随机密码，后续复用。预期 11 个服务运行，lf-bucket 显示 Exited (0) 表示初始化成功。首次数据库迁移可能需要几分钟。若只部署原有六个服务，保持 LANGFUSE_ENABLED=false，改用 sudo docker compose up -d --build 并跳到第 6 节。

## 5. 初始化 Langfuse 并启用追踪

CPU 上检查 Web。

```bash
curl -fsS http://127.0.0.1:3000/api/public/health
```

浏览器打开 http://CPU服务器公网IP:3000，注册首个用户，创建组织和项目。在项目设置的 API Keys 页面新建密钥对，立即保存 Secret Key。不要将其填入 langfuse/.env。回到 CPU 服务器编辑业务配置。

```bash
cd /opt/kd/deploy
nano .env
```

更新以下四行。旧版文件缺失时追加，替换两个示例值，保留原存储密码。

```dotenv
LANGFUSE_ENABLED=true
LANGFUSE_PUBLIC_KEY=pk-lf-替换为项目公钥
LANGFUSE_SECRET_KEY=sk-lf-替换为项目私钥
LANGFUSE_BASE_URL=http://langfuse-web:3000
```

```bash
sudo bash start.sh up -d --no-deps kb-import kb-query
sudo bash start.sh exec -T kb-query python -c 'from atguigu.tool.tracing import _client; assert _client().auth_check(); print("Langfuse OK")'
```

## 6. 业务验收

将允许外发的测试 PDF 放在 /tmp/demo.pdf，上传后输入返回的 task_id，重复查看状态直至成功再查询。

```bash
curl -fsS -F file=@/tmp/demo.pdf http://127.0.0.1:8000/upload
read -rp '导入 task_id: ' ID
curl -fsS "http://127.0.0.1:8000/status/$ID"
```

```bash
curl -fsS http://127.0.0.1:8001/query -H 'Content-Type: application/json' -d '{"session_id":"demo","query":"文档主要讲了什么？"}'
read -rp '查询 task_id: ' ID
curl -N "http://127.0.0.1:8001/stream/$ID"
```

本机可用 SSH 转发访问两个 /docs 页面。

```powershell
ssh -N -L 8000:127.0.0.1:8000 -L 8001:127.0.0.1:8001 $cpu
```

等待几秒后在 Langfuse 项目的 Traces 页面查看 kb-import 和 kb-query，展开节点核对耗时。输入输出显示 [redacted] 属于预期行为。

## 7. 故障定位和维护

在 /opt/kd/deploy 运行以下命令。没有追踪时检查配置开关、项目密钥、Worker 和桶初始化任务。不要把含凭据的完整配置输出发到聊天或日志。

```bash
sudo bash start.sh ps -a
sudo bash start.sh logs --tail=80 lf-bucket langfuse-web langfuse-worker
sudo docker stats --no-stream
df -h /var/lib/docker
```

只关闭追踪时把 deploy/.env 的 LANGFUSE_ENABLED 改回 false，再执行下面第一条。要同时释放资源再执行第二条。重新启用时先执行 sudo bash start.sh，再按第 5 节恢复开关并重建业务容器。无需重新创建项目。

```bash
sudo bash start.sh up -d --no-deps kb-import kb-query
sudo bash start.sh stop langfuse-web langfuse-worker redis clickhouse postgres
```

| 现象 | 操作 |
| --- | --- |
| 403 或连接超时 | 核对安全组、路由、/var/log/nginx/access.log 中来源与 kd-access.inc。改完执行 sudo nginx -t && sudo systemctl reload nginx |
| 502 或 /ready 失败 | GPU 执行 sudo journalctl -u kd-6003 -u kd-6004 -n 100，核对模型目录、权限和显卡可见性。6006 异常时改查 kd-6001 和 kd-6002 |
| CUDA OOM | nvidia-smi 检查其他进程。减小 gpu.sh 中 max-model-len 和 max-num-seqs。小模型显存不足时下调 vLLM 显存比例。先 sudo systemctl stop kd-{6001..6004} 再重跑脚本 |
| 模型下载或安装失败 | 检查磁盘和 ModelScope、PyPI、清华镜像、download.pytorch.org 连通性。重新进入 /opt/kd 执行 bash deploy/gpu.sh |
| Milvus 不健康 | 在 /opt/kd/deploy 执行 sudo docker compose logs --tail=100 etcd minio milvus，检查磁盘、对象存储凭据和内存。执行 sudo docker stats --no-stream 查看各容器占用 |
| 导入或查询失败 | sudo docker compose logs --tail=100 kb-import kb-query，检查外部令牌、集合是否已导入、模型名及上下文长度。修改 .env 后执行 sudo docker compose up -d |
| Mongo 认证失败 | 初始密码仅在空卷初始化时生效。恢复原 .env 或用原管理员凭据在库内修改密码，不要删除卷 |

CPU 整体暂停用 sudo bash start.sh stop，恢复用 sudo bash start.sh。不要运行 down -v，避免删除数据。GPU 重启用 sudo systemctl restart kd-{6001..6004}，再执行第 2 节的预热检查。
