"""storage.sqlite 与 LongTermMemory 的单元测试。"""
import os
import tempfile
import unittest

from storage.sqlite import SQLiteStore
from services.memory_service import LongTermMemory


class TestSQLiteStore(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.store = SQLiteStore(self.path)

    def tearDown(self):
        self.store.close()
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_set_and_get(self):
        self.store.set("name", "小明")
        self.assertEqual(self.store.get("name"), "小明")

    def test_get_missing_returns_none(self):
        self.assertIsNone(self.store.get("不存在"))

    def test_overwrite(self):
        self.store.set("k", "v1")
        self.store.set("k", "v2")
        self.assertEqual(self.store.get("k"), "v2")

    def test_all_returns_empty_dict_initially(self):
        self.assertEqual(self.store.all(), {})


class TestLongTermMemory(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.mem = LongTermMemory(self.path)

    def tearDown(self):
        self.mem.close()
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_save_and_get(self):
        self.mem.save("user.name", "李雷")
        self.assertEqual(self.mem.get("user.name"), "李雷")

    def test_get_context_empty(self):
        self.assertEqual(self.mem.get_context(), "")

    def test_get_context_lists_info(self):
        self.mem.save("user.name", "李雷")
        self.mem.save("user.city", "北京")
        ctx = self.mem.get_context()
        self.assertIn("李雷", ctx)
        self.assertIn("北京", ctx)

    def test_clear(self):
        self.mem.save("user.name", "李雷")
        self.mem.clear()
        self.assertIsNone(self.mem.get("user.name"))


if __name__ == "__main__":
    unittest.main()
