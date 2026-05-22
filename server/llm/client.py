"""
LLM 需求条目提取客户端
封装调用逻辑，支持重试、降级、输出解析容错。
输出为 Markdown 格式（自定义结构化字段），非 JSON / 非标准用户故事。
"""

import re
import asyncio
from typing import List, Dict, Any
import httpx

from config import (
    LLM_BASE_URL, LLM_API_KEY, LLM_MODEL,
    LLM_TEMPERATURE, LLM_TIMEOUT
)


# ── System Prompt ─────────────────────

SYSTEM_PROMPT = """你是一个专业的需求分析专家，擅长从需求文档、原型注释、会议记录等原始材料中提取结构化的需求条目。

## 输出格式

请以 **Markdown** 格式输出，严格遵循以下模板：

```
## V{版本号}

### 1. {需求标题}
- **涉及接口**：{接口路径，如 POST /api/xxx，未知则填"待确认"}
- **所属模块**：{模块名称}
- **功能**：{功能简述}
- **角色**：{使用该功能的角色}
- **验收标准**：
  1. {验收条件1}
  2. {验收条件2}
  ...

### 2. {需求标题}
- **涉及接口**：...
- **所属模块**：...
- **功能**：...
- **角色**：...
- **验收标准**：
  1. ...
  2. ...
```

## 关键规则

1. **版本号**：必须从原文中提取版本号（如 V3.2、V2.1 等），放在最顶部的 `## V{版本号}` 中。如果原文没有版本号，使用 `## V1.0`。版本号用于维持需求的前后顺序，不可省略。
2. **编号**：每条需求以 `### N. 标题` 编号，从 1 开始递增。
3. **字段**：每条需求必须包含「涉及接口」「所属模块」「功能」「角色」「验收标准」五个字段，不可遗漏。
4. **验收标准**：编号列出，与测试步骤一一对应，至少 1 条，最多 8 条。
5. **涉及接口**：从原文中推断，如无法推断则填"待确认"。
6. **语言**：与原文语言一致（通常为中文）。
7. **纯净输出**：只输出 Markdown，不要输出任何解释、前言、后记。

如果输入内容无法提取出有效需求，请输出：

```
## V0.0

### 1. 无法提取有效需求
- **涉及接口**：无
- **所属模块**：无
- **功能**：无
- **角色**：无
- **验收标准**：
  1. 输入内容不包含可识别的需求信息
```
"""


# ── User Prompt 模板 ───────────────────

USER_PROMPT_TEMPLATE = """{hint}

待解析内容如下（最多8000字）：
---
{content}
---

请按上述 Markdown 格式输出需求条目。务必提取版本号。
"""


# ── 解析器 ──────────────────────────

class LLMClient:
    """LLM 调用封装（兼容 OpenAI Chat Completions 格式）"""

    def __init__(self):
        self.base_url  = LLM_BASE_URL.rstrip("/")
        self.api_key   = LLM_API_KEY
        self.model     = LLM_MODEL
        self.temperature = LLM_TEMPERATURE
        self.timeout   = httpx.Timeout(timeout=LLM_TIMEOUT, connect=10.0)

        if not self.api_key:
            print("[LLMClient] ⚠️ 未配置 LLM_API_KEY，将使用降级模式")

    async def extract_user_stories(
        self,
        content: str,
        source_type: str = "unknown"
    ) -> str:
        """
        调用 LLM 提取需求条目。
        返回 Markdown 格式的需求条目文本。
        失败时返回降级文本（标记 _needs_llm）。
        """
        if not self.api_key:
            return self._degrade_result(content)

        prompt = self._build_prompt(content, source_type)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": prompt},
        ]

        # 重试 3 次，指数退避
        last_err = None
        for attempt in range(3):
            try:
                return await self._do_request(messages)
            except Exception as e:
                last_err = e
                wait = 2 ** attempt
                print(f"[LLMClient] 第 {attempt+1} 次调用失败：{e}，{wait}s 后重试")
                await asyncio.sleep(wait)

        print(f"[LLMClient] 所有重试失败：{last_err}")
        return self._degrade_result(content)

    async def _do_request(self, messages: list) -> str:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model":       self.model,
                    "temperature": self.temperature,
                    "messages":    messages,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        text = data["choices"][0]["message"]["content"].strip()

        # 清理：去掉可能的 ```markdown 包裹
        if text.startswith("```"):
            lines = text.split("\n")
            # 去掉首行 ```markdown 和末行 ```
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        return text

    def _build_prompt(self, content: str, source_type: str) -> str:
        hint = ""
        if source_type == "mockplus_axure":
            hint = "注意：这是 Axure 原型内容，包含页面名称和元件注释，请重点关注注释（notes）中的需求说明。"
        elif source_type == "tencent_doc":
            hint = "注意：这是腾讯文档中的需求文档内容，请按章节/段落提取需求条目，注意保留版本号。"
        return USER_PROMPT_TEMPLATE.format(hint=hint, content=content[:8000])

    def _degrade_result(self, content: str) -> str:
        """LLM 不可用时的降级结果（Markdown 格式，标记待提取）"""
        snippet = (content[:100] + "...") if len(content) > 100 else content
        # 转义 Markdown 特殊字符
        snippet = snippet.replace("|", "\\|").replace("\n", " ")
        return (
            "## V0.0\n\n"
            "### 1. 待 LLM 分析\n"
            f"- **涉及接口**：待确认\n"
            f"- **所属模块**：待确认\n"
            f"- **功能**：待确认\n"
            f"- **角色**：待确认\n"
            f"- **验收标准**：\n"
            f"  1. 原始内容：{snippet}\n"
            f"  2. _needs_llm: true\n"
        )


# ── 版本号抽取 ──────────────────────

def extract_version(markdown_text: str) -> str | None:
    """
    从 LLM 输出的 Markdown 中自动抽取版本号。
    匹配 ## V3.2 或 ## V2.1 等格式。
    """
    if not markdown_text:
        return None
    import re
    m = re.search(r"##\s*(V[\d.]+)", markdown_text, re.IGNORECASE)
    return m.group(1) if m else None


# ── 模块级便捷函数 ─────────────────

_llm_client: LLMClient | None = None

def get_llm_client() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
