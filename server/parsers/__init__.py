"""
parsers 包入口
"""

from .tencent_doc_parser import parse as parse_file
from .html_parser import parse_html

__all__ = ["parse_file", "parse_html"]
