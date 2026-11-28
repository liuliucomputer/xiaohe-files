"""系统信息工具的单元测试。"""
import unittest

from agent.tools import system_info


class TestSystemInfo(unittest.TestCase):
    def test_returns_system_info(self):
        result = system_info.run()
        self.assertIsInstance(result, str)
        # 应包含关键字段
        self.assertIn("系统", result)
        self.assertIn("Python", result)

    def test_has_schema(self):
        self.assertEqual(system_info.NAME, "system_info")
        self.assertIsInstance(system_info.PARAMETERS, dict)
        self.assertIn("type", system_info.PARAMETERS)


if __name__ == "__main__":
    unittest.main()
