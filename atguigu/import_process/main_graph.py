from langgraph.constants import END, START
from atguigu.tool.tracing import trace_config
from langgraph.graph import StateGraph
from atguigu.import_process.state import ImportGraphState

from atguigu.import_process.nodes.node_entry import NodeEntry
from atguigu.import_process.nodes.node_pdf_to_md import NodePDFToMD
from atguigu.import_process.nodes.node_md_img import NodeMDImg
from atguigu.import_process.nodes.node_document_split import NodeDocumentSplit
from atguigu.import_process.nodes.node_item_name_recognition import NodeItemNameRecognition
from atguigu.import_process.nodes.node_bge_embedding import NodeBGEEmbedding
from atguigu.import_process.nodes.node_import_milvus import NodeImportMilvus
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger

# builder = StateGraph(state_schema=ImportGraphState)
#
# # add node
# builder.add_node(NodeEntry.name, NodeEntry())
# builder.add_node(NodePDFToMD.name, NodePDFToMD())
# builder.add_node(NodeMDImg.name, NodeMDImg())
# builder.add_node(NodeDocumentSplit.name, NodeDocumentSplit())
# builder.add_node(NodeItemNameRecognition.name, NodeItemNameRecognition())
# builder.add_node(NodeBGEEmbedding.name, NodeBGEEmbedding())
# builder.add_node(NodeImportMilvus.name, NodeImportMilvus())
#
# def after_entry_router(state:ImportGraphState):
#     if state.get('is_pdf_read_enabled'):
#         return NodePDFToMD.name
#     elif state.get('is_md_read_enabled'):
#         return NodeMDImg.name
#     else:
#         return END
#
# # add edge
# builder.add_edge(START,NodeEntry.name)
# builder.add_conditional_edges(NodeEntry.name, after_entry_router)
# builder.add_edge(NodePDFToMD.name,NodeMDImg.name)
# builder.add_edge(NodeMDImg.name,NodeDocumentSplit.name)
# builder.add_edge(NodeDocumentSplit.name,NodeItemNameRecognition.name)
# builder.add_edge(NodeItemNameRecognition.name,NodeBGEEmbedding.name)
# builder.add_edge(NodeBGEEmbedding.name,NodeImportMilvus.name)
# builder.add_edge(NodeImportMilvus.name, END)
#
# # graph
# graph = builder.compile()
#
# # invok
# res = graph.invoke({'local_file_path':r'C:\Users\Win10_wss\Desktop\学习通下载\刘渊老师\掌柜智库01\资料\05-设备手册汇总\doc\hak180产品安全手册.pdf'})
# logger.info(res)

class MainGraphRunner:

    # 定义构造器
    def __init__(self):
        self.builder = StateGraph(state_schema=ImportGraphState)
        self.add_node()
        self.add_edge()
        # 懒加载和单例
        self.graph = None

    # add node
    def add_node(self):
        self.builder.add_node(NodeEntry.name, NodeEntry())
        self.builder.add_node(NodePDFToMD.name, NodePDFToMD())
        self.builder.add_node(NodeMDImg.name, NodeMDImg())
        self.builder.add_node(NodeDocumentSplit.name, NodeDocumentSplit())
        self.builder.add_node(NodeItemNameRecognition.name, NodeItemNameRecognition())
        self.builder.add_node(NodeBGEEmbedding.name, NodeBGEEmbedding())
        self.builder.add_node(NodeImportMilvus.name, NodeImportMilvus())

    # router函数
    def after_entry_router(self,state:ImportGraphState):  # TODO 写state还是state:ImportGraphState  都可以，ImportGraphState是类型注解，会自动校验，但不写也行
        if state.get('is_pdf_read_enabled'):
            return NodePDFToMD.name
        elif state.get('is_md_read_enabled'):
            return NodeMDImg.name
        else:
            return END

    # add edge
    def add_edge(self):
        self.builder.add_edge(START,NodeEntry.name)
        self.builder.add_conditional_edges(NodeEntry.name, self.after_entry_router)
        self.builder.add_edge(NodePDFToMD.name,NodeMDImg.name)
        self.builder.add_edge(NodeMDImg.name,NodeDocumentSplit.name)
        self.builder.add_edge(NodeDocumentSplit.name,NodeItemNameRecognition.name)
        self.builder.add_edge(NodeItemNameRecognition.name,NodeBGEEmbedding.name)
        self.builder.add_edge(NodeBGEEmbedding.name,NodeImportMilvus.name)
        self.builder.add_edge(NodeImportMilvus.name, END)

    def run(self,state):# TODO 这里为什么传入state？ 从哪里传入？为什么不是传入ImportGraphState？
                        # TODO：这里是实例调用run方法时传入的state，也是为什么不是传入ImportGraphState
        # 在同一次执行graph进程中，graph只能编译一次。防止for循环调run这种情况
        # 懒加载 只有调用run的时候才会编译，节省内存
        if self.graph is None:
            self.graph = self.builder.compile()
        return self.graph.invoke(state, config=trace_config("kb-import"))

    @classmethod
    def create_and_run(cls,state):
        # runner = MainGraphRunner()
        return cls().run(state) # TODO 这个cls()为什么能代替MainGraphRunner() cls代表这个类本身 所以cls=MainGraphRunner

if __name__ == '__main__':
    # runner = MainGraphRunner()
    # init_state = {'local_file_path':r'C:\Users\Win10_wss\Desktop\学习通下载\刘渊老师\掌柜智库01\资料\05-设备手册汇总\doc\hak180产品安全手册.pdf'}
    # res = runner.run(init_state)
    # logger.info(res)


    # init_state = {'local_file_path':r'C:\Users\Win10_wss\Desktop\学习通下载\刘渊老师\掌柜智库01\资料\05-设备手册汇总\doc\hak180产品安全手册.pdf',
    #               'local_dir':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output'}
    init_state = {'local_file_path':r'C:\Users\Win10_wss\Desktop\学习通下载\刘渊老师\掌柜智库01\资料\05-设备手册汇总\doc\万用表RS-12的使用.pdf',
                  'local_dir':r'C:\Users\Win10_wss\PycharmProjects\PythonProject\kd\atguigu\data\output'}
    res = MainGraphRunner.create_and_run(state=init_state)
    logger.info(json_format(res))


