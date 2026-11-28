"""DeepSeekProvider 的单元测试。

fake 对象严格模拟 openai SDK 3.x 的真实结构：
    response.choices[0].message.content      （非流式）
    chunk.choices[0].delta.content           （流式）
"""
import os
import unittest

from abilities.llm.deepseek import DeepSeekProvider


class _Message:
    def __init__(self, content):
        self.content = content


class _Choice:
    def __init__(self, content):
        self.message = _Message(content)


class _ToolCall:
    def __init__(self, name, arguments):
        self.function = _Function(name, arguments)


class _Function:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class _ChoiceWithTool:
    def __init__(self, message):
        self.message = message


class _Response:
    def __init__(self, choices):
        self.choices = choices


class _StreamDelta:
    def __init__(self, content, tool_calls=None):
        self.content = content
        self.role = None
        self.tool_calls = tool_calls


class _StreamChoice:
    def __init__(self, delta):
        self.delta = delta


class _StreamChunk:
    """模拟 ChatCompletionChunk：聚合一个 choices 列表。"""

    def __init__(self, choice):
        self.choices = [choice]


class _StreamToolFunction:
    def __init__(self, name=None, arguments=None):
        self.name = name
        self.arguments = arguments


class _StreamToolCall:
    def __init__(self, index=0, call_id=None, function=None):
        self.index = index
        self.id = call_id
        self.function = function


class _FakeStream:
    """模拟流式响应迭代器。"""

    def __init__(self, chunks):
        self._chunks = chunks

    def __iter__(self):
        return iter(self._chunks)


class _FakeCompletions:
    """记录调用参数并返回预设响应。"""

    def __init__(self, response):
        self.last_kwargs = None
        self._response = response

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return self._response


class _FakeChat:
    def __init__(self, completions):
        self.completions = completions


class _FakeClient:
    def __init__(self, response):
        self._completions = _FakeCompletions(response)
        self.chat = _FakeChat(self._completions)

    @property
    def completions(self):
        return self._completions


def _make_stream_chunk(content):
    return _StreamChunk(_StreamChoice(_StreamDelta(content)))


# 无 content 的 chunk（如空 delta），用于测试跳过逻辑
_EMPTY_DELTA_CHUNK = _StreamChunk(_StreamChoice(_StreamDelta(None)))


class TestDeepSeekProvider(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in
                       ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE", "DEEPSEEK_MODEL")}
        os.environ["DEEPSEEK_API_KEY"] = "sk-test"
        os.environ["DEEPSEEK_BASE"] = "https://api.deepseek.com"
        os.environ["DEEPSEEK_MODEL"] = "deepseek-chat"

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_chat_extracts_content(self):
        client = _FakeClient(_Response([_Choice("你好，我是小何")]))
        provider = DeepSeekProvider(client)
        msgs = [{"role": "user", "content": "你好"}]
        self.assertEqual(provider.chat(msgs), "你好，我是小何")

    def test_chat_passes_model_and_messages(self):
        client = _FakeClient(_Response([_Choice("x")]))
        provider = DeepSeekProvider(client)
        msgs = [{"role": "user", "content": "你好"}]
        provider.chat(msgs)
        kwargs = client.completions.last_kwargs
        self.assertEqual(kwargs["model"], "deepseek-chat")
        self.assertEqual(kwargs["messages"], msgs)
        self.assertIs(kwargs["stream"], False)

    def test_stream_yields_content_chunks(self):
        chunks = [_make_stream_chunk("你好"), _make_stream_chunk("，我是小何")]
        client = _FakeClient(_FakeStream(chunks))
        provider = DeepSeekProvider(client)
        msgs = [{"role": "user", "content": "你好"}]
        parts = list(provider.stream(msgs))
        self.assertEqual(parts, ["你好", "，我是小何"])

    def test_stream_skips_empty_delta(self):
        chunks = [
            _make_stream_chunk("hi"),
            _EMPTY_DELTA_CHUNK,
            _make_stream_chunk(" there"),
        ]
        client = _FakeClient(_FakeStream(chunks))
        provider = DeepSeekProvider(client)
        parts = list(provider.stream([{"role": "user", "content": "hi"}]))
        self.assertEqual(parts, ["hi", " there"])

    def test_stream_requests_stream_true(self):
        chunks = [_make_stream_chunk("x")]
        client = _FakeClient(_FakeStream(chunks))
        provider = DeepSeekProvider(client)
        list(provider.stream([{"role": "user", "content": "hi"}]))
        self.assertIs(client.completions.last_kwargs["stream"], True)

    def test_generate_with_tool_calls(self):
        """generate 应解析 tool_calls 为 name/arguments 结构。"""
        msg = _Message(None)
        msg.tool_calls = [_ToolCall("get_user_info", '{"key": "姓名"}')]
        client = _FakeClient(_Response([_ChoiceWithTool(msg)]))
        provider = DeepSeekProvider(client)
        result = provider.generate([{"role": "user", "content": "查"}],
                                   tools=[{"type": "function"}])
        self.assertEqual(result["tool_calls"][0]["name"], "get_user_info")
        self.assertEqual(result["tool_calls"][0]["arguments"], {"key": "姓名"})

    def test_stream_with_tools_uses_one_request(self):
        chunks = [
            _StreamChunk(_StreamChoice(_StreamDelta("你好"))),
            _StreamChunk(_StreamChoice(_StreamDelta("，世界"))),
        ]
        client = _FakeClient(_FakeStream(chunks))
        provider = DeepSeekProvider(client)
        events = list(provider.stream_with_tools(
            [{"role": "user", "content": "hi"}],
            tools=[{"type": "function"}],
        ))
        self.assertEqual(
            [event["content"] for event in events if event["type"] == "content"],
            ["你好", "，世界"],
        )
        self.assertTrue(client.completions.last_kwargs["stream"])

    def test_stream_with_tools_accumulates_fragmented_calls(self):
        tool_calls_1 = [
            _StreamToolCall(
                0, "call_1",
                _StreamToolFunction("get_user_info", '{"key":'),
            )
        ]
        tool_calls_2 = [
            _StreamToolCall(
                0, None,
                _StreamToolFunction(None, ' "姓名"}'),
            )
        ]
        chunks = [
            _StreamChunk(_StreamChoice(_StreamDelta(None, tool_calls_1))),
            _StreamChunk(_StreamChoice(_StreamDelta(None, tool_calls_2))),
        ]
        client = _FakeClient(_FakeStream(chunks))
        provider = DeepSeekProvider(client)
        events = list(provider.stream_with_tools(
            [{"role": "user", "content": "查"}],
            tools=[{"type": "function"}],
        ))
        self.assertEqual(events[-1]["type"], "tool_calls")
        self.assertEqual(
            events[-1]["tool_calls"][0],
            {"name": "get_user_info", "arguments": {"key": "姓名"}},
        )


if __name__ == "__main__":
    unittest.main()
