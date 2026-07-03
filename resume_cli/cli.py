import argparse
import json
import sys
from pathlib import Path

from .ai import DEFAULT_MODEL, DEFAULT_PROVIDER, extract_resume_info, score_resume
from .pdf import ResumeCliError, extract_pdf_text

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def read_jd_text(jd_path: str | Path) -> str:
    path = Path(jd_path)
    if not path.exists():
        raise ResumeCliError(f"JD 文件不存在：{path}")
    if not path.is_file():
        raise ResumeCliError(f"不是有效 JD 文件：{path}")
    try:
        text = path.read_text(encoding="utf-8").strip()
    except UnicodeDecodeError as exc:
        raise ResumeCliError("JD 文件读取失败，请确认是 UTF-8 文本文件") from exc
    except OSError as exc:
        raise ResumeCliError(f"JD 文件读取失败：{exc}") from exc
    if not text:
        raise ResumeCliError("JD 文件为空")
    return text


def write_json_result(payload: dict, output: str | None) -> None:
    content = json.dumps(payload, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(content + "\n", encoding="utf-8")
        print(f"结果已保存：{output}")
    else:
        print(content)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="resume-cli",
        description="读取 PDF 简历，调用 AI 提取结构化信息，并根据 JD 进行匹配评分。",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_cmd = subparsers.add_parser("parse", help="解析本地 PDF 简历文本")
    parse_cmd.add_argument("pdf_path", help="PDF 简历路径")

    extract_cmd = subparsers.add_parser("extract", help="提取简历结构化信息")
    extract_cmd.add_argument("pdf_path", help="PDF 简历路径")
    extract_cmd.add_argument("--mock", action="store_true", help="使用 mock AI 结果")
    extract_cmd.add_argument(
        "--provider",
        choices=["deepseek", "openai"],
        default=DEFAULT_PROVIDER,
        help="AI 服务提供方",
    )
    extract_cmd.add_argument("--model", help=f"模型名称，默认 {DEFAULT_MODEL}")
    extract_cmd.add_argument("--output", help="保存 JSON 结果到文件")

    score_cmd = subparsers.add_parser("score", help="根据 JD 对简历进行匹配评分")
    score_cmd.add_argument("pdf_path", help="PDF 简历路径")
    score_cmd.add_argument("--jd", required=True, help="JD 文本文件路径")
    score_cmd.add_argument("--mock", action="store_true", help="使用 mock AI 结果")
    score_cmd.add_argument(
        "--provider",
        choices=["deepseek", "openai"],
        default=DEFAULT_PROVIDER,
        help="AI 服务提供方",
    )
    score_cmd.add_argument("--model", help=f"模型名称，默认 {DEFAULT_MODEL}")
    score_cmd.add_argument("--output", help="保存 JSON 结果到文件")

    return parser


def run(args: argparse.Namespace) -> int:
    if args.command == "parse":
        print(extract_pdf_text(args.pdf_path))
        return 0

    if args.command == "extract":
        resume_text = extract_pdf_text(args.pdf_path)
        payload = extract_resume_info(
            resume_text,
            mock=args.mock,
            model=args.model,
            provider=args.provider,
        )
        write_json_result(payload, args.output)
        return 0

    if args.command == "score":
        resume_text = extract_pdf_text(args.pdf_path)
        jd_text = read_jd_text(args.jd)
        payload = score_resume(
            resume_text,
            jd_text,
            mock=args.mock,
            model=args.model,
            provider=args.provider,
        )
        write_json_result(payload, args.output)
        return 0

    raise ResumeCliError(f"未知命令：{args.command}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except ResumeCliError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
