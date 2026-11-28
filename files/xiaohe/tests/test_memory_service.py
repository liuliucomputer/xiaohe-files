"""ShortTermMemory 的单元测试。"""
import unittest

from services.memory_service import ShortTermMemory


class TestShortTermMemory(unittest.TestCase):
    def test_init_with_system_prompt(self):
        m = ShortTermMemory(system_prompt="你是小何")
        self.assertEqual(m.messages(), [{"role": "system", "content": "你是小何"}])

    def test_add_user_and_assistant(self):
        m = ShortTermMemory(system_prompt="sys")
        m.add_user("你好")
        m.add_assistant("你好呀")
        msgs = m.messages()
        self.assertEqual(msgs[0], {"role": "system", "content": "sys"})
        self.assertEqual(msgs[1], {"role": "user", "content": "你好"})
        self.assertEqual(msgs[2], {"role": "assistant", "content": "你好呀"})

    def test_keeps_first_user_anchor(self):
        """裁剪时第一条用户消息（需求锚点）必须保留。"""
        m = ShortTermMemory(system_prompt="sys", max_messages=5)
        m.add_user("第一条需求")  # 锚点
        for i in range(10):
            m.add_assistant(f"答{i}")
            m.add_user(f"问{i}")
        msgs = m.messages()
        # 首条用户消息仍在
        self.assertEqual(msgs[1], {"role": "user", "content": "第一条需求"})

    def test_trims_by_message_budget(self):
        m = ShortTermMemory(system_prompt="sys", max_messages=3)
        m.add_user("u1")
        m.add_assistant("a1")
        m.add_user("u2")
        m.add_assistant("a2")
        msgs = m.messages()
        # system + 首条 user 必留，其余按预算保留最近消息
        self.assertLessEqual(len(msgs), 3)
        # 最近一条应还在
        self.assertEqual(msgs[-1], {"role": "assistant", "content": "a2"})

    def test_clear_resets_to_system_only(self):
        m = ShortTermMemory(system_prompt="sys")
        m.add_user("hello")
        m.add_assistant("hi")
        m.clear()
        self.assertEqual(m.messages(), [{"role": "system", "content": "sys"}])

    def test_trims_without_splitting_tool_group(self):
        m = ShortTermMemory(system_prompt="sys", max_messages=6)
        m.add_user("第一条需求")
        for i in range(5):
            role = "user" if i % 2 == 0 else "assistant"
            m.append({"role": role, "content": f"msg{i}"})
        m.append({
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": f"call_{i}"} for i in range(4)],
        })
        for i in range(4):
            m.append({
                "role": "tool",
                "tool_call_id": f"call_{i}",
                "content": f"result-{i}",
            })

        messages = m.messages()
        first_tool_index = next(
            i for i, msg in enumerate(messages) if msg["role"] == "tool"
        )
        self.assertEqual(messages[first_tool_index - 1]["role"], "assistant")
        self.assertTrue(messages[first_tool_index - 1].get("tool_calls"))

    def test_restore_reverts_uncommitted_messages(self):
        m = ShortTermMemory(system_prompt="sys")
        m.add_user("保留")
        snapshot = m.snapshot()
        m.add_user("临时")
        m.restore(snapshot)
        self.assertEqual(m.messages()[-1]["content"], "保留")


if __name__ == "__main__":
    unittest.main()
