"""
管理后台路由
提供转换队列管理、评分、历史版本等 Web API。
管理后台前端页面可使用 Jinja2 模板或独立 SPA。
"""

from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from datetime import datetime
from typing import Optional

from models import ScoreRequest, EditRequest, ConversionRecord
from llm.client import extract_version

router = APIRouter(prefix="/api/admin", tags=["管理后台 API"])


# ── 依赖注入：获取转换队列（从 main.py 导入）────

def _get_queue() -> dict[str, ConversionRecord]:
    from main import _conversion_queue
    return _conversion_queue


def _get_record(record_id: str) -> ConversionRecord:
    queue = _get_queue()
    record = queue.get(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


# ── 页面路由 ──────────────────────

page_router = APIRouter(tags=["管理后台页面"])


@page_router.get("/admin", response_class=HTMLResponse)
async def admin_page():
    """管理后台主页（重定向到队列页面）"""
    return """
    <html><head><meta http-equiv="refresh" content="0;url=/admin/queue"></head>
    <body><p>正在跳转到管理后台...</p></body></html>
    """


@page_router.get("/admin/queue", response_class=HTMLResponse)
async def queue_page():
    """转换队列页面"""
    return _render_queue_page()


@page_router.get("/admin/login", response_class=HTMLResponse)
async def login_page():
    """登录页面"""
    return """
    <!DOCTYPE html>
    <html><head><title>需求嗅探 - 管理后台登录</title>
    <style>
        body { font-family: "Microsoft YaHei", sans-serif; max-width: 400px; margin: 100px auto; padding: 20px; }
        .card { border: 1px solid #ddd; border-radius: 8px; padding: 24px; background: #fafafa; }
        h2 { color: #1F4E79; margin-top: 0; }
        input[type=text], input[type=password] { width: 100%; padding: 8px; margin: 8px 0; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; }
        button { width: 100%; padding: 10px; background: #1F4E79; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 14px; }
        button:hover { background: #2F5496; }
        .msg { color: red; font-size: 12px; margin-top: 8px; }
    </style></head>
    <body>
    <div class="card">
        <h2>需求嗅探 - 管理后台</h2>
        <p>使用 AsyncTest 账号登录</p>
        <input type="text" id="username" placeholder="用户名" />
        <input type="password" id="token" placeholder="Token / 密码" />
        <button onclick="doLogin()">登 录</button>
        <div class="msg" id="msg"></div>
    </div>
    <script>
        function doLogin() {
            const token = document.getElementById('token').value;
            fetch('/api/admin/login', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({token: token})
            }).then(r => r.json()).then(d => {
                if (d.ok) { window.location.href = '/admin/queue'; }
                else { document.getElementById('msg').textContent = d.message || '登录失败'; }
            }).catch(e => { document.getElementById('msg').textContent = '网络错误'; });
        }
    </script>
    </body></html>
    """


# ── 登录 API ──────────────────────

@router.post("/login")
async def login(token: str = ""):
    """AsyncTest 用户登录验证"""
    from admin.auth import verify_token
    user = await verify_token(token)
    if not user:
        return {"ok": False, "message": "认证失败"}
    return {"ok": True, "username": user.get("username", ""), "message": "登录成功"}


# ── 队列管理 API ──────────────────

@router.get("/pending")
async def get_pending(
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """获取转换队列列表（支持状态过滤）"""
    queue = _get_queue()
    records = list(queue.values())

    if status:
        records = [r for r in records if r.status == status]

    # 按上传时间倒序
    records.sort(key=lambda r: r.uploaded_at, reverse=True)

    total = len(records)
    items = records[offset: offset + limit]

    return {
        "total": total,
        "records": [
            {
                "id": r.id,
                "source_type": r.source_type,
                "title": r.title,
                "uploaded_at": r.uploaded_at,
                "status": r.status,
                "version": r.version,
                "score": r.score,
                "llm_history_len": len(r.llm_history),
                "edit_history_len": len(r.edit_history),
            }
            for r in items
        ],
    }


@router.get("/preview/{record_id}")
async def preview(record_id: str):
    """获取某条目的 Markdown 结果"""
    record = _get_record(record_id)
    return {
        "id": record.id,
        "title": record.title,
        "source_type": record.source_type,
        "version": record.version,
        "status": record.status,
        "score": record.score,
        "markdown_result": record.markdown_result,
        "uploaded_at": record.uploaded_at,
        "reviewer": record.reviewer,
        "reviewed_at": record.reviewed_at,
    }


@router.post("/score/{record_id}")
async def score(record_id: str, req: ScoreRequest):
    """对转换结果评分（1~5 星）"""
    record = _get_record(record_id)
    if not record.llm_done:
        raise HTTPException(status_code=400, detail="LLM 尚未完成提取，无法评分")

    record.score = req.score
    record.reviewer = req.reviewer
    record.reviewed_at = datetime.now().isoformat()

    return {"ok": True, "message": f"评分已保存：{req.score} 星"}


@router.post("/reprocess/{record_id}")
async def reprocess(record_id: str):
    """重新触发 LLM 提取（保留历史版本）"""
    import asyncio
    record = _get_record(record_id)

    # 保存当前结果到历史
    if record.markdown_result:
        record.llm_history.append(record.markdown_result)

    # 重置 LLM 状态
    record.llm_done = False
    record.status = "parsed"
    record.markdown_result = None
    record.version = None

    # 触发重新处理
    from main import process_record
    asyncio.create_task(process_record(record))

    return {"ok": True, "message": "已重新提取，历史版本已保存"}


@router.get("/history/{record_id}")
async def get_llm_history(record_id: str):
    """获取 LLM 转换历史版本列表"""
    record = _get_record(record_id)
    return {
        "total": len(record.llm_history),
        "history": [
            {"index": i, "markdown_result": md, "trigger": "llm_reprocess"}
            for i, md in enumerate(record.llm_history)
        ],
    }


@router.post("/edit/{record_id}")
async def edit(record_id: str, req: EditRequest):
    """手动编辑 Markdown 结果（自动保存编辑记录）"""
    record = _get_record(record_id)

    # 保存当前结果到编辑历史
    if record.markdown_result:
        record.edit_history.append(record.markdown_result)

    # 更新结果
    record.markdown_result = req.markdown
    record.version = extract_version(req.markdown)

    return {"ok": True, "message": "编辑已保存", "version": record.version}


@router.get("/edit-history/{record_id}")
async def get_edit_history(record_id: str):
    """获取手动编辑历史记录列表"""
    record = _get_record(record_id)
    return {
        "total": len(record.edit_history),
        "history": [
            {"index": i, "markdown_result": md}
            for i, md in enumerate(record.edit_history)
        ],
    }


# ── 辅助：渲染队列页面 HTML ──────────

def _render_queue_page() -> str:
    return """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <title>需求嗅探 - 管理后台</title>
        <style>
            * { box-sizing: border-box; }
            body { font-family: "Microsoft YaHei", sans-serif; margin: 0; background: #f5f5f5; }
            .header { background: #1F4E79; color: white; padding: 12px 24px; display: flex; justify-content: space-between; align-items: center; }
            .header h1 { margin: 0; font-size: 18px; }
            .container { max-width: 1200px; margin: 16px auto; padding: 0 16px; }
            .toolbar { display: flex; gap: 8px; margin-bottom: 16px; align-items: center; }
            .toolbar select, .toolbar button { padding: 6px 12px; border-radius: 4px; border: 1px solid #ccc; }
            .toolbar button { background: #2F5496; color: white; border: none; cursor: pointer; }
            table { width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
            th { background: #2F5496; color: white; padding: 10px 12px; text-align: left; font-size: 13px; }
            td { padding: 10px 12px; border-bottom: 1px solid #eee; font-size: 13px; }
            tr:hover { background: #f0f4ff; }
            .badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; }
            .badge-uploaded { background: #DAEEF3; color: #1F4E79; }
            .badge-parsed { background: #FFEB9C; color: #7F6003; }
            .badge-llm_done { background: #C6EFCE; color: #006100; }
            .stars { color: #FFB800; font-size: 16px; letter-spacing: 2px; }
            .actions button { padding: 3px 8px; margin-right: 4px; border-radius: 3px; border: 1px solid #ccc; cursor: pointer; font-size: 11px; }
            .actions .btn-preview { background: #E9EDF5; }
            .actions .btn-reprocess { background: #FFEB9C; }
            .actions .btn-score { background: #C6EFCE; }
            .modal-overlay { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 100; }
            .modal { position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); background: white; padding: 24px; border-radius: 8px; width: 80%; max-width: 800px; max-height: 80vh; overflow-y: auto; z-index: 101; }
            .modal h2 { margin-top: 0; color: #1F4E79; }
            .modal pre { background: #f5f5f5; padding: 12px; border-radius: 4px; overflow-x: auto; font-size: 13px; line-height: 1.5; }
            .modal .close-btn { position: absolute; top: 12px; right: 16px; font-size: 20px; cursor: pointer; border: none; background: none; }
            .empty { text-align: center; padding: 40px; color: #999; }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>需求嗅探 - 管理后台</h1>
            <span>转换队列</span>
        </div>
        <div class="container">
            <div class="toolbar">
                <select id="statusFilter" onchange="loadQueue()">
                    <option value="">全部状态</option>
                    <option value="uploaded">已上传</option>
                    <option value="parsed">已解析</option>
                    <option value="llm_done">LLM 完成</option>
                </select>
                <button onclick="loadQueue()">刷新</button>
            </div>
            <table>
                <thead>
                    <tr>
                        <th>ID</th><th>标题</th><th>来源</th><th>版本</th><th>状态</th><th>评分</th><th>上传时间</th><th>操作</th>
                    </tr>
                </thead>
                <tbody id="queueBody"></tbody>
            </table>
        </div>

        <div class="modal-overlay" id="previewOverlay" onclick="closePreview()">
            <div class="modal" onclick="event.stopPropagation()">
                <button class="close-btn" onclick="closePreview()">&times;</button>
                <h2 id="previewTitle"></h2>
                <pre id="previewContent"></pre>
            </div>
        </div>

        <script>
            async function loadQueue() {
                const status = document.getElementById('statusFilter').value;
                const url = '/api/admin/pending?limit=100' + (status ? '&status=' + status : '');
                const resp = await fetch(url);
                const data = await resp.json();
                const tbody = document.getElementById('queueBody');
                if (!data.records || data.records.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="8" class="empty">暂无记录</td></tr>';
                    return;
                }
                tbody.innerHTML = data.records.map(r => `
                    <tr>
                        <td>${r.id.substring(0,15)}</td>
                        <td>${r.title || '-'}</td>
                        <td>${r.source_type}</td>
                        <td>${r.version || '-'}</td>
                        <td><span class="badge badge-${r.status}">${r.status}</span></td>
                        <td class="stars">${r.score ? '★'.repeat(r.score) + '☆'.repeat(5-r.score) : '-'}</td>
                        <td>${r.uploaded_at ? r.uploaded_at.substring(0,16) : '-'}</td>
                        <td class="actions">
                            <button class="btn-preview" onclick="preview('${r.id}')">预览</button>
                            ${r.status === 'llm_done' ? `<button class="btn-score" onclick="score('${r.id}')">评分</button>` : ''}
                            ${r.status === 'llm_done' ? `<button class="btn-reprocess" onclick="reprocess('${r.id}')">重转</button>` : ''}
                        </td>
                    </tr>
                `).join('');
            }

            async function preview(id) {
                const resp = await fetch('/api/admin/preview/' + id);
                const data = await resp.json();
                document.getElementById('previewTitle').textContent = data.title + (data.version ? ' (' + data.version + ')' : '');
                document.getElementById('previewContent').textContent = data.markdown_result || '(无结果)';
                document.getElementById('previewOverlay').style.display = 'block';
            }

            function closePreview() {
                document.getElementById('previewOverlay').style.display = 'none';
            }

            async function score(id) {
                const s = prompt('请输入评分（1~5）：', '4');
                if (!s) return;
                const score = parseInt(s);
                if (score < 1 || score > 5) { alert('评分范围 1~5'); return; }
                await fetch('/api/admin/score/' + id, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({score: score, reviewer: 'admin'}) });
                loadQueue();
            }

            async function reprocess(id) {
                if (!confirm('确定重新转换？当前结果将保存到历史版本。')) return;
                await fetch('/api/admin/reprocess/' + id, { method: 'POST' });
                loadQueue();
            }

            loadQueue();
        </script>
    </body>
    </html>
    """
