# 需求嗅探系统 — 完整交付文档

> 版本：v3.0.0
> 基于 AsyncFetcher 扩展实现，服务端 v2.0.0

---

## 一、项目概述

基于 **AsyncFetcher** 浏览器插件扩展，从**腾讯文档**、**摹客（Axure 原型）**和**禅道需求**自动采集需求内容，经 LLM 提取为**自定义 Markdown 格式**的需求条目，进入**转换队列**供管理后台评分确认，最终**人工复制**到公司知识库。

```
AsyncFetcher 扩展（Chrome MV3）         服务端（FastAPI v2.0.0）
┌───────────────────┐           ┌───────────────────────────────┐
│ 📄 腾讯文档        │── CDN →  │ POST /api/upload (JSON)        │
│   复用已有实现      │           │   → TencentDocParser           │
│   + 勾选/下载      │           │   → LLMClient → extract_version │
├───────────────────┤           │   → 转换队列（内存）            │
│ 🎨 摹客/Axure      │── HTML → │                                 │
│   SingleFile 捕获   │           │ POST /api/upload/file (multipart)│
│   + HTML 下载       │           │   → HtmlParser                  │
├───────────────────┤           │   → LLMClient → 转换队列        │
│ 📋 禅道需求        │── 文本 → │                                 │
│   需求列表/详情     │           │ POST /api/upload (JSON)         │
├───────────────────┤           │   → 纯文本透传 → LLM → 队列     │
│ 📁 手工上传        │── 文件 → │                                 │
│   .docx/.pdf/.html │           │ 管理后台 (/admin/queue)         │
└───────────────────┘           │   → 预览 / 评分 / 重新转换      │
                                 │   → 编辑记录 / 历史版本          │
                                 │   → 人工复制到知识库              │
                                 └───────────────────────────────┘
```

---

## 二、快速启动

### 2.1 服务端

```bash
cd server
pip install -r requirements.txt

# 配置 .env
cat > .env <<EOF
LLM_BASE_URL=https://<公司平台>/compatible/v1
LLM_API_KEY=<申请到的 Key>
LLM_MODEL=qwen-turbo
PLUGIN_TOKEN=req-sniffer-2026
ASYNCTEST_AUTH_URL=<AsyncTest 登录验证 URL>
FILE_STORE_DIR=./data/uploads
FILE_RETENTION_DAYS=7
EOF

python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问：

| 地址 | 说明 |
|------|------|
| `http://localhost:8000/` | 健康检查 |
| `http://localhost:8000/docs` | Swagger 接口文档 |
| `http://localhost:8000/admin/queue` | 管理后台（转换队列）|

### 2.2 浏览器插件

1. 打开 Chrome → `chrome://extensions/`
2. 开启「开发者模式」
3. 点击「加载已解压的扩展程序」→ 选择 `extension/` 目录
4. 插件图标出现在工具栏

---

## 三、核心变更（v3.0.0 vs v2.0.0）

| 项目 | v2.0.0 | v3.0.0（当前）|
|------|--------|---------------|
| 浏览器插件 | 独立 Chrome 插件 | **AsyncFetcher 扩展** |
| 腾讯文档 | 拦截下载接口 | 复用 AsyncFetcher + **勾选/下载** |
| 摹客 | 独立 SingleFile | AsyncFetcher **集成 SingleFile** + HTML 下载 |
| 禅道需求 | 无 | **新增**：需求列表/详情提取 |
| 手工上传 | 无 | **新增**：.docx/.pdf/.html/.txt |
| 管理后台登录 | 无认证 | **AsyncTest 用户体系** |
| 队列状态 | confirmed/rejected | **评分（1~5 星）** |
| 版本号 | 内嵌 Markdown | **抽取为独立字段** |
| LLM 重转 | 无历史 | **保留历史版本** |
| 编辑记录 | 无 | **自动保存编辑记录** |
| 知识库 | CompanyKB 自动写入 | **移除**，改为人工复制 |
| 文件存储 | 无说明 | **暂存本地 + 定期删除** |

---

## 四、API 接口

### POST /api/upload（JSON 推送）

腾讯文档 CDN 链接或禅道纯文本。

```json
{
  "source_type": "tencent_doc | zentao_requirement",
  "title": "汇票管理需求",
  "download_url": "https://cdn.docs.qq.com/...",
  "content": "禅道需求文本..."
}
```

### POST /api/upload/file（文件上传）

摹客 HTML 文件或手工上传。

```
POST /api/upload/file
Content-Type: multipart/form-data

file: <文件>
source_type: mockplus_axure | manual_upload
title: 汇票原型
```

### 管理后台 API

| 路由 | 方法 | 说明 |
|------|------|------|
| `/admin/queue` | GET | 转换队列页面 |
| `/admin/login` | GET | 登录页（AsyncTest 体系）|
| `/api/admin/pending` | GET | 获取转换队列列表 |
| `/api/admin/preview/{id}` | GET | 预览 Markdown 结果 |
| `/api/admin/score/{id}` | POST | 评分（1~5 星）|
| `/api/admin/reprocess/{id}` | POST | 重新触发 LLM 提取 |
| `/api/admin/history/{id}` | GET | LLM 转换历史版本 |
| `/api/admin/edit/{id}` | POST | 手动编辑 Markdown |
| `/api/admin/edit-history/{id}` | GET | 编辑历史记录 |

---

## 五、配置项

| 环境变量 | 默认值 | 说明 |
|-----------|---------|------|
| `LLM_BASE_URL` | `https://api.openai.com/v1` | 公司 LLM 平台 URL |
| `LLM_API_KEY` | | LLM API Key |
| `LLM_MODEL` | `qwen-turbo` | 模型 ID |
| `LLM_TEMPERATURE` | `0.3` | 温度参数 |
| `LLM_TIMEOUT` | `120` | 超时（秒）|
| `PLUGIN_TOKEN` | `req-sniffer-2026` | 插件 Token |
| `FILE_STORE_DIR` | `./data/uploads` | 上传文件暂存目录 |
| `FILE_RETENTION_DAYS` | `7` | 文件保留天数 |
| `ASYNCTEST_AUTH_URL` | | AsyncTest 登录验证 URL |

---

## 六、开发任务分工表

> **`需求嗅探系统_任务分工表.xlsx`**（由 `scripts/gen_task_xlsx_v6.py` 生成）

设计文档见：**`docs/design_and_tasks.md`**
