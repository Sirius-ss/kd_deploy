# 这个类做为一个接口规范 是一个抽象类，目的是后续所有节点必须继承这个类 来接受定义的规范
import time
from abc import ABC, abstractmethod

from atguigu.tool.logger import logger
from atguigu.tool.task_utils import add_running_task, add_done_task, add_node_duration


class NodeBase(ABC):
    name = 'node_base'

    def __init__(self):
        if self.name == 'node_base':
            raise Exception(f'子类{self.__class__.__name__}必须重写父类的name属性')

    @abstractmethod
    def process(self,state): # 抽象方法 子类中重写这个方法
        pass

    def __call__(self,state): # 魔法方法 无法写抽象方法，所有写process
        # 统一实现日志 统一实现异常捕获
        task_id = state.get('task_id')
        try:
            logger.info(f'{self.name}节点开始执行')
            # 这个call是后期所有的子类对象在函数调用时候都会调用这个方法

            start_time = time.time()
            add_running_task(task_id,self.name) # 设置节点开始执行状态

            result = self.process(state)
            logger.info(f'{self.name}节点执行结束')

            add_done_task(task_id,self.name) # 设置节点执行结束状态
            end_time = time.time()
            add_node_duration(task_id, self.name, end_time - start_time) #设置节点执行时间
            return result
        except Exception as e:
            logger.error(f'{self.name}节点执行异常，具体异常信息如下：{e}，请处理')
            raise e
