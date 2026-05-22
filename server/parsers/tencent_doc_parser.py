"""
腾讯文档文件解析器
支持：.docx（python-docx）、.pdf（pdfplumber）、纯文本
"""

import os
import tempfile
import httpx
from pathlib import Path

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False


def download_file(url: str, timeout: int = 30) -> str:
    """
    从 CDN 链接下载文件，保存到临时目录，返回本地路径。
    """
    suffix = Path(url.split("?")[0]).suffix or ".tmp"
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="req_sniffer_")
    os.close(fd)

    with httpx.stream("GET", url, timeout=timeout) as resp:
        resp.raise_for_status()
        with open(path, "wb") as f:
            for chunk in resp.iter_bytes():
                f.write(chunk)

    return path


def parse_docx(file_path: str) -> str:
    """解析 .docx 文件，提取段落和表格文本"""
    if not HAS_DOCX:
        raise RuntimeError("未安装 python-docx，请执行 pip install python-docx")
    doc = Document(file_path)
    parts = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            parts.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            parts.append(" | ".join(cells))

    return "\n".join(parts)


def parse_pdf(file_path: str) -> str:
    """解析 .pdf 文件，按页提取文字"""
    if not HAS_PDFPLUMBER:
        raise RuntimeError("未安装 pdfplumber，请执行 pip install pdfplumber")
    parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                parts.append(text.strip())
    return "\n\n".join(parts)


def parse_plain_text(file_path: str) -> str:
    """读取纯文本文件"""
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise RuntimeError("无法识别文件编码")


def parse(file_path_or_url: str, is_url: bool = False) -> dict:
    """
    统一入口：
      - is_url=True  ：先下载 URL，再按后缀解析
      - is_url=False ：直接解析本地文件路径
    返回 {"flat_text": str, "meta": dict}
    """
    if is_url:
        file_path = download_file(file_path_or_url)
        cleanup = True
    else:
        file_path = file_path_or_url
        cleanup = False

    try:
        suffix = Path(file_path).suffix.lower()
        if suffix == ".docx":
            text = parse_docx(file_path)
        elif suffix == ".pdf":
            text = parse_pdf(file_path)
        else:
            text = parse_plain_text(file_path)

        meta = {
            "source":   "file",
            "file_path": file_path_or_url,
            "suffix":   suffix,
        }
        return {"flat_text": text, "meta": meta}
    finally:
        if cleanup and os.path.exists(file_path):
            os.unlink(file_path)
