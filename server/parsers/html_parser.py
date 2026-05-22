"""
完整网页 HTML 解析器
用于解析 SingleFile 保存的完整网页 HTML，
提取 Axure data.xml 内容和页面结构化信息。
"""

import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Dict, List, Optional


# ── Axure data.xml 解析 ──────────────────────

def extract_axure_xml_from_html(html_content: str) -> Optional[str]:
    """
    从完整网页 HTML 中提取 Axure data.xml 内容。
    三种方式：
      1. 内嵌在 <script> 标签中的 XML 文本
      2. 通过 URL 引用的 data.xml（返回 URL，需另行下载）
      3. 直接内嵌 XML 片段
    """
    # 方式 1：查找 <script> 标签中包含 Axure XML 的内容
    script_pattern = re.compile(
        r"<script[^>]*>(.*?)</script>",
        re.DOTALL | re.IGNORECASE
    )
    for m in script_pattern.finditer(html_content):
        chunk = m.group(1).strip()
        if "Axure" in chunk[:200] or "<Axure>" in chunk or "widget" in chunk.lower()[:200]:
            if "<?xml" in chunk or "<Axure>" in chunk:
                return chunk

    # 方式 2：查找 data.xml 的引用链接
    xml_url_pattern = re.compile(r'["\']([^"\']*data\.xml[^"\']*)["\']')
    for m in xml_url_pattern.finditer(html_content):
        return f"__URL__:{m.group(1)}"

    # 方式 3：直接查找 XML 声明
    xml_start = html_content.find("<?xml")
    if xml_start != -1:
        # 找到 XML 内容结束位置（</Axure> 或 </widgetSet>）
        for end_tag in ("</Axure>", "</widgetSet>", "</pageSet>"):
            end = html_content.find(end_tag, xml_start)
            if end != -1:
                return html_content[xml_start:end + len(end_tag)]

    return None


def parse_axure_xml(xml_content: str) -> Dict:
    """
    解析 Axure data.xml，提取 pages / notes / widgets。
    返回与原有 AxureXmlParser.parse() 兼容的 dict。
    """
    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError:
        # 降级：用正则提取
        return _parse_xml_fallback(xml_content)

    pages = []
    notes = []
    widgets = []

    # 提取页面名称
    for page in root.iter("page"):
        name = page.get("name") or page.get("title") or ""
        if name:
            pages.append(name)

    # 提取注释
    for note in root.iter("note"):
        text = note.text or note.get("text") or ""
        if text:
            notes.append(text.strip())

    # 提取元件文本
    for widget in root.iter("widget"):
        text = widget.get("text") or ""
        label = widget.get("label") or ""
        if text:
            widgets.append(text)
        elif label:
            widgets.append(label)

    flat_text = _build_flat_text(pages, notes, widgets)
    return {
        "pages":    pages,
        "notes":    notes,
        "widgets":  widgets,
        "flat_text": flat_text,
    }


def _parse_xml_fallback(xml_content: str) -> Dict:
    """XML 解析失败时的正则降级"""
    pages = re.findall(r'name="([^"]+)"', xml_content)
    notes = re.findall(r"<note[^>]*>(.*?)</note>", xml_content, re.DOTALL)
    notes = [re.sub(r"<[^>]+>", "", n).strip() for n in notes if n.strip()]
    widgets = re.findall(r'text="([^"]*)"', xml_content)
    flat_text = _build_flat_text(pages, notes, widgets)
    return {
        "pages":    pages,
        "notes":    notes,
        "widgets":  widgets,
        "flat_text": flat_text,
    }


def _build_flat_text(pages: List[str], notes: List[str], widgets: List[str]) -> str:
    parts = ["【Axure 原型页面】"]
    for p in pages:
        parts.append(f"  页面：{p}")
    parts.append("\n【注释】")
    for n in notes:
        parts.append(f"  - {n}")
    parts.append("\n【元件文本】")
    for w in widgets[:50]:   # 限制数量
        parts.append(f"  - {w}")
    return "\n".join(parts)


# ── HTML 结构化信息提取 ─────────────────────

class MockplusPageExtractor(HTMLParser):
    """HTMLParser 提取摹客页面基本信息"""

    def __init__(self):
        super().__init__()
        self.title = ""
        self.meta_description = ""
        self.headings = []
        self.notes_text = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "title":
            self.in_title = True
        # 提取 meta description
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.meta_description = attrs_dict.get("content", "")

    def handle_data(self, data):
        if self.in_title:
            self.title = data.strip()
            self.in_title = False
        # 采集注释类文本（常见 class 名）
        if data.strip() and len(data.strip()) > 5:
            stripped = data.strip()
            if any(kw in stripped.lower() for kw in ["note", "comment", "annotation", "说明", "注释"]):
                self.notes_text.append(stripped)


def extract_html_info(html_content: str) -> Dict:
    """
    从 HTML 中提取结构化信息（标题、注释、正文文本）。
    作为 Axure XML 提取失败时的兜底。
    """
    extractor = MockplusPageExtractor()
    extractor.feed(html_content[:500000])   # 限制处理长度

    # 提取所有可见文本（简单正则方式）
    # 去掉 <script> 和 <style> 内容
    clean = re.sub(r"<(script|style)[^>]*>.*?</(script|style)>", "", html_content, flags=re.DOTALL | re.IGNORECASE)
    clean = re.sub(r"<[^>]+>", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()

    # 尝试提取注释区域
    notes_section = ""
    note_match = re.search(
        r"(注释|说明|notes?|annotations?)[：:]\s*(.+?)(?=\n\n|\n#|\n<|$)",
        clean,
        re.IGNORECASE | re.DOTALL
    )
    if note_match:
        notes_section = note_match.group(2)[:2000]

    flat_text = _build_html_flat_text(
        extractor.title,
        extractor.meta_description,
        notes_section,
        clean[:6000],
    )

    return {
        "title":       extractor.title,
        "description": extractor.meta_description,
        "notes":       extractor.notes_text,
        "notes_text":  notes_section,
        "clean_text":  clean[:6000],
        "flat_text":   flat_text,
    }


def _build_html_flat_text(title: str, description: str, notes: str, clean_text: str) -> str:
    parts = ["【网页内容】"]
    if title:
        parts.append(f"标题：{title}")
    if description:
        parts.append(f"描述：{description}")
    if notes:
        parts.append(f"\n注释：{notes}")
    parts.append(f"\n正文（截取前6000字）：\n{clean_text}")
    return "\n".join(parts)


# ── 统一入口 ──────────────────────────

def parse_html(html_content: str) -> Dict:
    """
    统一入口：解析完整网页 HTML，提取需求相关信息。
    优先尝试提取 Axure data.xml，失败则提取 HTML 结构化信息。
    返回 {"flat_text": str, "meta": dict}
    """
    # 优先尝试提取 Axure XML
    xml_content = extract_axure_xml_from_html(html_content)
    if xml_content:
        if xml_content.startswith("__URL__:"):
            # data.xml 是外部链接，返回 URL 供调用方下载
            xml_url = xml_content.replace("__URL__:", "")
            return {
                "flat_text": f"【Axure data.xml URL】\n{xml_url}\n请下载该文件后解析。",
                "meta":     {"source": "axure_xml_url", "xml_url": xml_url},
            }
        result = parse_axure_xml(xml_content)
        return {
            "flat_text": result["flat_text"],
            "meta":     {"source": "axure_xml", **result},
        }

    # 降级：提取 HTML 结构化信息
    result = extract_html_info(html_content)
    return {
        "flat_text": result["flat_text"],
        "meta":     {"source": "html", **result},
    }
