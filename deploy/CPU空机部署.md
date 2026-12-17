# 从空机部署 RAG 与 Langfuse

适用腾讯云 CVM，8 核 32 GB、Ubuntu 22.04 x86_64。按本地仓库 master 的 c9a56a4 编写。下列代码块按顺序执行，标明 PowerShell 的在 Windows 本机运行，其余在服务器 Bash 中运行。某一步报错就先处理，尤其不要在 clone 失败后继续。只需远端仓库已有文件，本文无需上传。

## 1. 云控制台和 SSH

- SSH 端口 22 仅允许自己的公网 IP。仅向管理员当前登录 IP 放行 TCP:3000。不要公开数据库或 Docker API。启动前在 CVM 安全组中仅对测试电脑的公网出口 IP 放行 TCP:8000、TCP:8001。来源可选当前登录 IP，策略选允许。确认其他规则未向全网放行。两个端口直接提供 HTTP 页面，无业务鉴权，请勿传输敏感数据。浏览器打开 http://服务器公网IP:8000/ 导入，打开 http://服务器公网IP:8001/ 问答。
- 出站要能访问 Ubuntu 软件源、download.docker.com、GitHub、Docker Hub、ghcr.io、quay.io、docker.langfuse.com、PyPI 和业务使用的外部 API。CPU 到 GPU 走私网或 VPN，允许 TCP 6006、6008，GPU 的 Nginx 白名单也要放行 CPU 的实际来源 IP。
- 准备 SSH 登录方式。首次连接核对控制台给出的主机指纹。以下变量在新的 PowerShell 窗口需要重新输入。

```powershell
$cpu = Read-Host '输入 SSH 目标，例如 ubuntu@你的服务器IP'
ssh $cpu
```

使用密钥文件时可用 `ssh -i "$HOME\.ssh\cvm.pem" $cpu`，后续 scp也加同一 -i 参数。以下使用普通 sudo 账号。

```bash
sudo -v
cat /etc/os-release
dpkg --print-architecture
nproc
free -h
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
df -hT / /var/lib /opt
grep -m1 -w avx /proc/cpuinfo >/dev/null && echo 'AVX OK'
```

确认架构 amd64、8 核、内存约 31 GiB，MongoDB 7 需要 AVX。留意 Docker 数据实际落盘位置。建议为镜像、向量、文档、追踪预留约 200 GB SSD。若系统盘只有 50 GB，另购的数据盘尚未挂载，先按云平台指引确认盘符、文件系统和开机自动挂载。不要直接格式化未知磁盘。新装 Docker 可能同时使用 /var/lib/docker 和 /var/lib/containerd，单独把项目放在大盘不会迁移 Docker 数据。

## 2. 安装基础工具和 Git

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git openssh-client openssl nano python3 jq tmux
git --version
sudo install -d -m 0755 -o "$(id -un)" -g "$(id -gn)" /opt/kd
```

建议长时间操作使用 `tmux new -s kd`；断线后重新 SSH，再执行 `tmux attach -t kd`。CPU 无需安装 CUDA、PyTorch 或宿主机 uv，Dockerfile 会构建业务环境。

## 3. 安装 Docker Engine 与 Compose 插件

全新 Ubuntu 使用 [Docker 官方 apt 仓库](https://docs.docker.com/engine/install/ubuntu/)。已有 Docker 时先检查版本和运行中的容器，避免重复安装或卸载已有服务。

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo systemctl is-active docker
sudo docker version
sudo docker compose version
sudo docker buildx version
sudo docker info --format '{{.DockerRootDir}}'
sudo docker run --rm hello-world
```

预期 active、客户端和服务端版本、Compose 版本及 Hello from Docker。若镜像拉取失败，先排查第 11 节。全文使用 `sudo docker compose`，无需安装旧版 docker-compose 或加入 docker 用户组。

## 4. 克隆代码

公开仓库执行以下命令。私有仓库可直接使用下一段 SSH 方式，二选一。

```bash
git clone --branch master --single-branch https://github.com/Sirius-ss/kd_deploy.git /opt/kd
```

私有仓库建议配置只读 Deploy Key。先确认同名密钥不存在，若已存在请复用，切勿覆盖。只将 .pub 文件内容添加到 GitHub 仓库 Settings → Deploy keys → Add deploy key，保持 Allow write access 未勾选。

```bash
install -d -m 700 ~/.ssh
test -f ~/.ssh/kd_readonly || ssh-keygen -t ed25519 -f ~/.ssh/kd_readonly -C kd-cvm
cat ~/.ssh/kd_readonly.pub
```

添加公钥后执行。首次 SSH 连接对照 [GitHub 官方指纹](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) 核验。

```bash
git clone -c core.sshCommand="ssh -i $HOME/.ssh/kd_readonly -o IdentitiesOnly=yes" --branch master --single-branch git@github.com:Sirius-ss/kd_deploy.git /opt/kd
```

两种方式克隆完成后都执行以下检查。若已有 /opt/kd/.git，请直接检查现有仓库，更新参考第 10 节。

```bash
cd /opt/kd
git branch --show-current
git log -1 --oneline
git status --short
ls -l pyproject.toml uv.lock deploy/{Dockerfile,docker-compose.yaml,docker-compose.langfuse.yaml,start.sh}
ls -la deploy/langfuse
cd /opt/kd/deploy
```

## 5. 创建 CPU 配置

从 deploy/.env.example 生成 deploy/.env。下面只在首次创建时生成两份不同的随机密码，检测到已有配置就跳过。GPU_HOST 填写 CPU 可访问的 GPU IPv4 或域名，不带协议、端口或路径。若还未租 GPU，可临时填 127.0.0.1，仅用于启动检查，之后必须换成实际地址。

```bash
cd /opt/kd/deploy
umask 077
if [ ! -e .env ]; then
  python3 - <<'PY'
from pathlib import Path
import secrets
values = {
    'MINIO_PASSWORD': secrets.token_hex(24),
    'MONGO_PASSWORD': secrets.token_hex(24),
    'LANGFUSE_ENABLED': 'false',
}
with open('.env', 'x') as out:
    for line in Path('.env.example').read_text().splitlines():
        k = line.partition('=')[0]
        print(k + '=' + values[k] if k in values else line, file=out)
PY
fi
chmod 600 .env
nano .env
```

在 nano 中编辑对应行，Ctrl+O、回车保存，Ctrl+X 退出。下面是填写说明，不要覆盖刚才生成的密码。

| 变量 | 填写内容 |
|---|---|
| GPU_HOST | 例如 10.0.0.8，换成实际地址 |
| MINIO_PASSWORD、MONGO_PASSWORD | 保留自动生成的值，存入密码管理器 |
| MINERU_TOKEN | PDF 解析令牌，用新生成的有效值 |
| MCP_DASHSCOPE_BASE_URL、MCP_API_KEY | 百炼联网搜索 MCP 地址和密钥，使用该节点时需要 |
| LANGFUSE_ENABLED | 首次 false，注册后改 true |
| LANGFUSE_PUBLIC_KEY、LANGFUSE_SECRET_KEY | 首次留空，稍后填项目密钥 |
| LF_PUBLIC_URL | http://CPU服务器公网IP:3000，替换为 CVM 公网 IPv4 |
| LANGFUSE_BASE_URL | http://langfuse-web:3000，容器内地址 |

不要上传开发机根目录 .env。Compose 已配置自部署模型名 qwen3.5-9b、MinIO 桶 kd-images、图片目录 images，以及新数据库连接。不会自动导入旧服务器的数据。外部令牌缺失不影响基础启动，但会影响相应业务。不要提交 .env 或公开完整 docker compose config 输出。

## 6. 校验、拉镜像、构建并启动

start.sh 自动加载两个 env 和两个 Compose 文件，首次生成 langfuse/.env。用 sudo 运行后该文件通常归 root 所有。首次启动直接执行下面整组命令，最后一条会自动构建并等待服务就绪。

```bash
cd /opt/kd/deploy
sudo bash start.sh config -q
sudo bash start.sh config --services
sudo bash start.sh pull --ignore-buildable
sudo bash start.sh
```

实际执行的 Compose 命令等价于下面这一条，已由脚本执行，无需重复运行。仅在 langfuse/.env 已生成后可直接使用。

```bash
sudo docker compose --env-file .env --env-file langfuse/.env \
  -f docker-compose.yaml -f docker-compose.langfuse.yaml \
  up -d --build --wait --wait-timeout 720
```

```bash
sudo bash start.sh ps -a
sudo docker stats --no-stream
curl -fsS http://127.0.0.1:8000/openapi.json | jq '.info.title'
curl -fsS http://127.0.0.1:8001/health
curl -fsS http://127.0.0.1:3000/api/public/health
```

预期 11 个常驻服务运行，带健康检查的显示 healthy。第 12 个 lf-bucket 创建专用账号、权限和桶，Exited (0) 表示成功。此时仅证明 CPU 基础服务已启动。

| 分组 | 服务 |
|---|---|
| 业务 | kb-import、kb-query |
| 存储 | milvus、etcd、mongodb、minio |
| 追踪 | langfuse-web、langfuse-worker、postgres、clickhouse、redis |

## 7. 在 Windows 访问管理页面并开启追踪

在腾讯云安全组仅对管理员当前公网出口 IP 放行 TCP:3000，检查没有其他全网放行规则。在 deploy/.env 设置 LF_PUBLIC_URL=http://CPU服务器公网IP:3000，把地址替换为 CVM 实例公网 IPv4。保留 LANGFUSE_BASE_URL=http://langfuse-web:3000 供业务容器内部访问。HTTP 不加密，长期使用建议配置 HTTPS。浏览器打开 LF_PUBLIC_URL 对应的地址。调试接口时在两个业务页面地址末尾加 docs。Langfuse 注册首个用户，创建组织、项目，进入项目 Settings → API Keys，创建密钥并立即保存。回到 CPU 登录窗口。

```bash
cd /opt/kd/deploy
nano .env
```

把 LANGFUSE_ENABLED 改为 true，将项目公钥 pk-lf-… 和私钥 sk-lf-… 分别填入 LANGFUSE_PUBLIC_KEY 与 LANGFUSE_SECRET_KEY。保留 LANGFUSE_BASE_URL=http://langfuse-web:3000。langfuse/.env 存基础设施密码，不在该文件填项目密钥。

```bash
sudo bash start.sh up -d --no-deps --wait kb-import kb-query
sudo bash start.sh exec -T kb-query python -c 'from atguigu.tool.tracing import _client; assert _client().auth_check(); print("Langfuse OK")'
```

## 8. 联调 GPU

GPU 完整安装见同目录 [RAG项目部署.md](RAG项目部署.md) 第 2 节。若已按第 4 节克隆 CPU 仓库，无需再向 CPU 上传压缩包。GPU 脚本要求双卡、systemd、非 root 的 sudo 用户。以下命令在 CPU 执行。如之前用了占位地址，先编辑 .env 中 GPU_HOST，再执行第 7 节的 up 命令重新加载。

```bash
cd /opt/kd/deploy
GPU=$(sed -n 's/^GPU_HOST=//p' .env)
curl -fsS --connect-timeout 5 "http://$GPU:6006/v1/models" | jq '.data[].id'
curl -fsS "http://$GPU:6006/v1/chat/completions" -H 'Content-Type: application/json' -d '{"model":"qwen3.5-9b","messages":[{"role":"user","content":"你好"}],"max_tokens":64}' | jq '.choices[0].message'
curl -fsS "http://$GPU:6008/embed/ready"
curl -fsS "http://$GPU:6008/reranker/ready"
curl -fsS "http://$GPU:6008/embed" -H 'Content-Type: application/json' -d '{"texts":["北京"]}' | jq -e '(.dense[0]|length)==1024 and (.sparse[0]|length)>0'
curl -fsS "http://$GPU:6008/reranker" -H 'Content-Type: application/json' -d '{"query":"中国首都","documents":["北京","苹果"],"top_n":1}' | jq .
sudo bash start.sh exec -T kb-query python -c 'from atguigu.tool.bge_m3_tool import get_bge_m3_embedding; print(len(get_bge_m3_embedding(["北京"])["dense"][0]))'
```

预期返回模型别名、正常回复、两次 ready、嵌入校验 true、重排首项 index 0，最后容器内请求返回 1024。若服务商映射了不同外部端口，先调整 docker-compose.yaml 的两个地址与测试命令，不能把端口写进 GPU_HOST。

## 9. 实际导入 PDF 和问答

只使用允许发送给 MinerU 的小型测试 PDF。联网节点可能向百炼发送查询。另开 Windows PowerShell 上传文档。

```powershell
$cpu = Read-Host '输入 SSH 目标'
$pdf = Read-Host '输入本机 PDF 完整路径，不加引号'
scp $pdf "${cpu}:demo.pdf"
```

CPU 服务器执行以下命令，等待状态从 processing 变成 completed 后再进行查询。若 failed 就查看日志。查询与导入过程中不要重启业务容器，任务队列在内存中。

```bash
IMPORT_ID=$(curl -fsS -F "file=@$HOME/demo.pdf" http://127.0.0.1:8000/upload | jq -er '.task_id')
echo "$IMPORT_ID"
curl -fsS "http://127.0.0.1:8000/status/$IMPORT_ID" | jq .
```

重复上面的最后一条查看进度。完成后输入与 PDF 内容相关的问题。

```bash
read -rp '输入测试问题: ' QUESTION
BODY=$(jq -nc --arg q "$QUESTION" '{session_id:"demo",query:$q}')
QUERY_ID=$(curl -fsS http://127.0.0.1:8001/query -H 'Content-Type: application/json' -d "$BODY" | jq -er '.task_id')
echo "$QUERY_ID"
curl -fN "http://127.0.0.1:8001/stream/$QUERY_ID"
```

回到 Langfuse 项目 Traces 页面查看 kb-import、kb-query 和各节点耗时。默认隐藏输入输出，显示 [redacted] 是预期行为。

## 10. 日常管理和升级

以下命令按需执行。始终从 /opt/kd/deploy 管理组合服务。

```bash
cd /opt/kd/deploy
sudo bash start.sh ps -a
sudo bash start.sh logs --tail=100 -f kb-import kb-query
```

Ctrl+C 退出日志。仅修改业务 .env 后执行 `sudo bash start.sh up -d --no-deps --wait kb-import kb-query`。暂停所有服务使用 `sudo bash start.sh stop`，恢复使用 `sudo bash start.sh`。不要执行 down -v 或带卷清理命令。

升级前备份 deploy/.env、deploy/langfuse/.env 和数据库卷。使用一致性快照时先停止写入并确认覆盖所有卷所在磁盘。不要在已有数据卷时重新生成密码。先检查 git status，再拉取。

```bash
cd /opt/kd
git status --short
git rev-parse HEAD
git pull --ff-only origin master
cd deploy
sudo bash start.sh config -q
sudo bash start.sh
```

## 11. 排错速查

| 现象 | 检查方法 |
|---|---|
| Git 提示 Repository not found | 检查仓库权限、分支，私有仓库改用只读 SSH Key。不要把令牌写入 URL |
| 拉取超时或证书错误 | 用 `getent hosts ghcr.io`、`curl -I https://registry-1.docker.io/v2/` 检查 DNS 和 HTTPS。401 表示可达。检查云侧出站规则及 Docker daemon 代理，避免关闭证书校验 |
| 构建失败 | 执行 `sudo bash start.sh --progress plain build kb-query`，定位失败的镜像、Python 包或源码导入 |
| 初始化任务失败 | `sudo bash start.sh logs --tail=100 lf-bucket minio`，确认密码与原卷一致，检查桶名和权限 |
| 数据库不健康 | `sudo bash start.sh logs --tail=100 etcd milvus mongodb clickhouse postgres redis`，检查磁盘、内存与 AVX |
| Web 无法访问 | 先在 CPU 本机 curl 健康接口，成功后核对安全组来源和 LF_PUBLIC_URL，确认已重建 Web 容器 |
| GPU 返回 403、502 | 403 核对 GPU Nginx 白名单和 NAT 出口；502 在 GPU 检查 systemctl status kd-{6001..6004} |
| 追踪为空 | 核对项目、启用开关和 auth_check。运行 `sudo bash start.sh logs --tail=100 langfuse-web langfuse-worker` |
| 磁盘或内存持续增长 | `sudo docker system df`、`df -h`、`sudo docker stats --no-stream`。检查 ClickHouse、Milvus 和日志，按业务要求设定追踪保留周期 |
