"""
需求嗅探 - 服务端主入口
FastAPI 实现，负责接收 AsyncFetcher 插件推送的文件/链接，
解析后调用 LLM 提取需求条目（Markdown 格式），进入转换队列供管理后台评分确认。
人工复制最终结果到公司知识库。
"""

import asyncio
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import CORS_ORIGINS, HOST, PORT, FILE_STORE_DIR
from models import (
    UploadJsonRequest, UploadResponse, ConversionRecord,
    ScoreRequest, EditRequest,
)
from parsers.tencent_doc_parser import parse as parse_tencent_doc
from parsers.tencent_doc_parser import download_file
from parsers.html_parser import parse_html
from llm.client import get_llm_client
from llm.client import extract_version
from file_store.storage import save_upload, cleanup_old_files
from admin.routes import router as admin_api_router
from admin.routes import page_router as admin_page_router

# ── 转换队列（内存存储，生产环境可替换为数据库）────

_conversion_queue: dict[str, ConversionRecord] = {}


def _gen_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def _add_record(record: ConversionRecord):
    _conversion_queue[record.id] = record


def _get_record(record_id: str) -> Optional[ConversionRecord]:
    return _conversion_queue.get(record_id)


# ── FastAPI 初始化 ──────────────────

app = FastAPI(
    title="需求嗅探 - 服务端",
    version="2.0.0",
    description="接收 AsyncFetcher 插件推送的文件/链接，LLM 提取为 Markdown 格式需求条目，管理后台评分确认后人工复制到知识库",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["X-Plugin-Token", "Content-Type", "Authorization"],
)

# 注册管理后台路由
app.include_router(admin_api_router)
app.include_router(admin_page_router)


# ── 中间件：Token 校验 ───────────────

@app.middleware("http")
async def token_auth_middleware(request, call_next):
    # 放行路径
    open_paths = {"/", "/health", "/docs", "/openapi.json", "/redoc"}
    if request.url.path in open_paths or request.url.path.startswith("/admin") or request.url.path.startswith("/api/admin"):
        return await call_next(request)

    token = request.headers.get("X-Plugin-Token", "")
    from config import PLUGIN_TOKEN
    if token != PLUGIN_TOKEN:
        print(f"[WARN] Token 校验失败：{token[:10]}...来自 {request.client}")

    return await call_next(request)


# ── 异步处理：解析 + LLM 提取 ──────────

async def process_record(record: ConversionRecord):
    """
    后台异步执行：解析文件 → LLM 提取 → 更新队列状态
    """
    try:
        # Step 1: 解析文件
        if record.source_type == "tencent_doc" and record.file_url:
            # 腾讯文档：下载 CDN 文件 → 解析
            local_path = download_file(record.file_url)
            try:
                result = parse_tencent_doc(local_path, is_url=False)
                llm_input = result.get("flat_text", "")
            finally:
                if os.path.exists(local_path):
                    os.unlink(local_path)
        elif record.file_path and os.path.exists(record.file_path):
            # 本地暂存文件：根据后缀选择解析器
            suffix = Path(record.file_path).suffix.lower()
            if suffix == ".html" or record.source_type == "mockplus_axure":
                with open(record.file_path, "r", encoding="utf-8", errors="ignore") as f:
                    html_content = f.read()
                result = parse_html(html_content)
                llm_input = result.get("flat_text", "")
            elif suffix in (".docx", ".pdf", ".txt"):
                result = parse_tencent_doc(record.file_path, is_url=False)
                llm_input = result.get("flat_text", "")
            else:
                with open(record.file_path, "r", encoding="utf-8", errors="ignore") as f:
                    llm_input = f.read()
        elif record.source_type == "zentao_requirement" and not record.file_path:
            # 禅道需求：纯文本直接透传
            llm_input = ""
            # 从 record 的 title 或其他字段中获取文本
            # （禅道需求通过 upload JSON 接口传入 content 字段）
        else:
            llm_input = ""

        # 更新状态为 parsed
        record.parsed = True
        record.status = "parsed"

        if not llm_input or not llm_input.strip():
            record.llm_done = True
            record.status = "llm_done"
            record.markdown_result = "## V0.0\n\n### 1. 未提取到有效内容\n- **涉及接口**：无\n- **所属模块**：无\n- **功能**：无\n- **角色**：无\n- **验收标准**：\n  1. 输入内容不包含可识别的需求信息\n"
            return

        # Step 2: LLM 提取
        llm_client = get_llm_client()
        stories_md = await llm_client.extract_user_stories(llm_input, record.source_type)

        # Step 3: 抽取版本号
        version = extract_version(stories_md)

        # 更新状态
        record.llm_done = True
        record.status = "llm_done"
        record.markdown_result = stories_md
        record.version = version

        print(f"[处理完成] {record.id} | 版本: {version} | 状态: llm_done")

    except Exception as e:
        print(f"[处理异常] {record.id}: {e}")
        record.status = "parsed"  # 标记为已解析但 LLM 失败
        record.parsed = True


# ── API 路由 ─────────────────────────

@app.get("/", tags=["健康检查"])
async def root():
    return {
        "service": "需求嗅探服务端",
        "version": "2.0.0",
        "status": "running",
        "queue_size": len(_conversion_queue),
    }


@app.get("/health", tags=["健康检查"])
async def health():
    """详细健康检查"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.post("/api/upload", response_model=UploadResponse, tags=["上传"])
async def upload_json(req: UploadJsonRequest):
    """
    JSON 推送方式：
    - 腾讯文档：推送 CDN download_url
    - 禅道需求：推送 content 纯文本
    """
    record_id = _gen_id()
    record = ConversionRecord(
        id=record_id,
        source_type=req.source_type,
        title=req.title,
        file_url=req.download_url or None,
        uploaded_at=datetime.now().isoformat(),
    )
    _add_record(record)

    # 如果是禅道需求，将 content 暂存
    if req.source_type == "zentao_requirement" and req.content:
        # 将纯文本保存为临时文件
        file_path = save_upload(req.content.encode("utf-8"), f"{record_id}_zentao.txt")
        record.file_path = file_path

    # 异步执行处理
    asyncio.create_task(process_record(record))

    return UploadResponse(
        ok=True,
        record_id=record_id,
        message="文件已接收，正在解析中",
    )


@app.post("/api/upload/file", response_model=UploadResponse, tags=["上传"])
async def upload_file(
    file: UploadFile = File(...),
    source_type: str = Form(...),
    title: str = Form(""),
    url: str = Form(""),
):
    """
    文件上传方式（multipart/form-data）：
    - 摹客 SingleFile HTML 文件
    - 手工上传本地文件
    """
    content = await file.read()
    filename = file.filename or "upload.tmp"

    # 保存到暂存目录
    file_path = save_upload(content, filename)

    record_id = _gen_id()
    record = ConversionRecord(
        id=record_id,
        source_type=source_type,
        title=title or filename,
        file_path=file_path,
        uploaded_at=datetime.now().isoformat(),
    )
    _add_record(record)

    # 异步执行处理
    asyncio.create_task(process_record(record))

    return UploadResponse(
        ok=True,
        record_id=record_id,
        message="文件已接收，正在解析中",
    )


# ── 管理后台 API ─────────────────────

@app.get("/api/admin/pending", tags=["管理后台"])
async def get_pending_list(
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """获取转换队列列表（支持状态过滤）"""
    records = list(_conversion_queue.values())
    if status:
        records = [r for r in records if r.status == status]

    total = len(records)
    records = records[offset: offset + limit]

    return {
        "total": total,
        "records": [r.model_dump() for r in records],
    }


@app.get("/api/admin/upload-list", tags=["管理后台"])
async def get_upload_list():
    """获取未入队的上传文件列表（暂存目录中的文件）"""
    files = []
    if os.path.exists(FILE_STORE_DIR):
        for date_dir in sorted(os.listdir(FILE_STORE_DIR)):
            date_path = os.path.join(FILE_STORE_DIR, date_dir)
            if not os.path.isdir(date_path):
                continue
            for fname in sorted(os.listdir(date_path)):
                fpath = os.path.join(date_path, fname)
                fsize = os.path.getsize(fpath)
                files.append({
                    "filename": fname,
                    "path": fpath,
                    "size": fsize,
                    "date": date_dir,
                })
    return {"total": len(files), "files": files}


@app.post("/api/admin/add-to-queue", tags=["管理后台"])
async def add_to_queue(file_path: str, source_type: str = "manual_upload", title: str = ""):
    """将选中的文件加入转换队列"""
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    record_id = _gen_id()
    record = ConversionRecord(
        id=record_id,
        source_type=source_type,
        title=title or os.path.basename(file_path),
        file_path=file_path,
        uploaded_at=datetime.now().isoformat(),
    )
    _add_record(record)

    # 异步执行处理
    asyncio.create_task(process_record(record))

    return {"ok": True, "record_id": record_id, "message": "已加入转换队列"}


@app.get("/api/admin/preview/{record_id}", tags=["管理后台"])
async def preview_result(record_id: str):
    """获取某条目的 Markdown 结果"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {
        "id": record.id,
        "title": record.title,
        "version": record.version,
        "status": record.status,
        "markdown_result": record.markdown_result,
        "score": record.score,
    }


@app.post("/api/admin/score/{record_id}", tags=["管理后台"])
async def score_result(record_id: str, req: ScoreRequest):
    """对转换结果评分（1~5 星）"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if not record.llm_done:
        raise HTTPException(status_code=400, detail="LLM 尚未完成提取，无法评分")

    record.score = req.score
    record.reviewer = req.reviewer
    record.reviewed_at = datetime.now().isoformat()

    return {"ok": True, "message": f"评分已保存：{req.score} 星"}


@app.post("/api/admin/reprocess/{record_id}", tags=["管理后台"])
async def reprocess_result(record_id: str):
    """重新触发 LLM 提取（保留历史版本）"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    # 保存当前结果到历史
    if record.markdown_result:
        record.llm_history.append(record.markdown_result)

    # 重置 LLM 状态
    record.llm_done = False
    record.status = "parsed"
    record.markdown_result = None
    record.version = None

    # 异步重新处理
    asyncio.create_task(process_record(record))

    return {"ok": True, "message": "已重新提取，历史版本已保存"}


@app.get("/api/admin/history/{record_id}", tags=["管理后台"])
async def get_llm_history(record_id: str):
    """获取 LLM 转换历史版本列表"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {
        "total": len(record.llm_history),
        "history": [
            {"index": i, "markdown_result": md}
            for i, md in enumerate(record.llm_history)
        ],
    }


@app.post("/api/admin/edit/{record_id}", tags=["管理后台"])
async def edit_result(record_id: str, req: EditRequest):
    """手动编辑 Markdown 结果（自动保存编辑记录）"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    # 保存当前结果到编辑历史
    if record.markdown_result:
        record.edit_history.append(record.markdown_result)

    # 更新结果
    record.markdown_result = req.markdown
    # 重新抽取版本号
    record.version = extract_version(req.markdown)

    return {"ok": True, "message": "编辑已保存", "version": record.version}


@app.get("/api/admin/edit-history/{record_id}", tags=["管理后台"])
async def get_edit_history(record_id: str):
    """获取手动编辑历史记录列表"""
    record = _get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {
        "total": len(record.edit_history),
        "history": [
            {"index": i, "markdown_result": md}
            for i, md in enumerate(record.edit_history)
        ],
    }


# ── 启动时清理过期文件 ──────────────

@app.on_event("startup")
async def startup_cleanup():
    deleted = cleanup_old_files()
    if deleted:
        print(f"[启动] 已清理 {deleted} 个过期上传目录")


# ── 启动入口 ────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=HOST,
        port=PORT,
        reload=True,
    )
