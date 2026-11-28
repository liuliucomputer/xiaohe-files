"""core/config.py：全局配置读取与默认值。

集中管理所有可配置项：接口地址、模型名、API key 等。
约定：
    - 接口与 key 的值均来自环境变量（由 core.env 注入），本模块只做读取 + 回退默认。
    - key 与 base 尚未提供时返回占位值，不在此硬编码真实密钥。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

# 默认接口与模型（架构文档 6.1 节）
DEFAULT_DEEPSEEK_BASE = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"

# 默认 ReAct 循环最大步数（工具调用的最大往返轮数）
DEFAULT_MAX_ITERATIONS = 50

# 启动必需的环境变量（架构文档 7.1 节：缺 DEEPSEEK_API_KEY 需引导配置）
REQUIRED_START = ("DEEPSEEK_API_KEY",)


def deepseek_api_key() -> str:
    """返回 DeepSeek API key；未配置时返回空字符串占位。"""
    return os.environ.get("DEEPSEEK_API_KEY", "")


def deepseek_base() -> str:
    """返回 DeepSeek 接口地址；留空时回退到默认地址。"""
    return os.environ.get("DEEPSEEK_BASE") or DEFAULT_DEEPSEEK_BASE


def deepseek_model() -> str:
    """返回 DeepSeek 模型名；留空时回退到默认模型。"""
    return os.environ.get("DEEPSEEK_MODEL") or DEFAULT_DEEPSEEK_MODEL


def missing_required_start() -> list[str]:
    """返回「启动必需但当前缺失」的环境变量键列表。"""
    return [key for key in REQUIRED_START if not os.environ.get(key)]


def max_iterations() -> int:
    """返回 ReAct 循环最大步数（可被环境变量 XIAOHE_MAX_ITERATIONS 覆盖）。"""
    raw = os.environ.get("XIAOHE_MAX_ITERATIONS")
    if raw:
        try:
            return int(raw)
        except ValueError:
            pass
    return DEFAULT_MAX_ITERATIONS


# === JSON 模型配置（自定义 OpenAI 兼容接口） ===

MODELS_CONFIG_PATH = str(Path(__file__).resolve().parent.parent / "config" / "xiaohe_models.json")


def load_models(path: str | None = None) -> list[dict]:
    """读取模型配置 JSON 数组；文件缺失或格式错误时返回空列表。"""
    target = path or MODELS_CONFIG_PATH
    try:
        with open(target, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def model_api_key(models: list[dict]) -> str:
    """返回首个模型的 apiKey；未配置时回落到环境变量。"""
    if models:
        key = models[0].get("apiKey", "")
        if key:
            return key
    return os.environ.get("DEEPSEEK_API_KEY", "")


def model_base_url(models: list[dict]) -> str:
    """返回首个模型的 url；未配置时回落到默认地址。"""
    if models and models[0].get("url"):
        return models[0]["url"]
    return deepseek_base()


def model_name(models: list[dict]) -> str:
    """返回首个模型的 name（缺省用 id）；未配置时回落到默认模型。"""
    if models:
        first = models[0]
        return first.get("name") or first.get("id") or deepseek_model()
    return deepseek_model()


def model_config() -> dict:
    """返回首选模型的 api_key/base_url/model 三元组，供入口装配 LLM。"""
    models = load_models()
    return {
        "api_key": model_api_key(models),
        "base_url": model_base_url(models),
        "model": model_name(models),
    }
