from pathlib import Path

from resume_cli.cli import read_jd_text
from resume_cli.pdf import ResumeCliError, ensure_pdf_path

import pytest


def test_ensure_pdf_path_rejects_non_pdf(tmp_path: Path):
    path = tmp_path / "resume.txt"
    path.write_text("hello", encoding="utf-8")

    with pytest.raises(ResumeCliError, match="文件不是 PDF"):
        ensure_pdf_path(path)


def test_read_jd_text_rejects_empty_file(tmp_path: Path):
    path = tmp_path / "jd.txt"
    path.write_text("", encoding="utf-8")

    with pytest.raises(ResumeCliError, match="JD 文件为空"):
        read_jd_text(path)
