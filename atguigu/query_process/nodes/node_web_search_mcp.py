# atguigu/query_process/nodes/node_web_search_mcp.py

import asyncio
import json
import os

from agents import Agent, Runner
from agents.mcp import MCPServerStreamableHttp
from agents.model_settings import ModelSettings

from atguigu.config.config import MCPConfig
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeWebSearchMcp(NodeBase):
    """
    节点功能，调用外部搜索引擎补充信息
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_web_search_mcp"

    def process(self, state: QueryGraphState):
        rewritten_query = state.get("rewritten_query")
        if not rewritten_query:
            logger.error("rewritten_query is None")
            raise ValueError("rewritten_query is None")

        res = asyncio.run(self.mcp_run(rewritten_query))
        final_answer = json.loads(res.content[0].text).get('pages')
        # print(json_format(json.loads(res.content[0].text).get('pages')))

        return {
            'web_search_docs': [
                {
                    'title': item.get('title'),
                    'content': item.get('snippet'),
                    'url': item.get('url'),
                    'source': 'web'
                } for item in final_answer
            ]
        }


    async def mcp_run(self, query, limit=10) -> None:
        token = MCPConfig.mcp_api_key
        async with MCPServerStreamableHttp(
                name="网络搜索服务",
                params={
                    "url": MCPConfig.mcp_base_url,
                    "headers": {"Authorization": f"Bearer {token}"},
                    "timeout": 10,
                },
                cache_tools_list=True,
                max_retry_attempts=3,
        ) as server:
            result = await server.call_tool(
                tool_name='bailian_web_search',
                arguments={'query': query, 'count': limit}
            )

            return result


if __name__ == "__main__":
    init_state = {
        "rewritten_query": "关于HAK180烫金机如何使用"
    }

    # 执行节点的业务调用
    node_web_search_mcp = NodeWebSearchMcp()
    result = node_web_search_mcp(init_state)
    logger.info(json_format(result))
