from pathlib import Path


class ResumeCliError(Exception):
    """CLI 可预期错误，用于输出清晰提示。"""


def ensure_pdf_path(pdf_path: str | Path) -> Path:
    path = Path(pdf_path)
    if not path.exists():
        raise ResumeCliError(f"文件不存在：{path}")
    if not path.is_file():
        raise ResumeCliError(f"不是有效文件：{path}")
    if path.suffix.lower() != ".pdf":
        raise ResumeCliError(f"文件不是 PDF：{path}")
    return path


def extract_pdf_text(pdf_path: str | Path) -> str:
    path = ensure_pdf_path(pdf_path)
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ResumeCliError("缺少 PDF 解析依赖，请先安装：pip install -e .") from exc

    try:
        reader = PdfReader(str(path))
        text_parts: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(page_text.strip())
    except Exception as exc:
        raise ResumeCliError(f"PDF 无法读取：{exc}") from exc

    text = "\n\n".join(text_parts).strip()
    if not text:
        raise ResumeCliError("PDF 文本为空，可能是扫描件或图片型 PDF")
    return text
