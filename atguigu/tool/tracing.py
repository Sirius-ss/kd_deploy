"""Optional LangGraph callbacks. Never retry a business operation on tracing failure."""
import logging
from functools import lru_cache

from atguigu.config.config import LangfuseConfig as cfg

logger = logging.getLogger(__name__)


def _mask(*, data, **kwargs):
    return "[redacted]"


@lru_cache(maxsize=1)
def _client():
    if not all((cfg.public_key, cfg.secret_key, cfg.base_url)):
        logger.warning("Langfuse 配置不完整，已跳过追踪")
        return None
    from langfuse import Langfuse

    return Langfuse(public_key=cfg.public_key, secret_key=cfg.secret_key,
                    base_url=cfg.base_url, timeout=3, mask=_mask)


def trace_config(name):
    if not cfg.enabled:
        return None
    try:
        if _client() is None:
            return None
        from langfuse.langchain import CallbackHandler

        # Each graph invocation owns its callback state, including concurrent requests.
        handler = CallbackHandler(public_key=cfg.public_key)
        return {"run_name": name, "callbacks": [handler]}
    except Exception as exc:
        logger.warning("Langfuse 初始化失败，跳过本次追踪 (%s)", type(exc).__name__)
        return None
