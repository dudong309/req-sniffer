# 需求嗅探系统 — 详细设计文档

## 前置说明

- 本系统基于 **AsyncFetcher** 浏览器插件扩展实现，不再独立开发新插件
- 前提：LLM 统一平台 API 格式确认（OpenAI 兼容），在 Task 0 完成
- 所有任务完成后，端到端验证通过，视为完整交付
- **关键约定**：LLM 转换结果**人工复制**到公司知识库，本项目**不自动写入**知识库
- **核心流程**：AsyncFetcher 采集文件 → 服务端解析文件 → LLM 提取 Markdown → **管理后台评分确认** → 人工复制到知识库
- **不采用兜底方案**：放弃 DOM 读取、data.xml 拦截等不可靠路径，统一走服务端解析

---

## 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                     用户浏览器                               │
│  ┌──────────────────────────────────────────────────┐    │
│  │  AsyncFetcher 插件（扩展功能）                    │    │
│  │                                                      │    │
│  │  【腾讯文档】                                       │    │
│  │  ① 复用 AsyncFetcher 已有实现获取文档链接      │    │
│  │  ② 增加文件勾选 + 下载功能                       │    │
│  │  ③ 推送 { download_url, file_id } 到服务端    │    │
│  │                                                      │    │
│  │  【摹客/Axure】                                   │    │
│  │  ① 集成 SingleFile：捕获完整网页 HTML          │    │
│  │  ② 增加 HTML 下载功能                            │    │
│  │  ③ 将 HTML 上传到服务端（multipart/form-data）│    │
│  │                                                      │    │
│  │  【禅道需求】                                       │    │
│  │  ① 获取禅道需求列表/详情                         │    │
│  │  ② 推送需求文本到服务端                          │    │
│  │                                                      │    │
│  │  【兜底】手工上传                                 │    │
│  │  ① 用户手动选择本地文件上传                      │    │
│  │                                                      │    │
│  │  【通用】管理后台入口（跳转 Web）               │    │
│  └────────────────────┬─────────────────────────────┘    │
│                       │ HTTPS POST /api/upload              │
└───────────────────────┼──────────────────────────────────┘
                        ▼
┌───────────────────────────────────────────────────────────────┐
│                   服务端（FastAPI）                         │
│  ┌──────────────────────────────────────────────┐  │
│  │  POST /api/upload         ← 接收文件/CDN链接    │  │
│  │         │                                          │  │
│  │         ▼                                          │  │
│  │  ┌─────────────────────────────────────────┐    │  │
│  │  │        文件解析器                          │    │  │
│  │  │  ├── TencentDocParser (.docx/.pdf/文本) │    │  │
│  │  │  └── HtmlParser (.html 完整网页)        │    │  │
│  │  └────────────────┬────────────────────────┘    │  │
│  │                   ▼                              │  │
│  │  ┌─────────────────────────────────────────┐    │  │
│  │  │        LLM 提取器                         │    │  │
│  │  │   System Prompt → Markdown 格式            │    │  │
│  │  │   输出：标题/涉及接口/所属模块             │    │  │
│  │  │          /功能/角色/验收标准/版本号       │    │  │
│  │  └────────────────┬────────────────────────┘    │  │
│  │                   ▼                              │  │
│  │  ┌─────────────────────────────────────────┐    │  │
│  │  │   转换队列（管理后台）                      │    │  │
│  │  │   → 查看转换结果 + 评分                  │    │  │
│  │  │   → 重新转换 / 查看历史版本             │    │  │
│  │  └─────────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────┘
```

> **流程说明**：
> - AsyncFetcher 负责任文件采集，不本地提取内容
> - 所有解析和 LLM 提取全部在服务端完成
> - 转换结果进入管理后台队列，人工评分确认后**手动复制**到知识库
> - 上传文件暂存服务器本地，定期清理

---

## 项目结构

```
req-sniffer/
├── README.md                    # 项目说明、快速启动、API 文档
├── TECH_RESEARCH.md             # Task 0 交付物（待填写真实配置）
├── 需求嗅探系统_任务分工表.xlsx  # 开发任务分工表
├── async_fetcher_ext/          # AsyncFetcher 扩展功能（基于现有插件改造）
│   ├── manifest.json          # 扩展 MV3 配置（新增权限）
│   ├── background/
│   │   └── background.js   # Service Worker：消息路由、上传队列
│   ├── content_scripts/
│   │   ├── tencent_doc.js   # 腾讯文档：复用 AsyncFetcher 获取链接
│   │   ├── mockplus.js     # 摹客：SingleFile 捕获 + HTML 上传
│   │   └── zentao.js      # 禅道：获取需求列表/详情
│   ├── lib/
│   │   └── singlefile/    # SingleFile 核心库
│   └── popup/
│       ├── popup.html        # 功能入口（采集 / 上传 / 管理后台链接）
│       └── popup.js          # 交互逻辑
├── server/                     # 服务端（FastAPI）
│   ├── main.py               # 主入口：路由、中间件、启动
│   ├── config.py             # 配置管理（LLM / Token / 文件暂存）
│   ├── models.py             # Pydantic 请求/响应模型 + ConversionRecord
│   ├── parsers/             # 文件解析器（独立模块）
│   │   ├── __init__.py
│   │   ├── tencent_doc_parser.py   # .docx / .pdf / 纯文本解析
│   │   └── html_parser.py        # 完整网页 HTML 解析
│   ├── llm/
│   │   └── client.py      # LLMClient（OpenAI 兼容、重试、降级）
│   ├── admin/               # 管理后台
│   │   ├── __init__.py
│   │   ├── auth.py         # AsyncTest 用户体系登录验证
│   │   ├── routes.py      # 管理后台路由
│   │   └── templates/     # Jinja2 模板（或使用前端 SPA）
│   ├── file_store/          # 上传文件暂存管理
│   │   └── storage.py    # 文件保存、定期清理逻辑
│   ├── test_server.py       # 端到端集成测试
│   └── requirements.txt
└── docs/
    └── design_and_tasks.md   # 本文档（架构设计）
```

> **注意**：知识库写入器（KnowledgeBase 抽象 / JsonFileKB / CompanyKB）已移除，
> 转换结果由人工复制到知识库。

---

## 核心流程说明

### 流程一：腾讯文档（基于 AsyncFetcher）

```
用户打开 docs.qq.com/doc/xxx
        │
        ▼
┌───────────────────────────────────────────────┐
│  tencent_doc.js（content_script）             │
│  复用 AsyncFetcher 已有实现获取文档链接        │
│     └─ 增加文件勾选功能（支持多选）         │
│     └─ 增加下载功能（获取 CDN 直链）      │
│     └─ 推送 { download_url, file_id, title }  │
└────────────────┬───────────────────────────────┘
                   │ POST /api/upload
                   ▼
┌────────────────┴───────────────────────────────┐
│             服务端（FastAPI）                   │
│  ① 下载 CDN 文件到本地暂存目录            │
│  ② TencentDocParser 解析文件                │
│     └─ .docx → python-docx 提取文本        │
│     └─ .pdf  → pdfplumber 提取文本        │
│  ③ LLM 提取需求条目（Markdown）           │
│  ④ 写入转换队列（状态：parsed → llm_done） │
└───────────────────────────────────────────────┘
```

---

### 流程二：摹客/Axure（AsyncFetcher + SingleFile）

```
用户打开 mockplus.cn/xxx（Axure 原型页）
        │
        ▼
┌───────────────────────────────────────────────┐
│  mockplus.js（content_script）                 │
│  调用 SingleFile 核心逻辑（集成到 AsyncFetcher）│
│  （将当前页面完整保存为单个 HTML 文件）      │
│  → 增加 HTML 下载功能                        │
│  → 生成 HTML Blob                           │
│  → 通过 background.js 上传到服务端          │
│     （multipart/form-data，字段：html_file）   │
└────────────────┬───────────────────────────────┘
                   │ POST /api/upload
                   ▼
┌────────────────┴───────────────────────────────┐
│             服务端（FastAPI）                   │
│  ① 接收 HTML 文件，保存到本地暂存目录     │
│  ② HtmlParser 解析完整网页                  │
│  ③ LLM 提取需求条目（Markdown）           │
│  ④ 写入转换队列                            │
└───────────────────────────────────────────────┘
```

---

### 流程三：禅道需求获取（新增）

```
用户打开 zentao 需求页面
        │
        ▼
┌───────────────────────────────────────────────┐
│  zentao.js（content_script）                  │
│  获取当前需求列表或需求详情                   │
│  → 提取需求标题、描述、验收标准             │
│  → 推送需求文本到服务端 /api/upload          │
│     （source_type: zentao_requirement）       │
└────────────────┬───────────────────────────────┘
                   │ POST /api/upload
                   ▼
┌────────────────┴───────────────────────────────┐
│             服务端（FastAPI）                   │
│  ① 接收纯文本需求内容                       │
│  ② 直接透传（无需文件解析）                │
│  ③ LLM 提取需求条目（Markdown）           │
│  ④ 写入转换队列                            │
└───────────────────────────────────────────────┘
```

---

### 流程四：兜底手工上传（新增）

```
用户在 AsyncFetcher Popup 中点击「手工上传」
        │
        ▼
┌───────────────────────────────────────────────┐
│  popup.js：调用 chrome.fileSystem 或          │
│            <input type="file"> 选择本地文件   │
│  → 支持 .docx / .pdf / .html / .txt       │
│  → 直接上传到服务端 /api/upload              │
│     （source_type: manual_upload）             │
└────────────────┬───────────────────────────────┘
                   │ POST /api/upload
                   ▼
┌────────────────┴───────────────────────────────┐
│             服务端（正常流程）                  │
│  ① 接收文件，保存到本地暂存目录            │
│  ② 根据文件类型选择对应解析器              │
│  ③ LLM 提取 → 写入转换队列                │
└───────────────────────────────────────────────┘
```

---

## LLM 输出格式规范

LLM 输出为 **Markdown 格式**（非 JSON、非标准用户故事），
**版本号从转换结果中自动抽取**，作为队列中的独立字段存放：

````markdown
## V3.2

### 1. 管理员正常登录系统
- **涉及接口**：POST /api/auth/login
- **所属模块**：系统管理
- **功能**：用户登录
- **角色**：管理员
- **验收标准**：
  1. 输入正确的用户名和密码后成功登录
  2. 输入错误密码时提示"用户名或密码错误"
  3. 连续 5 次失败后锁定账号 30 分钟

### 2. 普通用户正常登录系统
- **涉及接口**：POST /api/auth/login
- **所属模块**：系统管理
- **功能**：用户登录
- **角色**：普通用户
- **验收标准**：
  1. 输入正确的用户名和密码后成功登录
  2. 登录后跳转至首页看板
  3. 无后台管理菜单入口
````

> **格式规则**：
> - 版本号（如 `V3.2`）从原文中自动抽取，作为 `ConversionRecord.version` 独立字段存储
> - 每条需求以编号标题 `### N. 标题` 呈现
> - 字段包含：涉及接口、所属模块、功能、角色、验收标准
> - 验收标准中步骤编号与内容一一对应
> - 每次 LLM 重新转换保留历史版本，可回溯

---

## 管理后台设计

### 登录方式

- 使用 **AsyncTest 用户体系**登录（非独立用户系统）
- `admin/auth.py` 对接 AsyncTest 登录接口，验证 Token/Session
- 未登录用户访问 `/admin*` 路径时重定向到登录页

### 核心功能

| 功能 | 说明 |
|------|------|
| 上传文件选择列表 | 展示所有已上传但未进入转换队列的文件，支持多选进入队列 |
| 转换队列 | 列出所有已上传、正在转换、转换完成的条目 |
| 中途增加文件 | 队列页面支持随时新增文件到队列 |
| 结果预览 | Markdown 渲染预览，可展开查看原文对比 |
| 评分确认 | 对转换结果评分（替代原 confirmed/rejected 状态）|
| 重新转换 + 历史版本 | LLM 结果不满意，触发重新提取；保留历史版本可供回溯 |
| 编辑记录 | 每次手动编辑转换结果自动保存版本记录 |
| 版本号展示 | 从转换结果中抽取版本号，作为队列中独立列展示 |

### 状态设计（简化）

原状态：`uploaded → parsed → llm_done → confirmed / rejected`

**新状态**（去掉 confirmed/rejected，改为评分）：
```
uploaded → parsed → llm_done
                        │
                        ├── 评分：⭐⭐⭐⭐⭐（1~5 星）
                        └── 编辑后自动保存编辑记录
```

### 数据模型（ConversionRecord）

```python
class ConversionRecord(BaseModel):
    id:             str          # 唯一 ID（timestamp）
    source_type:    str          # tencent_doc / mockplus_axure / zentao_requirement / manual_upload
    title:          str          # 文档/需求标题
    file_url:       str | None  # CDN 链接或已保存的本地文件路径
    file_path:      str | None  # 服务端本地暂存路径
    uploaded_at:    str          # 上传时间
    parsed:         bool = False
    llm_done:       bool = False
    markdown_result: str | None  # 当前 Markdown 结果
    version:         str | None  # 从结果中自动抽取的版本号（如 V3.2）
    score:           int | None  # 评分（1~5），None 表示未评分
    edit_history:    list[str]   # 编辑记录（每次保存的内容快照）
    llm_history:    list[str]   # LLM 重新转换的历史版本（最新在前）
    status:          str = "uploaded"  # uploaded / parsed / llm_done
    reviewer:        str | None  # 评分人
    reviewed_at:     str | None  # 评分时间
```

### 管理后台路由

| 路由 | 方法 | 说明 |
|------|------|------|
| `/admin` | GET | 管理后台主页（重定向到 `/admin/queue`）|
| `/admin/login` | GET | 登录页（对接 AsyncTest 用户体系）|
| `/admin/queue` | GET | 转换队列页面（文件列表 + 状态）|
| `/admin/upload-list` | GET | 上传文件选择列表（未入队文件）|
| `/api/admin/pending` | GET | 获取转换队列列表（分页，支持状态过滤）|
| `/api/admin/upload-list` | GET | 获取未入队的上传文件列表 |
| `/api/admin/add-to-queue` | POST | 将选中的文件加入转换队列 |
| `/api/admin/preview/{id}` | GET | 获取某条目的 Markdown 结果 |
| `/api/admin/score/{id}` | POST | 对转换结果评分（1~5 星）|
| `/api/admin/reprocess/{id}` | POST | 重新触发 LLM 提取（保留历史版本）|
| `/api/admin/edit/{id}` | POST | 手动编辑 Markdown 结果（自动保存编辑记录）|
| `/api/admin/history/{id}` | GET | 获取 LLM 转换历史版本列表 |
| `/api/admin/edit-history/{id}` | GET | 获取手动编辑历史记录列表 |

---

## 服务端设计变更

### 知识库写入器移除

以下已移除，不再开发：
- `KnowledgeBase` 抽象基类
- `JsonFileKB`（开发调试写入）
- `CompanyKB`（生产调用公司知识库 API）

**替代方案**：转换结果在管理后台展示，用户**手动复制 Markdown 内容**到公司知识库。

### 上传文件暂存管理

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `FILE_STORE_DIR` | `./data/uploads` | 上传文件暂存目录 |
| `FILE_RETENTION_DAYS` | `7` | 文件保留天数，超过自动删除 |

`file_store/storage.py` 职责：
- 保存上传的文件到 `FILE_STORE_DIR`，按日期分子目录
- 定时清理超过 `FILE_RETENTION_DAYS` 的文件（可用 Cron 或启动时清理）
- 提供 `save_upload(file_bytes, filename) -> file_path` 接口
- 提供 `cleanup_old_files()` 清理接口

---

## 技术选型说明

### 腾讯文档文件获取（基于 AsyncFetcher）

| 方案 | 说明 | 状态 |
|------|------|------|
| 复用 AsyncFetcher 已有实现 | 直接获取文档下载链接，无需重新开发 | ✅ 主路径 |
| 新增文件勾选 + 下载功能 | 在 AsyncFetcher UI 中增加多选和下载按钮 | ✅ 开发中 |

### 摹客网页捕获（AsyncFetcher + SingleFile）

| 方案 | 说明 | 状态 |
|------|------|------|
| SingleFile 集成到 AsyncFetcher | 在 content_script 中调用，捕获完整网页为单 HTML 文件 | ✅ 主路径 |
| 新增 HTML 下载功能 | 捕获后提供下载/上传入口 | ✅ 开发中 |

### 禅道需求获取（新增）

| 方案 | 说明 | 状态 |
|------|------|------|
| 注入 zentao 需求页面，提取需求文本 | 直接获取需求标题、描述、验收标准 | ✅ 主路径 |

### 兜底手工上传（新增）|

| 方案 | 说明 | 状态 |
|------|------|------|
| Popup 中提供文件选择上传入口 | 用户手动选择本地 .docx/.pdf/.html/.txt 上传 | ✅ 主路径 |

### 服务端文件解析

| 文件类型 | 解析方式 | 依赖库 |
|----------|----------|--------|
| .docx | 提取段落文本 + 表格 | `python-docx` |
| .pdf | 按页提取文字 | `pdfplumber` |
| .html（SingleFile 输出） | 解析 DOM，提取 Axure data.xml 或结构化文本 | 内置（xml.etree + HTMLParser）|
| .txt / 禅道需求纯文本 | 直接透传 | 无 |

---

## API 接口设计

### POST /api/upload（主接口）

接收 CDN 下载链接或 HTML 文件，服务端负责解析后再 LLM 处理。

**Content-Type：** `application/json`（推送 download_url）或 `multipart/form-data`（上传文件）

**JSON 推送方式（腾讯文档 CDN 链接）：**
```json
{
  "source_type": "tencent_doc",
  "title":       "汇票管理需求",
  "download_url": "https://cdn.docs.qq.com/...",
  "file_id":     "300000000$AAAAAAAAAAAA",
  "url":          "https://docs.qq.com/doc/xxx"
}
```

**Form 上传方式（摹客 HTML 文件 / 手工上传）：**
```
POST /api/upload
Content-Type: multipart/form-data

file:        <文件>
source_type:  "mockplus_axure" | "manual_upload"
title:        "汇票原型"
url:          "https://mockplus.cn/..."
```

**禅道需求推送方式（JSON）：**
```json
{
  "source_type": "zentao_requirement",
  "title":       "汇票管理-认款审批流",
  "content":     "需求详细描述文本...",
  "url":          "https://zentao.example.com/story-xxx.html"
}
```

**Response：**
```json
{
  "ok": true,
  "record_id": "20260520_103000",
  "message": "文件已接收，正在解析中"
}
```

> 注意：此接口**不立即返回 LLM 结果**，而是先入队，解析和 LLM 提取异步完成。

---

### GET /api/admin/pending（管理后台：转换队列）

**Response：**
```json
{
  "total": 3,
  "records": [
    {
      "id":              "20260520_103000",
      "source_type":     "tencent_doc",
      "title":           "汇票管理需求",
      "uploaded_at":     "2026-05-20T10:30:00",
      "status":          "llm_done",
      "version":         "V3.2",
      "score":           null,
      "markdown_result": "## V3.2\n\n### 1. ...",
      "llm_history_len": 1,
      "edit_history_len": 0
    }
  ]
}
```

---

### POST /api/admin/score/{id}（管理后台：评分）

**Request：**
```json
{
  "score": 4,
  "reviewer": "zhangsan"
}
```

**Response：**
```json
{
  "ok": true,
  "message": "评分已保存"
}
```

---

### POST /api/admin/reprocess/{id}（重新触发 LLM 提取）

**Response：**
```json
{
  "ok": true,
  "message": "已重新提取，历史版本已保存",
  "new_version": "20260520_110000"
}
```

---

### GET /api/admin/history/{id}（获取 LLM 转换历史版本）

**Response：**
```json
{
  "total": 2,
  "history": [
    {
      "version_id": "20260520_110000",
      "created_at": "2026-05-20T11:00:00",
      "markdown_result": "## V3.2\n\n### 1. ...",
      "trigger": "llm_reprocess"
    },
    {
      "version_id": "20260520_103000",
      "created_at": "2026-05-20T10:30:00",
      "markdown_result": "## V3.2\n\n### 1. ...",
      "trigger": "first_parse"
    }
  ]
}
```

---

## 目录职责说明

### async_fetcher_ext/ 浏览器插件扩展

| 文件 | 职责 |
|------|------|
| `manifest.json` | MV3 配置：新增权限声明、host_permissions、content_scripts 匹配规则 |
| `content_scripts/tencent_doc.js` | 腾讯文档：复用 AsyncFetcher 已有实现获取链接；新增文件勾选 + 下载功能 |
| `content_scripts/mockplus.js` | 摹客：集成 SingleFile 捕获完整网页 HTML；新增 HTML 下载功能；上传到服务端 |
| `content_scripts/zentao.js` | 禅道：获取需求列表/详情，推送需求文本到服务端 |
| `background/background.js` | Service Worker：消息路由（content_script ↔ 服务端）、上传队列管理、重试逻辑 |
| `popup/popup.html` | 功能入口：采集 / 手工上传 / 管理后台链接 |
| `popup/popup.js` | 采集触发、手工上传、推送、历史管理 |

### server/ 服务端

| 文件 | 职责 |
|------|------|
| `main.py` | FastAPI 路由：`/`、`/health`、`/api/upload`、`/api/admin/*`；CORS + Token 中间件 |
| `config.py` | 环境变量管理：`LLM_*`、`PLUGIN_TOKEN`、`FILE_STORE_DIR`、`FILE_RETENTION_DAYS` |
| `models.py` | Pydantic 模型：`UploadRequest`、`UploadResponse`、`ConversionRecord` |
| `parsers/tencent_doc_parser.py` | 解析 .docx（python-docx）、.pdf（pdfplumber）、纯文本；支持 URL 下载 |
| `parsers/html_parser.py` | 解析完整网页 HTML；提取 Axure data.xml（内嵌或引用）|
| `llm/client.py` | LLM 调用封装（OpenAI 兼容格式）；Markdown 格式输出；3 次重试 + 降级；版本号抽取 |
| `admin/auth.py` | AsyncTest 用户体系登录验证 |
| `admin/routes.py` | 管理后台路由：转换队列、上传文件选择列表、评分、重新转换、历史版本、编辑记录 |
| `file_store/storage.py` | 上传文件暂存管理：保存、定期清理 |

---

## 配置项说明

| 环境变量 | 默认值 | 说明 |
|-----------|---------|------|
| `LLM_BASE_URL` | `https://api.openai.com/v1` | 公司 LLM 平台 URL（需兼容 OpenAI Chat Completions 格式）|
| `LLM_API_KEY` | | LLM API Key |
| `LLM_MODEL` | `qwen-turbo` | 使用的模型 ID |
| `LLM_TEMPERATURE` | `0.3` | 温度参数（越低越稳定）|
| `LLM_TIMEOUT` | `120` | 请求超时（秒）|
| `PLUGIN_TOKEN` | `req-sniffer-2026` | 插件与服务端通信 Token |
| `HOST` | `0.0.0.0` | 服务端监听地址 |
| `PORT` | `8000` | 服务端监听端口 |
| `CORS_ORIGINS` | `*` | CORS 允许的来源 |
| `FILE_STORE_DIR` | `./data/uploads` | 上传文件暂存目录 |
| `FILE_RETENTION_DAYS` | `7` | 文件保留天数（超过自动删除）|
| `ASYNCTEST_AUTH_URL` | | AsyncTest 用户体系登录验证 URL |

---

## 移除项说明

以下内容在前期设计中包含，但根据评审意见已**移除**，不再纳入开发范围：

| 移除项 | 原因 | 替代方案 |
|--------|------|----------|
| 独立浏览器插件开发 | 基于 AsyncFetcher 扩展实现 | 在 AsyncFetcher 上新增功能 |
| KnowledgeBase 抽象 / JsonFileKB / CompanyKB | 改为人工复制到知识库 | 管理后台展示结果，人工手动复制 |
| 状态 confirmed / rejected | 改为对转换结果评分 | 1~5 星评分体系 |
| 版本号内嵌在 Markdown 中 | 抽取为独立字段 | `ConversionRecord.version` 字段 |
| 本地提取兜底（DOM 读取 / API 响应拦截） | 不可靠，统一走服务端解析 | CDN 下载链接 + SingleFile 完整网页上传 |
| data.xml 拦截（摹客快速路径） | 依赖网络拦截，不稳定 | SingleFile 完整网页捕获 |
| 向量数据库（Milvus/Qdrant） | 公司已有成熟知识库，无需自建 | 人工复制到公司知识库 |
| 腾讯文档 OAuth 2.0 | 申请门槛高，确认不申请 | 复用 AsyncFetcher 已有实现 |
