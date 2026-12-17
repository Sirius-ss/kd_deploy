import json

from langchain.chat_models import init_chat_model

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import ITEM_NAME_EXTRACT_SYSTEM_PROMPT, ITEM_NAME_EXTRACT_TEMPLATE
from atguigu.query_process.base import NodeBase
from atguigu.tool.bge_m3_tool import get_bge_m3_embedding
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import create_search_request, hybrid_search
from atguigu.tool.mongo_tool import get_recent_messages, add_or_update_message, update_history_item_names


class NodeItemNameConfirm(NodeBase):
    name = 'node_item_name_confirm'

    def process(self, state):
        # 防御性编程
        original_query = state.get('original_query', '')
        session_id = state.get('session_id', '')
        if not original_query:
            logger.error('original_query is empty')
            raise ValueError('original_query is empty')
        if not session_id:
            logger.error('session_id is empty')
            raise ValueError('session_id is empty')

        history_list = get_recent_messages(session_id)

        message_id = add_or_update_message(session_id, 'user', original_query)
        history_text = ''
        for history in history_list:
            history_text += f"{history['role']}: {history['text']}\n"

        message = [{'role': 'system', 'content': ITEM_NAME_EXTRACT_SYSTEM_PROMPT},
                   {'role': 'user', 'content': ITEM_NAME_EXTRACT_TEMPLATE.format(history_text=history_text,
                                                                                 original_query=original_query)}
                   ]

        llm = init_chat_model(
            model=LLMConfig.item_model,
            model_provider='openai',
            temperature=LLMConfig.llm_default_temperature,
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_base_url
        )

        res = llm.invoke(message)
        result = json.loads(res.content)
        # print(json_format(json.loads(res.content)))
        item_names = result.get('item_names')
        rewritten_query = result.get('rewritten_query')
        if not rewritten_query:
            rewritten_query = original_query

        item_names = [item_name.replace(' ', '').replace('\n', '').replace('\t', '') for item_name in item_names]

        answer = '不好意思，这边没有太理解您的问题，麻烦您再次输入您想咨询的问题，我们再给您做解答'
        final_item_names = []

        if item_names:
            embedding = get_bge_m3_embedding(item_names)
            sparse = embedding.get('sparse')
            dense = embedding.get('dense')
            # print(json_format(embedding))
            item_score_list = []
            for index, item_name in enumerate(item_names):
                reqs = create_search_request(dense[index], sparse[index], 'dense_vector', 'sparse_vector')
                res = hybrid_search(
                    collection_name=MilvusConfig.item_name_collection,
                    reqs=reqs,
                    ranker = (0.8,0.2),
                    output_fields=['item_name']
                )
                # print(json_format(res))
                for item in res[0]:
                    item_score_list.append({
                        'item_name':item['entity']['item_name'],
                        'score':item['distance']
                    })

            # 答案对齐


            final_item_names = [item['item_name'] for item in item_score_list if item['score']>=0.8]
            option_item_names = [item['item_name'] for item in item_score_list if item['score']>=0.6 and item['score']<0.8]

            if final_item_names:
                answer = ''
            elif option_item_names:
                answer = f"您想问的是以下：{option_item_names}哪个产品呢？"

            if answer:
                message_id = add_or_update_message(session_id, 'assistant', answer)

            history_list = get_recent_messages(session_id)
            ids = [history.get('_id') for history in history_list]
            if ids:
                update_history_item_names(ids, final_item_names, rewritten_query)

        return {
            'session_id': session_id,
            'message_id': message_id,
            'item_names': final_item_names,
            'rewritten_query': rewritten_query,
            'original_query': original_query,
            'answer': answer,
            'history': get_recent_messages(session_id)
        }


if __name__ == '__main__':
    init_state = {
        'original_query': '怎么用',
        'session_id': 'test_001'
    }
    node = NodeItemNameConfirm()
    res = node(init_state)
    logger.info(json_format(res))
