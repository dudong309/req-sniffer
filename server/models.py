"""
Pydantic 请求 / 响应 / 数据模型
"""

from pydantic import BaseModel, Field
from typing import Optional


# ── 上传请求（JSON 推送方式）────────────────────

class UploadJsonRequest(BaseModel):
    """插件推送 CDN 链接或纯文本的请求体"""

    source_type: str = Field(
        ...,
        description="来源类型：tencent_doc | mockplus_axure | zentao_requirement | manual_upload"
    )
    title: str = Field("", description="文档标题")
    download_url: str = Field("", description="CDN 下载链接（腾讯文档时使用）")
    file_id: str = Field("", description="腾讯文档 fileId")
    url: str = Field("", description="来源页面 URL")
    content: str = Field("", description="纯文本内容（禅道需求时使用）")


# ── 上传响应 ─────────────────────────

class UploadResponse(BaseModel):
    ok: bool = True
    record_id: str = ""
    message: str = ""


# ── 转换记录（核心数据模型）────────────────

class ConversionRecord(BaseModel):
    """一条转换队列记录"""

    id: str = Field(..., description="唯一 ID（时间戳格式）")
    source_type: str = Field(
        ..., description="tencent_doc / mockplus_axure / zentao_requirement / manual_upload"
    )
    title: str = Field("", description="文档/需求标题")
    file_url: Optional[str] = Field(None, description="CDN 链接")
    file_path: Optional[str] = Field(None, description="服务端本地暂存路径")
    uploaded_at: str = Field("", description="上传时间")
    parsed: bool = Field(False, description="服务端是否已解析")
    llm_done: bool = Field(False, description="LLM 是否已提取")
    markdown_result: Optional[str] = Field(None, description="当前 Markdown 结果")
    version: Optional[str] = Field(None, description="从结果中自动抽取的版本号（如 V3.2）")
    score: Optional[int] = Field(None, description="评分（1~5），None 表示未评分")
    edit_history: list[str] = Field(default_factory=list, description="手动编辑历史（内容快照）")
    llm_history: list[str] = Field(default_factory=list, description="LLM 重新转换的历史版本")
    status: str = Field("uploaded", description="uploaded / parsed / llm_done")
    reviewer: Optional[str] = Field(None, description="评分人")
    reviewed_at: Optional[str] = Field(None, description="评分时间")


# ── 评分请求 ─────────────────────────

class ScoreRequest(BaseModel):
    score: int = Field(..., ge=1, le=5, description="评分（1~5 星）")
    reviewer: str = Field("", description="评分人")


# ── 编辑请求 ─────────────────────────

class EditRequest(BaseModel):
    markdown: str = Field(..., description="编辑后的 Markdown 内容")
    editor: str = Field("", description="编辑人")


# ── 退回请求 ─────────────────────────

class RejectRequest(BaseModel):
    reason: str = Field("", description="退回原因")
