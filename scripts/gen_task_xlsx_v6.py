#!/usr/bin/env python3
"""
需求嗅探系统 — 任务分工表生成脚本 (v6)
依据 docs/design_and_tasks.md 评审修改后版本生成
输出：/workspace/req-sniffer/需求嗅探系统_任务分工表.xlsx
"""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = Workbook()
ws = wb.active
ws.title = "任务分工表"

# ── 颜色（直接用 PatternFill 对象，避免保存时校验失败）───
FILL_HEADER  = PatternFill(fill_type="solid", start_color="FF1F4E79", end_color="FF1F4E79")
FILL_PHASE   = PatternFill(fill_type="solid", start_color="FF2F5496", end_color="FF2F5496")
FILL_ODD    = PatternFill(fill_type="solid", start_color="FFD6E4F0", end_color="FFD6E4F0")
FILL_EVEN   = PatternFill(fill_type="solid", start_color="FFE9EDF5", end_color="FFE9EDF5")
FILL_SUB    = PatternFill(fill_type="solid", start_color="FFF2F2F2", end_color="FFF2F2F2")
FILL_DONE   = PatternFill(fill_type="solid", start_color="FFC6EFCE", end_color="FFC6EFCE")
FILL_DOING  = PatternFill(fill_type="solid", start_color="FFFFEB9C", end_color="FFFFEB9C")
FILL_TODO   = PatternFill(fill_type="solid", start_color="FFDAEEF3", end_color="FFDAEEF3")
FILL_RISK_H = PatternFill(fill_type="solid", start_color="FFFFD7D7", end_color="FFFFD7D7")
FILL_RISK_M = PatternFill(fill_type="solid", start_color="FFFFEB9C", end_color="FFFFEB9C")
FILL_RISK_L = PatternFill(fill_type="solid", start_color="FFC6EFCE", end_color="FFC6EFCE")
FILL_DEP    = PatternFill(fill_type="solid", start_color="FFFFF2CC", end_color="FFFFF2CC")

FONT_HEADER  = Font(bold=True, color="FFFFFFFF", size=11, name="微软雅黑")
FONT_PHASE   = Font(bold=True, color="FFFFFFFF", size=11, name="微软雅黑")
FONT_NORMAL  = Font(size=10, name="微软雅黑")
FONT_BOLD_W  = Font(bold=True, color="FFFFFFFF", size=14, name="微软雅黑")

ALIGN_CC = Alignment(horizontal="center", vertical="center")
ALIGN_LC  = Alignment(horizontal="left",   vertical="center")
ALIGN_LT  = Alignment(horizontal="left",   vertical="top",    wrap_text=True)
ALIGN_CC_W = Alignment(horizontal="center", vertical="center", wrap_text=True)

THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"),  bottom=Side(style="thin")
)

def sc(row, col, value, font=None, fill=None, alignment=None):
    c = ws.cell(row=row, column=col, value=value)
    if font:       c.font      = font
    if fill:       c.fill      = fill
    if alignment:  c.alignment = alignment
    c.border = THIN_BORDER
    return c

# ── 列定义 ────────────────────────────
COLUMNS = [
    ("阶段",       12),
    ("Task 编号", 12),
    ("任务名称",   28),
    ("子任务明细", 44),
    ("难度",       8),
    ("负责人",     12),
    ("状态",       10),
    ("依赖 Task", 16),
    ("风险",       8),
    ("备注",       30),
]

# ── 任务数据 ────────────────────────────
# (阶段文字, task_id, 任务名称, 子任务明细, 难度★, 负责人, 状态, 依赖, 风险, 备注)
# 阶段文字为 "" → 延续上一阶段（不新建合并单元格）

DATA = [
    # =========================================================================
    # 前置预研
    # =========================================================================
    ("前置预研\nTask 0",
     "Task 0", "技术预研与对齐",
     "0.1 确认公司 LLM 统一平台 API 格式（URL / 鉴权 / 模型列表 / OpenAI 兼容性）\n"
     "0.2 确认 AsyncFetcher 现有实现中腾讯文档获取链接的具体接口和方式\n"
     "0.3 确认 SingleFile 核心库能否集成到 AsyncFetcher content_script\n"
     "0.4 确认 AsyncTest 用户体系登录接口（URL / Token 校验方式）\n"
     "0.5 确认禅道需求页面 DOM 结构（便于编写 zentao.js 抓取脚本）\n"
     "0.6 确认公司知识库手动复制流程（转换结果输出格式要求）\n"
     "0.7 填写 TECH_RESEARCH.md，记录以上确认结果（Task 0 交付物）",
     "★★", "全员", "🔄 进行中",
     "", "高",
     "Task 0 全部完成前，Task 2/3/4/5 的部分子任务需暂停等待"),

    # =========================================================================
    # 阶段一：服务端核心
    # =========================================================================
    ("阶段一\n服务端核心",
     "Task 1", "服务端项目初始化 + 配置管理",
     "1.1 搭建 FastAPI 项目骨架（main.py / config.py / models.py / requirements.txt）\n"
     "1.2 实现 config.py：覆盖 LLM_ / PLUGIN_TOKEN / FILE_STORE_* 三类配置项\n"
     "1.3 实现 CORS 中间件 + Token 校验中间件（PLUGIN_TOKEN）\n"
     "1.4 实现 GET / 和 GET /health 接口（健康检查，检查 LLM 连通性）\n"
     "1.5 实现 file_store/storage.py：文件暂存管理（保存 + 定期清理）\n"
     "1.6 编写 README.md（服务端启动说明、环境变量说明）",
     "★★", "后端", "⬜ 待开始",
     "Task 0", "低",
     "config.py 中 FILE_STORE_DIR 默认 ./data/uploads；定期清理依赖 cron 或启动时触发"),

    ("",
     "Task 2", "腾讯文档文件解析器（TencentDocParser）",
     "2.1 实现 parsers/tencent_doc_parser.py：入口函数 parse(file_path, file_type)\n"
     "2.2 .docx 解析：python-docx 提取段落文本 + 表格内容，保留基本结构\n"
     "2.3 .pdf 解析：pdfplumber 按页提取文字并拼接\n"
     "2.4 纯文本解析：直接透传\n"
     "2.5 编写单元测试（用样本 .docx / .pdf / .txt 文件验证）",
     "★★", "后端", "⬜ 待开始",
     "Task 1", "中",
     "输出格式：flat_text 字符串，供 LLM 使用；与 Task 4 对齐"),

    ("",
     "Task 3", "完整网页 HTML 解析器（HtmlParser）",
     "3.1 实现 parsers/html_parser.py：入口函数 parse_html(file_path)\n"
     "3.2 解析 SingleFile 输出的完整网页 HTML\n"
     "3.3 提取 Axure data.xml：从 <script> 标签或网络引用中解析 pages / notes / widgets\n"
     "3.4 实现 flat_text 拼接逻辑（格式化输出供 LLM 使用）\n"
     "3.5 编写单元测试（用样本 HTML 文件验证）",
     "★★", "后端", "⬜ 待开始",
     "Task 1", "中",
     "与 Task 8 输出格式对齐；Task 0.3 完成后启动"),

    ("",
     "Task 4", "LLM 需求条目提取（LLMClient）",
     "4.1 实现 llm/client.py：LLMClient 类（封装 httpx.AsyncClient，OpenAI 兼容格式）\n"
     "4.2 编写 System Prompt：需求提取专家角色，输出自定义 Markdown 格式\n"
     "     字段：标题 / 涉及接口 / 所属模块 / 功能 / 角色 / 验收标准，保留版本号\n"
     "4.3 实现 call_llm(text) -> markdown_str：调用 LLM，解析响应\n"
     "4.4 实现版本号抽取函数：从 LLM 输出 Markdown 中自动提取版本号（如 V3.2）\n"
     "4.5 实现降级逻辑：LLM 调用失败 → 返回原始文本（标记 needs_llm_retry）\n"
     "4.6 对接公司统一 LLM 平台，验证连通性（依赖 Task 0.1）\n"
     "4.7 编写单元测试（Mock LLM 响应）",
     "★★", "后端", "⬜ 待开始",
     "Task 2 / Task 3", "高",
     "⚠️ 若 LLM 平台格式与 OpenAI 不兼容，此 Task 工时 +1 人天"),

    ("",
     "Task 5", "主接口联调 + 文件暂存管理",
     "5.1 实现 POST /api/upload 接口（接收 CDN 链接 JSON 或 HTML 文件 multipart 或纯文本）\n"
     "5.2 实现文件暂存逻辑：调用 file_store/storage.py 保存上传文件到本地\n"
     "5.3 实现 GET /api/admin/pending 接口（获取转换队列列表，分页）\n"
     "5.4 实现转换异步执行：文件上传后入队，后台执行解析 → LLM 提取\n"
     "5.5 编写端到端验证脚本 test_server.py（腾讯文档 / 摹客 / 禅道三条路径）",
     "★★", "后端", "⬜ 待开始",
     "Task 1 / 2 / 3 / 4", "中",
     "知识库写入器已移除；转换结果由人工复制到知识库"),

    # =========================================================================
    # 阶段二：管理后台（对接 AsyncTest 用户体系）
    # =========================================================================
    ("阶段二\n管理后台",
     "Task 6", "管理后台开发（登录 + 转换队列 + 评分）",
     "6.1 实现 admin/auth.py：对接 AsyncTest 用户体系登录验证\n"
     "6.2 在 models.py 中新增 ConversionRecord 数据模型（含 version / score / edit_history / llm_history 字段）\n"
     "6.3 实现 GET /admin/queue 页面（转换队列列表，含版本号列、状态过滤）\n"
     "6.4 实现 GET /api/admin/upload-list 接口（获取未入队的上传文件列表）\n"
     "6.5 实现 POST /api/admin/add-to-queue 接口（将选中文件加入转换队列）\n"
     "6.6 实现 GET /api/admin/preview/{id} 接口（获取某条目的 Markdown 结果）\n"
     "6.7 实现 POST /api/admin/score/{id} 接口（对转换结果评分 1~5 星）\n"
     "6.8 实现 POST /api/admin/reprocess/{id} 接口（重新触发 LLM 提取，保留历史版本）\n"
     "6.9 实现 GET /api/admin/history/{id} 接口（获取 LLM 转换历史版本列表）\n"
     "6.10 实现 POST /api/admin/edit/{id} 接口（手动编辑 Markdown 结果，自动保存编辑记录）\n"
     "6.11 实现 GET /api/admin/edit-history/{id} 接口（获取手动编辑历史记录列表）\n"
     "6.12 在 main.py 中注册管理后台路由（/admin/* 接口 + 登录页面）",
     "★★★", "后端 + 前端", "⬜ 待开始",
     "Task 5", "中",
     "Web UI 可用 Jinja2 模板或简单前端 SPA；可与阶段三并行开发"),

    # =========================================================================
    # 阶段三：AsyncFetcher 扩展功能
    # =========================================================================
    ("阶段三\nAsyncFetcher\n扩展",
     "Task 7", "AsyncFetcher 扩展初始化 + 腾讯文档功能增强",
     "7.1 在 AsyncFetcher 项目中新增 / 扩展 content_scripts/tencent_doc.js\n"
     "7.2 复用 AsyncFetcher 已有实现获取腾讯文档下载链接（无需重新开发）\n"
     "7.3 增加文件勾选功能：支持在腾讯文档页面勾选多个文件\n"
     "7.4 增加下载功能：将勾选的文件 CDN 直链推送到服务端 /api/upload\n"
     "7.5 在 Chrome 中加载扩展，手动验证腾讯文档页面能获取 CDN 链接并上传",
     "★★", "前端", "⬜ 待开始",
     "Task 2", "中",
     "复用 AsyncFetcher 已有逻辑，只做增量开发"),

    ("",
     "Task 8", "AsyncFetcher + SingleFile 集成（摹客）",
     "8.1 研究 SingleFile 核心 JS，提取可在 content_script 中调用的捕获逻辑\n"
     "8.2 将 SingleFile 核心库集成到 AsyncFetcher（放入 lib/singlefile/）\n"
     "8.3 实现 content_scripts/mockplus.js：调用 SingleFile 将当前页面保存为 HTML\n"
     "8.4 增加 HTML 下载功能：将捕获的 HTML 上传到服务端（multipart/form-data）\n"
     "8.5 在 Chrome 中加载扩展，手动验证摹客 Axure 原型页面能上传 HTML",
     "★★★", "前端", "⬜ 待开始",
     "Task 3", "高",
     "⚠️ SingleFile 能否集成到 AsyncFetcher 需 Task 0.3 确认"),

    ("",
     "Task 9", "禅道需求获取（新增）",
     "9.1 编写 content_scripts/zentao.js：注入禅道需求页面\n"
     "9.2 实现需求列表抓取：提取需求标题、描述、验收标准字段\n"
     "9.3 实现需求详情推送：将需求文本作为纯文本推送到服务端 /api/upload\n"
     "9.4 在 Chrome 中加载扩展，手动验证禅道页面能抓取需求并上传",
     "★★", "前端", "⬜ 待开始",
     "Task 4", "中",
     "依赖 Task 0.5 确认禅道页面 DOM 结构"),

    ("",
     "Task 10", "兜底手工上传功能（新增）+ Popup UI",
     "10.1 在 AsyncFetcher Popup 中增加「手工上传」入口（文件选择 <input type=file>）\n"
     "10.2 支持上传 .docx / .pdf / .html / .txt 文件\n"
     "10.3 实现通过 background.js 将选中的本地文件上传到服务端\n"
     "10.4 更新 popup/popup.html：增加采集 / 手工上传 / 管理后台链接三个入口\n"
     "10.5 更新 popup/popup.js：处理手工上传逻辑、展示上传结果",
     "★★", "前端", "⬜ 待开始",
     "Task 7 / 8 / 9", "低",
     "兜底方案：用户本地文件无法自动获取时的手动上传途径"),

    ("",
     "Task 11", "Background Service Worker + 上传队列管理",
     "11.1 实现 background/background.js：MV3 Service Worker 消息路由\n"
     "11.2 实现上传队列管理 + 失败重试逻辑（background.js）\n"
     "11.3 实现 content_script ↔ 服务端通信封装（统一使用 PLUGIN_TOKEN 鉴权）\n"
     "11.4 修复 MV3 兼容性问题（background 迁移、script 注入方式等）",
     "★★", "前端", "⬜ 待开始",
     "Task 7 / 8 / 9 / 10", "低",
     "background.js 是 MV3 Service Worker：不能使用 DOM API"),

    # =========================================================================
    # 阶段四：测试 + 部署 + 文档
    # =========================================================================
    ("阶段四\n测试+部署+文档",
     "Task 12", "集成测试 + Bug 修复",
     "12.1 编写端到端测试用例：腾讯文档（CDN 链接 → 解析 → LLM → 转换队列 → 评分）\n"
     "12.2 编写端到端测试用例：摹客（SingleFile HTML → 解析 → LLM → 转换队列 → 评分）\n"
     "12.3 编写端到端测试用例：禅道（需求文本 → LLM → 转换队列 → 评分）\n"
     "12.4 编写端到端测试用例：手工上传（本地文件 → 解析 → LLM → 转换队列 → 评分）\n"
     "12.5 测试管理后台完整流程：上传文件列表 → 入队 → 预览 → 评分 / 重新转换 / 查看历史版本\n"
     "12.6 测试异常场景：LLM 调用失败降级 / 服务端不可达 / CDN 下载失败 / HTML 上传失败\n"
     "12.7 修复测试过程中发现的 Bug\n"
     "12.8 浏览器兼容性测试（Chrome 最新版）",
     "★★", "测试", "⬜ 待开始",
     "Task 6 / 11", "中",
     "测试通过后标记 Task 1~11 为「✅ 已完成」"),

    ("",
     "Task 13", "部署脚本 + 文件清理 Cron",
     "13.1 编写服务端部署脚本（start.sh，使用 uvicorn + 环境变量）\n"
     "13.2 编写 Dockerfile（可选，若公司使用容器化部署）\n"
     "13.3 实现文件定期清理：在 start.sh 或 cron 中调用 file_store/storage.py 的 cleanup_old_files()\n"
     "13.4 配置公司现有监控平台接入（Prometheus / 云监控，按公司规范）",
     "★", "后端", "⬜ 待开始",
     "Task 5 / 12", "低",
     "监控接入方式需与公司运维团队确认"),

    ("",
     "Task 14", "用户文档 + 交付",
     "14.1 更新 README.md：完整的使用说明 + 配置说明 + API 接口文档\n"
     "14.2 编写「AsyncFetcher 扩展安装指引」（截图 + 步骤说明）\n"
     "14.3 编写「管理后台使用指引」（登录 + 队列管理 + 评分 + 历史版本）\n"
     "14.4 编写「服务端部署指引」（环境变量配置 + 启动命令 + 文件清理）\n"
     "14.5 整理交付清单（代码仓库地址 + 配置项清单 + 已知问题 + 待优化项）",
     "★", "测试 + 后端", "⬜ 待开始",
     "Task 13", "低",
     "最终交付目录：/workspace/req-sniffer/"),
]

# ═══════════════════════════════════════════════════════
# 写入 Excel
# ═══════════════════════════════════════════════════════

# 第 1 行：主标题
ws.merge_cells('A1:J1')
c = ws.cell(row=1, column=1, value="需求嗅探系统 — 开发任务分工表")
c.font      = FONT_BOLD_W
c.fill      = FILL_HEADER
c.alignment = ALIGN_CC_W
ws.row_dimensions[1].height = 30

# 第 2 行：列标题
for idx, (name, width) in enumerate(COLUMNS, start=1):
    ws.column_dimensions[get_column_letter(idx)].width = width
    c = ws.cell(row=2, column=idx, value=name)
    c.font      = FONT_HEADER
    c.fill      = FILL_HEADER
    c.alignment = ALIGN_CC
    c.border    = THIN_BORDER
ws.row_dimensions[2].height = 36

# 数据行
ROW = 3
phase_start = None

for data_idx, item in enumerate(DATA):
    phase, tid, tname, subtasks, diff, owner, status, dep, risk, remark = item

    lines   = subtasks.split('\n') if isinstance(subtasks, str) else [str(subtasks)]
    n_lines = max(len(lines), 1)
    row_h   = max(15 * n_lines + 6, 30)

    # 阶段列
    if phase:
        if phase_start is not None and ROW - 1 >= phase_start:
            ws.merge_cells(start_row=phase_start, start_column=1,
                          end_row=ROW - 1, end_column=1)
        phase_start = ROW
        c = ws.cell(row=ROW, column=1, value=phase)
        c.font      = FONT_PHASE
        c.fill      = FILL_PHASE
        c.alignment = ALIGN_CC
        c.border    = THIN_BORDER

    # 难度底色
    if diff == "★":
        diff_fill = FILL_EVEN
    elif diff == "★★":
        diff_fill = FILL_RISK_M
    elif diff == "★★★":
        diff_fill = FILL_RISK_H
    else:
        diff_fill = None

    # 状态底色
    if status == "✅ 已完成":
        stat_fill = FILL_DONE
    elif status == "🔄 进行中":
        stat_fill = FILL_DOING
    else:
        stat_fill = FILL_TODO

    # 风险底色
    if risk == "高":
        risk_fill = FILL_RISK_H
    elif risk == "中":
        risk_fill = FILL_RISK_M
    else:
        risk_fill = FILL_RISK_L

    # 任务行交替底色
    task_row_bg = FILL_ODD if (data_idx % 2 == 0) else FILL_EVEN

    # 各列写入
    # Task 编号
    c = ws.cell(row=ROW, column=2, value=tid)
    c.font = FONT_NORMAL; c.fill = task_row_bg; c.alignment = ALIGN_CC; c.border = THIN_BORDER

    # 任务名称
    c = ws.cell(row=ROW, column=3, value=tname)
    c.font = FONT_NORMAL; c.fill = task_row_bg; c.alignment = ALIGN_LC; c.border = THIN_BORDER

    # 子任务明细
    c = ws.cell(row=ROW, column=4, value=subtasks)
    c.font = FONT_NORMAL; c.fill = FILL_SUB; c.alignment = ALIGN_LT; c.border = THIN_BORDER

    # 难度
    c = ws.cell(row=ROW, column=5, value=diff)
    c.font = FONT_NORMAL; c.fill = diff_fill; c.alignment = ALIGN_CC; c.border = THIN_BORDER

    # 负责人
    c = ws.cell(row=ROW, column=6, value=owner)
    c.font = FONT_NORMAL; c.alignment = ALIGN_CC; c.border = THIN_BORDER

    # 状态
    c = ws.cell(row=ROW, column=7, value=status)
    c.font = FONT_NORMAL; c.fill = stat_fill; c.alignment = ALIGN_CC; c.border = THIN_BORDER

    # 依赖 Task
    c = ws.cell(row=ROW, column=8, value=dep)
    c.font = FONT_NORMAL; c.fill = FILL_DEP; c.alignment = ALIGN_LT; c.border = THIN_BORDER

    # 风险
    c = ws.cell(row=ROW, column=9, value=risk)
    c.font = FONT_NORMAL; c.fill = risk_fill; c.alignment = ALIGN_CC; c.border = THIN_BORDER

    # 备注
    c = ws.cell(row=ROW, column=10, value=remark)
    c.font = FONT_NORMAL; c.alignment = ALIGN_LT; c.border = THIN_BORDER

    ws.row_dimensions[ROW].height = row_h
    ROW += 1

# 最后一个阶段合并收尾
if phase_start is not None and ROW - 1 >= phase_start:
    ws.merge_cells(start_row=phase_start, start_column=1,
                  end_row=ROW - 1, end_column=1)

# 冻结窗格 + 自动筛选
ws.freeze_panes = ws.cell(row=3, column=1)
ws.auto_filter.ref = f"A2:J{ROW - 1}"

# 保存
output = "/workspace/req-sniffer/需求嗅探系统_任务分工表.xlsx"
wb.save(output)
print(f"已生成：{output}")
print(f"共 {ROW - 3} 行任务数据（含 {len([d for d in DATA if d[0]])} 个阶段分组）")
