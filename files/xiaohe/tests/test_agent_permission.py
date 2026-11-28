"""AgentRuntime 权限模式与确认机制的单元测试。"""
import unittest

from agent.runtime import PERMISSION_ASK, PERMISSION_FULL, AgentRuntime
from agent.tools.registry import ToolRegistry
from services.memory_service import ShortTermMemory


class _ScriptedLLM:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def generate(self, messages, tools=None):
        self.calls.append({"messages": list(messages), "tools": tools})
        return self.script.pop(0)

    def stream(self, messages):
        r = self.generate(messages)
        yield r.get("content") or ""

    def stream_with_tools(self, messages, tools=None):
        r = self.generate(messages, tools)
        if r.get("tool_calls"):
            yield {"type": "tool_calls", "tool_calls": r["tool_calls"]}
        elif r.get("content"):
            yield {"type": "content", "content": r["content"]}

    def chat(self, messages):
        return self.generate(messages).get("content") or ""


def _registry_with_dangerous_tool():
    reg = ToolRegistry()
    # 危险工具：needs_confirmation 始终 True
    exec_order = []
    reg.register(
        "rm_file", "删除文件",
        {"type": "object", "properties": {"path": {"type": "string"}},
         "required": ["path"]},
        fn=lambda path, **kw: (exec_order.append(path), "已删除")[1],
        needs_confirmation=True,
    )
    return reg


class TestPermissionModes(unittest.TestCase):
    def test_full_mode_executes_without_confirmation(self):
        reg = _registry_with_dangerous_tool()
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "rm_file", "arguments": {"path": "a.txt"}}]},
            {"content": "完成", "tool_calls": []},
        ])
        mem = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=mem,
                          permission_mode=PERMISSION_FULL)
        result = rt.run("删除 a.txt")
        self.assertEqual(result, "完成")
        self.assertFalse(rt.has_pending())

    def test_ask_mode_pauses_on_dangerous_tool(self):
        reg = _registry_with_dangerous_tool()
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "rm_file", "arguments": {"path": "a.txt"}}]},
        ])
        mem = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=mem,
                          permission_mode=PERMISSION_ASK)
        result = rt.run("删除 a.txt")
        # 应返回「需要确认」文案而非执行
        self.assertIn("确认", result)
        self.assertTrue(rt.has_pending())

    def test_resolve_pending_confirmed(self):
        reg = _registry_with_dangerous_tool()
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "rm_file", "arguments": {"path": "a.txt"}}]},
            {"content": "已删除", "tool_calls": []},
        ])
        mem = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=mem,
                          permission_mode=PERMISSION_ASK)
        rt.run("删除 a.txt")
        self.assertTrue(rt.has_pending())
        # 用户确认后继续
        result = rt.resolve_pending(confirmed=True)
        self.assertEqual(result, "已删除")
        self.assertFalse(rt.has_pending())

    def test_resolve_pending_cancelled(self):
        reg = _registry_with_dangerous_tool()
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "rm_file", "arguments": {"path": "a.txt"}}]},
        ])
        mem = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=mem,
                          permission_mode=PERMISSION_ASK)
        rt.run("删除")
        result = rt.resolve_pending(confirmed=False)
        self.assertEqual(result, "已取消操作。")
        self.assertFalse(rt.has_pending())

    def test_forbidden_tool_rejected_even_full_mode(self):
        reg = ToolRegistry()
        reg.register(
            "format_disk", "格式化磁盘",
            {"type": "object", "properties": {}},
            fn=lambda **kw: "已格式化",
            forbidden_checker=lambda args: True,
        )
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "format_disk", "arguments": {}}]},
            {"content": "无法执行", "tool_calls": []},
        ])
        mem = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=mem,
                          permission_mode=PERMISSION_FULL)
        result = rt.run("格式化")
        self.assertEqual(result, "无法执行")

    def test_batch_confirmation_lists_every_tool(self):
        executed = []
        reg = ToolRegistry()
        reg.register(
            "read_safe", "读取",
            {"type": "object"},
            fn=lambda **kw: executed.append("read") or "已读",
        )
        reg.register(
            "delete_unsafe", "删除",
            {"type": "object"},
            fn=lambda **kw: executed.append("delete") or "已删",
            needs_confirmation=True,
        )
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "read_safe", "arguments": {}},
                {"name": "delete_unsafe", "arguments": {}},
            ]},
            {"content": "完成", "tool_calls": []},
        ])
        rt = AgentRuntime(
            llm=llm,
            registry=reg,
            memory=ShortTermMemory(system_prompt="sys"),
            permission_mode="ask",
        )
        prompt = rt.run("执行两个工具")
        self.assertIn("read_safe", prompt)
        self.assertIn("delete_unsafe", prompt)
        self.assertEqual(executed, [])

        rt.resolve_pending(True)
        self.assertEqual(executed, ["read", "delete"])

    def test_forbidden_batch_records_result_for_every_call(self):
        executed = []
        reg = ToolRegistry()
        reg.register(
            "read_safe", "读取",
            {"type": "object"},
            fn=lambda **kw: executed.append("read") or "已读",
        )
        reg.register(
            "format_disk", "格式化",
            {"type": "object"},
            fn=lambda **kw: executed.append("format") or "已格式化",
            forbidden_checker=lambda args: True,
        )
        llm = _ScriptedLLM([
            {"content": None, "tool_calls": [
                {"name": "read_safe", "arguments": {}},
                {"name": "format_disk", "arguments": {}},
            ]},
            {"content": "已拒绝", "tool_calls": []},
        ])
        memory = ShortTermMemory(system_prompt="sys")
        rt = AgentRuntime(llm=llm, registry=reg, memory=memory)
        rt.run("执行")
        self.assertEqual(executed, [])
        messages = memory.messages()
        assistant_calls = next(
            m for m in messages
            if m.get("role") == "assistant" and m.get("tool_calls")
        )
        tool_ids = {
            m.get("tool_call_id") for m in messages if m.get("role") == "tool"
        }
        self.assertEqual(
            {call["id"] for call in assistant_calls["tool_calls"]},
            tool_ids,
        )


if __name__ == "__main__":
    unittest.main()
