# Task 0 交付物：技术预研与对齐报告

## 0.1 公司 LLM 统一平台接入配置（待补充）

> ⚠️ 以下为占位配置，请向公司 AI 平台团队确认后填写真实值。

```python
# server/config.py 中对应的环境变量

# 公司平台兼容 OpenAI Chat Completions 格式
LLM_BASE_URL   = os.getenv("LLM_BASE_URL",  "https://<公司平台域名>/compatible/v1")
LLM_API_KEY   = os.getenv("LLM_API_KEY",   "<向平台申请的 API Key>")
LLM_MODEL     = os.getenv("LLM_MODEL",     "<平台提供的模型 ID，如 qwen-turbo>")
```

**待确认清单（请逐项填写）：**

| # | 问题 | 状态 | 填写结果 |
|---|------|------|----------|
| 1 | 平台是否兼容 OpenAI Chat Completions API 格式？| ☐ 待确认 | ☐ 是 / ☐ 否 |
| 2 | Chat Completions 接口完整 URL 是什么？| ⬜ 未填写 | `https://...` |
| 3 | 申请 API Key 的流程是什么（或 Key 已提供）？| ⬜ 未填写 | |
| 4 | 推荐使用的模型 ID 是什么？| ⬜ 未填写 | |

---

## 0.2 腾讯文档企业版权限确认结论

**已确认：采用 Cookie 方案**（OAuth 申请门槛高，暂不申请）

浏览器插件在用户已登录的浏览器中运行，自动复用 Cookie 调用腾讯文档接口。

**限制：**
- 依赖用户浏览器登录态（Cookie 过期后需用户重新登录腾讯文档）
- 只能采集用户有权限访问的文档

---

## 0.3 公司知识库写入 API（待确认）

> ⚠️ 以下为占位配置，请向知识库团队确认后填写真实值。

**待确认清单（请逐项填写）：**

| # | 问题 | 状态 | 填写结果 |
|---|------|------|----------|
| 1 | 知识库写入 API 的完整 URL 是什么？| ⬜ 未填写 | `https://...` |
| 2 | 鉴权方式？（Token / OAuth / API Key / 无）| ⬜ 未填写 | |
| 3 | 请求体格式（JSON 字段说明）| ⬜ 未填写 | |
| 4 | 是否支持版本号字段（用于维持需求顺序）？| ⬜ 未填写 | |
| 5 | 是否有写入频率限制？| ⬜ 未填写 | |
| 6 | 是否有沙箱/测试环境可供联调？| ⬜ 未填写 | |

```python
# server/config.py 中待添加的配置项（确认后填写）
KB_API_URL    = os.getenv("KB_API_URL",    "<公司知识库写入 API 地址>")
KB_API_KEY    = os.getenv("KB_API_KEY",    "<鉴权凭证>")
KB_API_TIMEOUT = int(os.getenv("KB_API_TIMEOUT", "30"))
```

---

## 下一步

1. 填写本节所有 **待填写** / **待确认** 项
2. 将填写结果更新到 `server/config.py` 的环境变量默认值
3. 标记 Task 0 为完成，开始 Task 1
