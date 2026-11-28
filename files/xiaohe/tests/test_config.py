"""core.config 模块的单元测试。"""
import os
import unittest

from core import config


class TestConfig(unittest.TestCase):
    def setUp(self):
        # 保存并清理相关环境变量，避免测试间相互污染
        self._saved = {}
        for key in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE", "DEEPSEEK_MODEL"):
            self._saved[key] = os.environ.get(key)
            os.environ.pop(key, None)

    def tearDown(self):
        for key, val in self._saved.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    def test_defaults(self):
        """接口与模型缺省时回落到架构文档的默认值。"""
        self.assertEqual(config.deepseek_base(), "https://api.deepseek.com")
        self.assertEqual(config.deepseek_model(), "deepseek-chat")

    def test_api_key_placeholder_empty_by_default(self):
        """key 尚未提供时返回空字符串占位。"""
        self.assertEqual(config.deepseek_api_key(), "")

    def test_values_from_env(self):
        os.environ["DEEPSEEK_API_KEY"] = "sk-test-123"
        os.environ["DEEPSEEK_BASE"] = "https://custom.example.com/v1"
        os.environ["DEEPSEEK_MODEL"] = "deepseek-v3"
        self.assertEqual(config.deepseek_api_key(), "sk-test-123")
        self.assertEqual(config.deepseek_base(), "https://custom.example.com/v1")
        self.assertEqual(config.deepseek_model(), "deepseek-v3")

    def test_base_empty_env_falls_back_to_default(self):
        os.environ["DEEPSEEK_BASE"] = ""
        self.assertEqual(config.deepseek_base(), "https://api.deepseek.com")

    def test_missing_api_key(self):
        """缺少 API key 时 missing_env 应报告该键。"""
        missing = config.missing_required_start()
        self.assertIn("DEEPSEEK_API_KEY", missing)


if __name__ == "__main__":
    unittest.main()
