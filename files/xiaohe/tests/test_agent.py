"""AgentRuntime 的单元测试。"""
import unittest

from agent.runtime import AgentRuntime
from agent.tools.registry import ToolRegistry
from services.memory_service import ShortTermMemory


class _ScriptedLLM:
    """按脚本依次返回 generate 结果，模拟多轮 ReAct。"""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def generate(self, messages, tools=None):
        self.calls.append({"messages": list(messages), "tools": tools})
        return self.script.pop(0)

    def chat(self, messages):
        return self.generate(messages)["content"] or ""

    def stream(self, messages):
        yield self.generate(messages)["content"] or ""

    def stream_with_tools(self, messages, tools=None):
        result = self.generate(messages, tools)
        if result.get("tool_calls"):
            yield {"type": "tool_calls", "tool_calls": result["tool_calls"]}
        elif result.get("content"):
            yield {"type": "content", "content": result["content"]}


def _build_registry():
    reg = ToolRegistry()
    reg.register(
        "get_user_info", "读取用户信息",
        {"type": "object", "properties": {"key": {"type": "string"}},
         "required": ["key"]},
        fn=lambda key, **kw: f"{key}：小明",
    )
    return reg


class TestAgentRuntime(unittest.TestCase):
    def _make(self, script, max_iterations=5):
        llm = _ScriptedLLM(script)
        memory = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=_build_registry(),
                          memory=memory, max_iterations=max_iterations)
        return rt, llm, memory

    def test_plain_reply(self):
        rt, llm, mem = self._make([{"content": "你好", "tool_calls": []}])
        result = rt.run("你好")
        self.assertEqual(result, "你好")

    def test_tool_call_then_final_reply(self):
        rt, llm, mem = self._make([
            {"content": None, "tool_calls": [
                {"name": "get_user_info", "arguments": {"key": "姓名"}}]},
            {"content": "你叫小明", "tool_calls": []},
        ])
        result = rt.run("我叫什么")
        self.assertEqual(result, "你叫小明")

    def test_tool_result_written_back(self):
        """第二轮 generate 接收的消息里应包含 role=tool 的结果。"""
        rt, llm, mem = self._make([
            {"content": None, "tool_calls": [
                {"name": "get_user_info", "arguments": {"key": "姓名"}}]},
            {"content": "done", "tool_calls": []},
        ])
        rt.run("查询")
        second_messages = llm.calls[1]["messages"]
        roles = [m["role"] for m in second_messages]
        self.assertIn("tool", roles)

    def test_tools_passed_to_llm(self):
        rt, llm, mem = self._make([{"content": "ok", "tool_calls": []}])
        rt.run("hi")
        tools = llm.calls[0]["tools"]
        self.assertIsNotNone(tools)
        self.assertEqual(tools[0]["function"]["name"], "get_user_info")

    def test_max_iterations_guard(self):
        """工具调用死循环时应在最大轮数内停止。"""
        rt, llm, mem = self._make(
            [{"content": None, "tool_calls": [
                {"name": "get_user_info", "arguments": {"key": "k"}}]}] * 10,
            max_iterations=3,
        )
        result = rt.run("查询")
        self.assertIsInstance(result, str)

    def test_unknown_tool_falls_back(self):
        rt, llm, mem = self._make([
            {"content": None, "tool_calls": [
                {"name": "no_such_tool", "arguments": {}}]},
            {"content": "fallback", "tool_calls": []},
        ])
        result = rt.run("查询")
        self.assertEqual(result, "fallback")

    def test_conversation_memory_accumulates(self):
        """一轮结束后，最终回复已写回 memory，保证连续对话。"""
        rt, llm, mem = self._make([{"content": "第1轮回复", "tool_calls": []}])
        rt.run("第1问")
        roles = [m["role"] for m in mem.messages()]
        self.assertIn("assistant", roles)

    def test_stream_finishes_without_second_llm_request(self):
        class OneCallLLM:
            def __init__(self):
                self.calls = 0

            def stream_with_tools(self, messages, tools=None):
                self.calls += 1
                yield {"type": "content", "content": "一次完成"}

        llm = OneCallLLM()
        memory = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=ToolRegistry(), memory=memory)
        self.assertEqual(list(rt.run_stream("hi")), ["一次完成"])
        self.assertEqual(llm.calls, 1)

    def test_cancelled_turn_does_not_change_memory(self):
        llm = _ScriptedLLM([{"content": "不应生成", "tool_calls": []}])
        memory = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=ToolRegistry(), memory=memory)
        chunks = list(rt.run_stream("hi", is_cancelled=lambda: True))
        self.assertEqual(chunks, [])
        self.assertEqual(memory.messages(), [{"role": "system", "content": "sys"}])
        self.assertEqual(llm.calls, [])

    def test_stream_reports_tool_activity_without_time(self):
        rt, llm, mem = self._make([
            {"content": None, "tool_calls": [
                {"name": "get_user_info", "arguments": {"key": "姓名"}}]},
            {"content": "你叫小明", "tool_calls": []},
        ])
        activities = []
        result = list(rt.run_stream("我叫什么", on_activity=activities.append))
        self.assertEqual("".join(result), "你叫小明")
        self.assertIn("正在分析任务要求。", activities)
        self.assertTrue(any("长期记忆" in text for text in activities))
        self.assertIn("正在生成回复。", activities)
        self.assertFalse(any("秒" in text for text in activities))


if __name__ == "__main__":
    unittest.main()
