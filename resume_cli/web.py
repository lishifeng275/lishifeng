import argparse
import html
import json
import re
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .ai import (
    DEFAULT_MODEL,
    DEFAULT_MODELS,
    DEFAULT_PROVIDER,
    extract_resume_info,
    score_resume,
)
from .pdf import ResumeCliError, extract_pdf_text


DEFAULT_JD = """岗位名称：全栈工程师

岗位要求：
- 熟悉 Python 或 Golang，具备 CLI 或后端服务开发经验
- 熟悉 REST API、数据库、Docker 等工程实践
- 有调用 OpenAI API 或其他大模型 API 的项目经验
- 具备良好的问题拆解、测试和文档能力
"""


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def parse_multipart(body: bytes, content_type: str) -> dict[str, Any]:
    match = re.search(r'boundary="?([^";]+)"?', content_type)
    if not match:
        raise ResumeCliError("上传请求缺少 multipart boundary")

    boundary = ("--" + match.group(1)).encode()
    fields: dict[str, Any] = {}
    for raw_part in body.split(boundary):
        part = raw_part.strip(b"\r\n")
        if not part or part == b"--":
            continue
        header_block, separator, content = part.partition(b"\r\n\r\n")
        if not separator:
            continue
        headers = header_block.decode("utf-8", errors="ignore")
        disposition_match = re.search(r'name="([^"]+)"', headers)
        if not disposition_match:
            continue

        name = disposition_match.group(1)
        filename_match = re.search(r'filename="([^"]*)"', headers)
        content = content.rstrip(b"\r\n")
        if filename_match:
            fields[name] = {
                "filename": filename_match.group(1),
                "content": content,
            }
        else:
            fields[name] = content.decode("utf-8", errors="replace")
    return fields


def render_badge(label: str, value: Any) -> str:
    return f"""
    <div class="metric">
      <span>{escape(label)}</span>
      <strong>{escape(value)}</strong>
    </div>
    """


def render_result(result: dict[str, Any] | None) -> str:
    if not result:
        return """
        <section class="empty-state">
          <h2>等待分析</h2>
          <p>上传 PDF 简历并填写 JD 后，结果会展示在这里。</p>
        </section>
        """

    profile = result["profile"]
    score = result["score"]
    resume_text = result.get("resume_text", "")
    preview = resume_text[:2500] + ("..." if len(resume_text) > 2500 else "")
    education_items = "".join(
        f"""
        <li>
          <strong>{escape(item.get("school", ""))}</strong>
          <span>{escape(item.get("degree", ""))} · {escape(item.get("major", ""))} · {escape(item.get("graduation_time", ""))}</span>
        </li>
        """
        for item in profile.get("education", [])
    )
    skills = "".join(f"<span>{escape(skill)}</span>" for skill in profile.get("skills", []))
    questions = "".join(
        f"<li>{escape(question)}</li>" for question in score.get("interview_questions", [])
    )

    return f"""
    <section class="result-grid">
      <div class="panel profile-panel">
        <div class="panel-title">
          <h2>候选人信息</h2>
          <span>{escape(profile.get("city", ""))}</span>
        </div>
        <dl class="profile-list">
          <div><dt>姓名</dt><dd>{escape(profile.get("name", ""))}</dd></div>
          <div><dt>电话</dt><dd>{escape(profile.get("phone", ""))}</dd></div>
          <div><dt>邮箱</dt><dd>{escape(profile.get("email", ""))}</dd></div>
        </dl>
        <h3>教育经历</h3>
        <ul class="education-list">{education_items}</ul>
        <h3>技能</h3>
        <div class="skills">{skills}</div>
      </div>

      <div class="panel score-panel">
        <div class="score-ring">
          <span>{escape(score.get("overall_score", 0))}</span>
          <small>总分</small>
        </div>
        <div class="metrics">
          {render_badge("技能", score.get("skill_score", 0))}
          {render_badge("经验", score.get("experience_score", 0))}
          {render_badge("学历", score.get("education_score", 0))}
        </div>
        <p class="comment">{escape(score.get("comment", ""))}</p>
        <h3>面试问题</h3>
        <ol class="questions">{questions}</ol>
      </div>
    </section>
    <details class="raw-json">
      <summary>JSON 原始结果</summary>
      <pre>{escape(json.dumps(result, ensure_ascii=False, indent=2))}</pre>
    </details>
    <details class="raw-json" open>
      <summary>PDF 原文预览</summary>
      <pre>{escape(preview)}</pre>
    </details>
    """


def render_page(
    *,
    jd_text: str = DEFAULT_JD,
    mock: bool = True,
    model: str = DEFAULT_MODEL,
    provider: str = DEFAULT_PROVIDER,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> bytes:
    error_html = f'<div class="error">{escape(error)}</div>' if error else ""
    checked = "checked" if mock else ""
    deepseek_selected = "selected" if provider == "deepseek" else ""
    openai_selected = "selected" if provider == "openai" else ""
    model_placeholder = DEFAULT_MODELS.get(provider, DEFAULT_MODEL)
    body = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI 简历解析 Demo</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #eef3f7;
      --text: #142033;
      --muted: #66768a;
      --line: #d7e1ea;
      --panel: #ffffff;
      --panel-soft: #f8fbfd;
      --accent: #16728a;
      --accent-strong: #0d5268;
      --accent-soft: #e5f5f8;
      --success: #1f7a54;
      --danger: #b42318;
      --shadow: 0 18px 45px rgba(20, 32, 51, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    header {{
      padding: 26px 32px 18px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(180deg, #ffffff 0%, #f7fbfd 100%);
    }}
    .header-inner {{
      max-width: 1340px;
      margin: 0 auto;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 20px;
    }}
    header h1 {{
      margin: 0;
      font-size: 30px;
      line-height: 1.2;
      font-weight: 700;
    }}
    header p {{
      margin: 8px 0 0;
      color: var(--muted);
      font-size: 14px;
    }}
    .status-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
    }}
    .status-bar span {{
      border: 1px solid #c5dce5;
      background: var(--accent-soft);
      color: var(--accent-strong);
      border-radius: 999px;
      padding: 6px 10px;
      font-size: 12px;
      font-weight: 700;
    }}
    main {{
      display: grid;
      grid-template-columns: minmax(340px, 440px) minmax(0, 1fr);
      gap: 24px;
      padding: 24px 32px 32px;
      max-width: 1340px;
      margin: 0 auto;
    }}
    form, .panel, .empty-state, .raw-json {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}
    form {{
      padding: 22px;
      display: grid;
      gap: 16px;
      align-self: start;
      position: sticky;
      top: 18px;
    }}
    .form-title {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--line);
    }}
    .form-title h2 {{
      font-size: 20px;
      margin: 0;
    }}
    .pill {{
      border-radius: 999px;
      background: #eef7f2;
      color: var(--success);
      padding: 5px 9px;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }}
    label {{
      display: grid;
      gap: 8px;
      color: var(--muted);
      font-size: 13px;
      font-weight: 600;
    }}
    .field-hint {{
      margin: -4px 0 0;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
    }}
    input[type="file"], input[type="text"], select, textarea {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px 12px;
      font: inherit;
      color: var(--text);
      background: #ffffff;
      outline: none;
      transition: border-color .15s ease, box-shadow .15s ease;
    }}
    input[type="file"]:focus, input[type="text"]:focus, select:focus, textarea:focus {{
      border-color: #6fb4c4;
      box-shadow: 0 0 0 3px rgba(22, 114, 138, 0.14);
    }}
    textarea {{
      min-height: 220px;
      resize: vertical;
      line-height: 1.5;
    }}
    .toggle {{
      display: flex;
      align-items: center;
      gap: 10px;
      color: var(--text);
      font-size: 14px;
      font-weight: 500;
    }}
    .actions {{
      display: flex;
      gap: 10px;
      align-items: center;
    }}
    button {{
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: #ffffff;
      padding: 11px 16px;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      min-height: 46px;
    }}
    button:hover {{ background: var(--accent-strong); }}
    .error {{
      border: 1px solid #f0b4ad;
      background: #fff4f2;
      color: var(--danger);
      border-radius: 6px;
      padding: 10px 12px;
      font-size: 14px;
    }}
    .empty-state {{
      min-height: 360px;
      display: grid;
      place-content: center;
      text-align: center;
      padding: 32px;
      color: var(--muted);
    }}
    .empty-state h2 {{ margin: 0 0 8px; color: var(--text); }}
    .result-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1.1fr) minmax(300px, 0.9fr);
      gap: 20px;
    }}
    .panel {{ padding: 20px; }}
    .profile-panel {{
      background: linear-gradient(180deg, #ffffff 0%, #fbfdfe 100%);
    }}
    .panel-title {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: center;
      border-bottom: 1px solid var(--line);
      padding-bottom: 14px;
      margin-bottom: 16px;
    }}
    h2, h3 {{ margin: 0; }}
    h2 {{ font-size: 20px; }}
    h3 {{
      font-size: 15px;
      margin-top: 18px;
      margin-bottom: 10px;
    }}
    .profile-list {{
      display: grid;
      gap: 10px;
      margin: 0;
    }}
    .profile-list div {{
      display: grid;
      grid-template-columns: 58px minmax(0, 1fr);
      gap: 10px;
      align-items: start;
    }}
    dt {{ color: var(--muted); }}
    dd {{ margin: 0; overflow-wrap: anywhere; }}
    .education-list, .questions {{
      margin: 0;
      padding-left: 20px;
    }}
    .education-list li, .questions li {{ margin: 8px 0; }}
    .education-list span {{
      display: block;
      color: var(--muted);
      margin-top: 4px;
    }}
    .skills {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .skills span {{
      border: 1px solid #bdd7df;
      background: #edf7f9;
      color: var(--accent-strong);
      border-radius: 999px;
      padding: 5px 10px;
      font-size: 13px;
    }}
    .score-panel {{
      display: grid;
      gap: 18px;
      align-content: start;
      background: linear-gradient(180deg, #ffffff 0%, #f7fbfd 100%);
    }}
    .score-ring {{
      width: 150px;
      height: 150px;
      border-radius: 50%;
      border: 13px solid #d7ecf1;
      display: grid;
      place-content: center;
      margin: 0 auto;
      color: var(--accent-strong);
      background: #f8fcfd;
    }}
    .score-ring span {{
      font-size: 42px;
      line-height: 1;
      font-weight: 800;
      text-align: center;
    }}
    .score-ring small {{
      text-align: center;
      color: var(--muted);
      margin-top: 6px;
    }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }}
    .metric {{
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px;
      display: grid;
      gap: 4px;
    }}
    .metric span {{ color: var(--muted); font-size: 12px; }}
    .metric strong {{ font-size: 22px; }}
    .comment {{
      margin: 0;
      line-height: 1.7;
      color: #344054;
    }}
    .raw-json {{
      margin-top: 20px;
      padding: 12px 16px;
    }}
    summary {{
      cursor: pointer;
      font-weight: 700;
    }}
    .raw-json pre {{
      overflow: auto;
      white-space: pre-wrap;
      margin: 12px 0 0;
      line-height: 1.5;
    }}
    @media (max-width: 900px) {{
      header {{ padding: 22px 18px 14px; }}
      .header-inner {{
        align-items: flex-start;
        flex-direction: column;
      }}
      .status-bar {{ justify-content: flex-start; }}
      main {{
        grid-template-columns: 1fr;
        padding: 18px;
      }}
      form {{ position: static; }}
      .result-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div>
        <h1>AI 简历解析 Demo</h1>
        <p>上传 PDF 简历，提取候选人画像，并根据 JD 自动生成匹配评分。</p>
      </div>
      <div class="status-bar">
        <span>DeepSeek ready</span>
        <span>PDF parse</span>
        <span>JSON output</span>
      </div>
    </div>
  </header>
  <main>
    <form method="post" action="/analyze" enctype="multipart/form-data">
      <div class="form-title">
        <h2>分析配置</h2>
        <span class="pill">本地演示</span>
      </div>
      {error_html}
      <label>
        PDF 简历
        <input type="file" name="resume" accept="application/pdf,.pdf" required>
      </label>
      <label>
        JD 文本
        <textarea name="jd" required>{escape(jd_text)}</textarea>
      </label>
      <label>
        AI 提供方
        <select name="provider">
          <option value="deepseek" {deepseek_selected}>DeepSeek</option>
          <option value="openai" {openai_selected}>OpenAI</option>
        </select>
      </label>
      <label>
        模型
        <input type="text" name="model" value="{escape(model)}" placeholder="{escape(model_placeholder)}">
      </label>
      <p class="field-hint">模型可以留空，DeepSeek 默认使用 {escape(DEFAULT_MODELS["deepseek"])}。</p>
      <label class="toggle">
        <input type="checkbox" name="mock" value="1" {checked}>
        使用 mock 模式
      </label>
      <p class="field-hint">真实调用时取消勾选，并在 `.env` 或 PowerShell 中配置 API Key。</p>
      <div class="actions">
        <button type="submit">开始分析</button>
      </div>
    </form>
    <div>
      {render_result(result)}
    </div>
  </main>
</body>
</html>
"""
    return body.encode("utf-8")


def analyze_upload(fields: dict[str, Any]) -> dict[str, Any]:
    upload = fields.get("resume")
    if not isinstance(upload, dict) or not upload.get("content"):
        raise ResumeCliError("请上传 PDF 简历")

    filename = upload.get("filename") or "resume.pdf"
    if not filename.lower().endswith(".pdf"):
        raise ResumeCliError("上传文件不是 PDF")

    jd_text = str(fields.get("jd", "")).strip()
    if not jd_text:
        raise ResumeCliError("JD 文本为空")

    mock = fields.get("mock") == "1"
    provider = str(fields.get("provider") or DEFAULT_PROVIDER).strip().lower()
    if provider not in DEFAULT_MODELS:
        raise ResumeCliError(f"不支持的 AI 提供方：{provider}")
    model_text = str(fields.get("model") or "").strip()
    model = None if model_text.lower() == provider else model_text or None

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(upload["content"])
        tmp_path = Path(tmp.name)
    try:
        resume_text = extract_pdf_text(tmp_path)
        profile = extract_resume_info(
            resume_text,
            mock=mock,
            model=model,
            provider=provider,
        )
        score = score_resume(
            resume_text,
            jd_text,
            mock=mock,
            model=model,
            provider=provider,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "profile": profile,
        "score": score,
        "resume_text": resume_text,
    }


class ResumeWebHandler(BaseHTTPRequestHandler):
    server_version = "ResumeCliWeb/0.1"

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")

    def send_html(self, body: bytes, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path not in {"/", "/index.html"}:
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        self.send_html(render_page())

    def do_POST(self) -> None:
        if self.path != "/analyze":
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        content_type = self.headers.get("Content-Type", "")
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length)

        try:
            fields = parse_multipart(body, content_type)
            result = analyze_upload(fields)
            jd_text = str(fields.get("jd", DEFAULT_JD))
            mock = fields.get("mock") == "1"
            model = str(fields.get("model") or "")
            provider = str(fields.get("provider") or DEFAULT_PROVIDER)
            self.send_html(
                render_page(
                    jd_text=jd_text,
                    mock=mock,
                    model=model,
                    provider=provider,
                    result=result,
                )
            )
        except ResumeCliError as exc:
            fields = parse_multipart(body, content_type) if body else {}
            self.send_html(
                render_page(
                    jd_text=str(fields.get("jd", DEFAULT_JD)),
                    mock=fields.get("mock") == "1",
                    model=str(fields.get("model") or ""),
                    provider=str(fields.get("provider") or DEFAULT_PROVIDER),
                    error=str(exc),
                ),
                status=HTTPStatus.BAD_REQUEST,
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="启动 AI 简历解析 Web Demo")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), ResumeWebHandler)
    print(f"Web Demo 已启动：http://{args.host}:{args.port}")
    print("按 Ctrl+C 停止服务")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
