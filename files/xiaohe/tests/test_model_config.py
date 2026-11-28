"""core.config 中 JSON 模型配置读取的单元测试。"""
import json
import os
import tempfile
import unittest

from core import config


class TestModelConfig(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in
                       ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE", "DEEPSEEK_MODEL")}
        for key in self._saved:
            os.environ.pop(key, None)

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _write_models(self, data):
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(data, tmp, ensure_ascii=False)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_load_models_parses_json_array(self):
        path = self._write_models([
            {"id": "m1", "name": "m1", "url": "https://api.example.com/v1",
             "apiKey": "sk-test"}
        ])
        models = config.load_models(path)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["id"], "m1")

    def test_load_models_missing_file_returns_empty(self):
        self.assertEqual(config.load_models("/no/such/models.json"), [])

    def test_load_models_invalid_json_returns_empty(self):
        with tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write("not json")
            path = f.name
        self.addCleanup(os.unlink, path)
        self.assertEqual(config.load_models(path), [])

    def test_model_fields_from_json(self):
        path = self._write_models([
            {"id": "m1", "name": "m1", "url": "https://api.example.com/v1",
             "apiKey": "sk-test"}
        ])
        models = config.load_models(path)
        self.assertEqual(config.model_api_key(models), "sk-test")
        self.assertEqual(config.model_base_url(models), "https://api.example.com/v1")
        self.assertEqual(config.model_name(models), "m1")

    def test_model_name_falls_back_to_id(self):
        models = [{"id": "m2", "name": "", "url": "u", "apiKey": "k"}]
        self.assertEqual(config.model_name(models), "m2")


if __name__ == "__main__":
    unittest.main()
