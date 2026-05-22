"""
上传文件暂存管理
- 保存上传文件到本地目录（按日期分子目录）
- 定期清理超过保留天数的文件
"""

import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from config import FILE_STORE_DIR, FILE_RETENTION_DAYS


def _ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def save_upload(file_bytes: bytes, filename: str) -> str:
    """
    保存上传文件到暂存目录，按日期分子目录。
    返回保存后的绝对路径。
    """
    date_dir = datetime.now().strftime("%Y%m%d")
    dest_dir = os.path.join(FILE_STORE_DIR, date_dir)
    _ensure_dir(dest_dir)

    # 避免文件名冲突：加时间戳前缀
    ts = datetime.now().strftime("%H%M%S")
    safe_name = f"{ts}_{filename}"
    dest_path = os.path.join(dest_dir, safe_name)

    with open(dest_path, "wb") as f:
        f.write(file_bytes)

    return dest_path


def save_upload_from_temp(temp_path: str, filename: str) -> str:
    """
    将临时文件移动到暂存目录。
    返回保存后的绝对路径。
    """
    date_dir = datetime.now().strftime("%Y%m%d")
    dest_dir = os.path.join(FILE_STORE_DIR, date_dir)
    _ensure_dir(dest_dir)

    ts = datetime.now().strftime("%H%M%S")
    safe_name = f"{ts}_{filename}"
    dest_path = os.path.join(dest_dir, safe_name)

    shutil.move(temp_path, dest_path)
    return dest_path


def cleanup_old_files(retention_days: int | None = None) -> int:
    """
    清理超过保留天数的文件。
    返回删除的文件数量。
    """
    days = retention_days or FILE_RETENTION_DAYS
    cutoff = datetime.now() - timedelta(days=days)
    cutoff_dir = cutoff.strftime("%Y%m%d")

    if not os.path.exists(FILE_STORE_DIR):
        return 0

    deleted = 0
    for entry in sorted(os.listdir(FILE_STORE_DIR)):
        entry_path = os.path.join(FILE_STORE_DIR, entry)
        if not os.path.isdir(entry_path):
            continue
        # 目录名是日期格式 YYYYMMDD
        if entry < cutoff_dir:
            shutil.rmtree(entry_path)
            deleted += 1
            print(f"[file_store] 已清理过期目录：{entry_path}")

    return deleted


def get_file_size(file_path: str) -> int:
    """获取文件大小（字节）"""
    if os.path.exists(file_path):
        return os.path.getsize(file_path)
    return 0
