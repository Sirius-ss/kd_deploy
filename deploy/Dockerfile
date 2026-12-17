FROM ghcr.io/astral-sh/uv:0.12.10 AS uv
FROM python:3.12-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 UV_NO_CACHE=1
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-emit-project --prune torch --prune torchvision --prune torchaudio --prune flagembedding --prune transformers --prune modelscope --prune pymilvus-model -o requirements.txt && \
    uv venv && uv pip install --require-hashes --no-deps -r requirements.txt
COPY atguigu atguigu
COPY deploy/remote.py atguigu/tool/bge_m3_tool.py
COPY deploy/remote.py atguigu/tool/rerank_tool.py
RUN sed -i '/^from sympy.physics.units import temperature/d' atguigu/query_process/nodes/node_answer_output.py && \
    sed -i 's/mcp_api_key = os.getenv(.OPENAI_API_KEY.)/mcp_api_key = os.getenv("MCP_API_KEY")/' atguigu/config/config.py && \
    python -c "import atguigu.web.service.import_service, atguigu.web.service.query_service"
