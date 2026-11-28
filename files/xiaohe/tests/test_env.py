"""core.env 模块的单元测试。"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import env
from scripts.launch_chat import load_user_key


class TestLoadEnv(unittest.TestCase):
    """测试 .env 文件的解析与注入。"""

    def _write_env(self, content: str) -> str:
        fd, path = tempfile.mkstemp(suffix=".env")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_load_sets_env_vars(self):
        path = self._write_env("DEEPSEEK_API_KEY=abc123\nDEEPSEEK_MODEL=deepseek-chat\n")
        env.load_env(path)
        self.assertEqual(os.environ.get("DEEPSEEK_API_KEY"), "abc123")
        self.assertEqual(os.environ.get("DEEPSEEK_MODEL"), "deepseek-chat")

    def test_load_skips_comments_and_blank(self):
        path = self._write_env(
            "# 这是注释\n\nDEEPSEEK_BASE=https://api.deepseek.com\n"
        )
        env.load_env(path)
        self.assertEqual(os.environ.get("DEEPSEEK_BASE"), "https://api.deepseek.com")
        # 注释行不该产生任何环境变量
        self.assertNotIn("#", os.environ.get("DEEPSEEK_BASE", ""))

    def test_load_file_value_overrides_existing(self):
        os.environ["DEEPSEEK_API_KEY"] = "from_environ"
        path = self._write_env("DEEPSEEK_API_KEY=from_file\n")
        env.load_env(path)
        self.assertEqual(os.environ.get("DEEPSEEK_API_KEY"), "from_file")

    def test_load_missing_file_does_nothing(self):
        before = dict(os.environ)
        env.load_env("nonexistent_12345.env")
        self.assertEqual(dict(os.environ), before)

    def test_load_inline_comment_stripped(self):
        path = self._write_env("SMTP_PORT=465  # 端口\n")
        env.load_env(path)
        self.assertEqual(os.environ.get("SMTP_PORT"), "465")


class TestLaunchChatEnvironment(unittest.TestCase):
    @patch("scripts.launch_chat.load_env")
    @patch("scripts.launch_chat._read_user_environment", return_value="user-key")
    def test_falls_back_to_user_environment(self, _read_user, _load_env):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertTrue(load_user_key())
            self.assertEqual(os.environ["DEEPSEEK_API_KEY"], "user-key")

    @patch("scripts.launch_chat.load_env")
    @patch("scripts.launch_chat._read_user_environment", return_value="")
    def test_reports_missing_key(self, _read_user, _load_env):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertFalse(load_user_key())
