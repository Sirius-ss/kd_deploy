#!/usr/bin/env bash
set -euo pipefail
cd /opt/kd/deploy/reference
test "$(id -u)" -ne 0
uv sync --locked --python 3.12
uv venv --allow-existing --python 3.12 .llm
uv pip install --python .llm/bin/python 'vllm==0.17.1' --torch-backend=cu129
for py in .venv/bin/python .llm/bin/python; do
  "$py" -c 'import torch; assert torch.cuda.device_count() >= 2; print(torch.version.cuda, [torch.ones(1, device=f"cuda:{i}") for i in range(2)])'
done
.venv/bin/python - <<'PY'
from modelscope import snapshot_download
for repo in ["Qwen/Qwen3.5-9B", "BAAI/bge-m3", "Qwen/Qwen3-Reranker-0.6B"]:
    snapshot_download(repo, local_dir="/data/models/" + repo.split("/")[-1])
PY

unit() {
  local port=$1 gpu=$2
  shift 2
  sudo tee "/etc/systemd/system/kd-$port.service" >/dev/null <<EOF
[Unit]
Description=KD inference $port
After=network.target

[Service]
User=$(id -un)
WorkingDirectory=$PWD
Environment=CUDA_VISIBLE_DEVICES=$gpu
Environment=HF_HUB_OFFLINE=1
ExecStart=$PWD/$*
Restart=on-failure
RestartSec=15
TimeoutStopSec=90

[Install]
WantedBy=multi-user.target
EOF
}
unit 6003 0 .venv/bin/uvicorn embed_server:app --host 127.0.0.1 --port 6003
unit 6004 1 .venv/bin/uvicorn reranker_server:app --host 127.0.0.1 --port 6004
for port in 6001 6002; do
  unit "$port" "$((port-6001))" .llm/bin/vllm serve /data/models/Qwen3.5-9B \
    --served-model-name qwen3.5-9b --host 127.0.0.1 --port "$port" \
    --gpu-memory-utilization 0.70 --max-model-len 16384 --max-num-seqs 4 \
    --default-chat-template-kwargs "'{\"enable_thinking\":false}'"
done
sudo systemctl daemon-reload
sudo systemctl enable kd-{6001..6004}
sudo systemctl restart kd-6003 kd-6004
for port in 6003 6004; do
  curl -fsS --retry 60 --retry-connrefused --retry-delay 2 "http://127.0.0.1:$port/ready"
done
sudo systemctl restart kd-6001 kd-6002
for port in 6001 6002; do
  curl -fsS --retry 180 --retry-connrefused --retry-delay 5 "http://127.0.0.1:$port/v1/models"
done
