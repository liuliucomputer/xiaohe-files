"""ToolRegistry 与内置工具的单元测试。"""
import os
import tempfile
import unittest

from agent.tools.registry import ToolRegistry
from storage.sqlite import SQLiteStore
from services.memory_service import LongTermMemory


class TestToolRegistry(unittest.TestCase):
    def test_register_and_schema(self):
        reg = ToolRegistry()
        reg.register("echo", "返回输入", {"type": "object"},
                     fn=lambda text: text)
        schemas = reg.openai_schemas()
        self.assertEqual(len(schemas), 1)
        self.assertEqual(schemas[0]["type"], "function")
        self.assertEqual(schemas[0]["function"]["name"], "echo")

    def test_call(self):
        reg = ToolRegistry()
        reg.register("add", "求和",
                     {"type": "object"},
                     fn=lambda a, b: str(a + b))
        self.assertEqual(reg.call("add", {"a": 1, "b": 2}), "3")

    def test_unknown_tool_raises(self):
        reg = ToolRegistry()
        with self.assertRaises(KeyError):
            reg.call("不存在", {})

    def test_needs_confirmation_default_false(self):
        reg = ToolRegistry()
        reg.register("t", "x", {"type": "object"}, fn=lambda: "x")
        self.assertFalse(reg.needs_confirmation("t", {}))

    def test_needs_confirmation_callable(self):
        reg = ToolRegistry()
        reg.register("t", "x", {"type": "object"}, fn=lambda: "x",
                     needs_confirmation=lambda args: args.get("danger", False))
        self.assertTrue(reg.needs_confirmation("t", {"danger": True}))
        self.assertFalse(reg.needs_confirmation("t", {"danger": False}))


class TestReadFileTool(unittest.TestCase):
    def setUp(self):
        from agent.tools import read_file
        self.tool = read_file
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = self.tempdir.name
        self.path = os.path.join(self.root, "input.txt")
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("hello 小何")

    def tearDown(self):
        self.tempdir.cleanup()

    def test_read(self):
        result = self.tool.run(self.path, allowed_roots=[self.root])
        self.assertIn("hello 小何", result)

    def test_read_missing(self):
        result = self.tool.run(
            os.path.join(self.root, "不存在文件.txt"),
            allowed_roots=[self.root],
        )
        self.assertIn("错误", result)

    def test_read_rejects_path_outside_allowed_roots(self):
        with tempfile.TemporaryDirectory() as outside:
            path = os.path.join(outside, "secret.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("secret")
            result = self.tool.run(path, allowed_roots=[self.root])
        self.assertIn("不在允许目录", result)
        self.assertNotIn("secret", result.replace("secret.txt", ""))

    def test_read_rejects_sensitive_file_inside_root(self):
        path = os.path.join(self.root, ".env")
        with open(path, "w", encoding="utf-8") as f:
            f.write("DEEPSEEK_API_KEY=secret")
        try:
            result = self.tool.run(path, allowed_roots=[self.root])
        finally:
            os.remove(path)
        self.assertIn("敏感文件", result)
        self.assertNotIn("DEEPSEEK_API_KEY=secret", result)

    def test_read_only_reads_bounded_prefix(self):
        path = os.path.join(self.root, "large.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("A" * 10000)
        try:
            result = self.tool.run(path, allowed_roots=[self.root])
        finally:
            os.remove(path)
        self.assertIn("已截断", result)
        self.assertLess(len(result), 3000)


class TestWriteFileTool(unittest.TestCase):
    def setUp(self):
        from agent.tools import write_file
        self.tool = write_file
        self.tempdir = tempfile.TemporaryDirectory()
        self.dir = self.tempdir.name

    def tearDown(self):
        self.tempdir.cleanup()

    def test_write_and_read_back(self):
        path = os.path.join(self.dir, "out.txt")
        result = self.tool.run(path, "内容123", allowed_roots=[self.dir])
        self.assertIn("成功", result)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "内容123")

    def test_write_rejects_path_outside_allowed_roots(self):
        with tempfile.TemporaryDirectory() as outside:
            path = os.path.join(outside, "out.txt")
            result = self.tool.run(
                path, "内容", allowed_roots=[self.dir]
            )
            self.assertIn("不在允许目录", result)
            self.assertFalse(os.path.exists(path))


class TestUserInfoTools(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.mem = LongTermMemory(self.db)

    def tearDown(self):
        self.mem.close()
        if os.path.exists(self.db):
            os.remove(self.db)

    def test_save_and_get(self):
        from agent.tools import save_user_info, get_user_info
        save_user_info.run("user.name", "小明", memory=self.mem)
        result = get_user_info.run("user.name", memory=self.mem)
        self.assertIn("小明", result)

    def test_get_missing(self):
        from agent.tools import get_user_info
        result = get_user_info.run("user.不存在", memory=self.mem)
        self.assertIn("未找到", result)


if __name__ == "__main__":
    unittest.main()
