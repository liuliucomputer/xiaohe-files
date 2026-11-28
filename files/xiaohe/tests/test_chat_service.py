"""ChatService 的单元测试。"""
import unittest

from services.chat_service import ChatService, confirmation_decision
from services.memory_service import ShortTermMemory
from agent.tools.registry import ToolRegistry


class _FakeLLM:
    def __init__(self):
        self.calls = []

    def generate(self, messages, tools=None):
        self.calls.append({"messages": messages, "tools": tools})
        return {"content": "你好，我是小何", "tool_calls": []}

    def stream(self, messages):
        yield "你好"
        yield "，我是小何"

    def stream_with_tools(self, messages, tools=None):
        self.calls.append({"messages": messages, "tools": tools})
        yield {"type": "content", "content": "你好"}
        yield {"type": "content", "content": "，我是小何"}

    def chat(self, messages):
        return "你好，我是小何"


class TestConfirmationDecision(unittest.TestCase):
    def test_confirm(self):
        self.assertTrue(confirmation_decision("确认"))

    def test_cancel(self):
        self.assertFalse(confirmation_decision("取消"))

    def test_other(self):
        self.assertIsNone(confirmation_decision("今天天气如何"))

    def test_ambiguous_sentence_does_not_confirm(self):
        self.assertIsNone(confirmation_decision("好的，请继续"))
        self.assertIsNone(confirmation_decision("这是正确的吗"))
        self.assertIsNone(confirmation_decision("不是取消"))

    def test_exact_response_with_trailing_punctuation(self):
        self.assertTrue(confirmation_decision("确认。"))
        self.assertFalse(confirmation_decision("取消！"))


class TestChatService(unittest.TestCase):
    def setUp(self):
        self.llm = _FakeLLM()
        self.service = ChatService(llm=self.llm)

    def test_stream_returns_chunks(self):
        chunks = list(self.service.stream("今天天气如何"))
        self.assertEqual(chunks, ["你好", "，我是小何"])

    def test_chat_returns_full(self):
        reply = self.service.chat("问题")
        self.assertEqual(reply, "你好，我是小何")

    def test_memory_accumulates(self):
        list(self.service.stream("问题"))
        roles = [m["role"] for m in self.service.memory.messages()]
        self.assertIn("assistant", roles)

    def test_conversation_continuous(self):
        list(self.service.stream("第一问"))
        self.llm.calls = []
        list(self.service.stream("第二问"))
        messages = self.llm.calls[-1]["messages"]
        joined = " ".join(str(m.get("content", "")) for m in messages)
        self.assertIn("第一问", joined)

    def test_set_permission_mode(self):
        from agent.runtime import PERMISSION_FULL
        self.service.set_permission_mode(True)
        self.assertEqual(self.service.runtime.permission_mode(), PERMISSION_FULL)

    def test_activity_events_are_forwarded(self):
        activities = []
        list(self.service.stream("问题", on_activity=activities.append))
        self.assertIn("正在分析任务要求。", activities)
        self.assertIn("正在生成回复。", activities)


if __name__ == "__main__":
    unittest.main()
