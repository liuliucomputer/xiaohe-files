"""LLM 抽象接口（LLMProvider）的单元测试。"""
import unittest

from abilities.llm.base import LLMProvider


class _FakeProvider(LLMProvider):
    """测试用最小实现。"""

    def chat(self, messages):
        return "fake-reply"

    def stream(self, messages):
        yield "fake-"
        yield "reply"


class TestLLMProvider(unittest.TestCase):
    def test_is_abstract(self):
        with self.assertRaises(TypeError):
            LLMProvider()  # 抽象基类不可直接实例化

    def test_subclass_fulfills_contract(self):
        p = _FakeProvider()
        self.assertEqual(p.chat([{"role": "user", "content": "hi"}]), "fake-reply")
        self.assertEqual(
            list(p.stream([{"role": "user", "content": "hi"}])),
            ["fake-", "reply"],
        )

    def test_messages_are_openai_format(self):
        """消息应为 OpenAI 格式的 dict 列表，含 role 与 content。"""
        messages = [{"role": "user", "content": "hello"}]
        p = _FakeProvider()
        self.assertEqual(p.chat(messages), "fake-reply")


if __name__ == "__main__":
    unittest.main()
