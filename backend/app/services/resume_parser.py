"""Resume text extraction: PDF (PyMuPDF), TXT and Markdown."""

from __future__ import annotations

import re
from pathlib import PurePath

import fitz  # PyMuPDF

from ..config import settings

ALLOWED_SUFFIXES = {".pdf", ".txt", ".md", ".markdown"}


class ResumeParseError(Exception):
    """User-facing resume parsing failure."""


def sanitize_filename(name: str) -> str:
    base = PurePath(name or "resume").name
    base = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", base).strip(" .") or "resume"
    return base[:120]


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    """Return (sanitized filename, extracted text). Raises ResumeParseError."""
    clean_name = sanitize_filename(filename)
    suffix = PurePath(clean_name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ResumeParseError("仅支持 PDF、TXT、Markdown 格式的简历。")

    if suffix == ".pdf":
        try:
            document = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:  # noqa: BLE001
            raise ResumeParseError("PDF 文件无法解析,请确认文件未损坏且未加密。") from exc
        try:
            if document.is_encrypted and not document.authenticate(""):
                raise ResumeParseError("PDF 已加密,请先移除密码后再上传。")
            pages = []
            for page in document:
                pages.append(page.get_text("text"))
                if len(pages) > 80:
                    break
            text = "\n".join(pages)
        finally:
            document.close()
        text = text.replace("\x00", "").strip()
        if len(re.sub(r"\s+", "", text)) < 30:
            raise ResumeParseError(
                "未能从该 PDF 中提取到文字,它可能是扫描件或图片型 PDF。"
                "当前版本不支持 OCR,请上传可选中文本的 PDF,或改用 TXT / Markdown。"
            )
    else:
        text = _decode_text(data).replace("\x00", "").strip()
        if len(re.sub(r"\s+", "", text)) < 10:
            raise ResumeParseError("简历内容为空或文本过短,无法用于面试。")

    if len(text) > settings.max_resume_chars:
        text = text[: settings.max_resume_chars] + "\n……(内容过长,已截断)"
    return clean_name, text
