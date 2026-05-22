"""
配置文件 / 环境变量管理

优先级（从高到低）：
  1. 环境变量（生产部署用）
  2. .env 文件（本地开发用，需 pip install python-dotenv）
  3. 默认值（代码中写死）
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")
except ImportError:
    pass


# ── LLM 配置 ───────────────────────

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen-turbo")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))


# ── 插件鉴权配置 ───────────────────

PLUGIN_TOKEN = os.getenv("PLUGIN_TOKEN", "req-sniffer-2026")


# ── 文件暂存配置 ───────────────────

FILE_STORE_DIR = os.getenv("FILE_STORE_DIR", str(Path(__file__).parent / "data" / "uploads"))
FILE_RETENTION_DAYS = int(os.getenv("FILE_RETENTION_DAYS", "7"))


# ── AsyncTest 用户体系配置 ──────────

ASYNCTEST_AUTH_URL = os.getenv("ASYNCTEST_AUTH_URL", "")


# ── 服务端配置 ─────────────────────

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
