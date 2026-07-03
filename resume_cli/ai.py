import json
import os
import re
from pathlib import Path
from typing import Any

from .pdf import ResumeCliError
from .schemas import (
    RESUME_SCHEMA,
    SCORE_SCHEMA,
    validate_resume_payload,
    validate_score_payload,
)

DEFAULT_PROVIDER = "deepseek"
DEFAULT_MODELS = {
    "deepseek": "deepseek-v4-flash",
    "openai": "gpt-4.1-mini",
}
DEFAULT_MODEL = DEFAULT_MODELS[DEFAULT_PROVIDER]


def load_local_env() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def parse_json_response(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    object_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if object_match:
        cleaned = object_match.group(0)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        repaired = re.sub(r",\s*([}\]])", r"\1", cleaned)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError as exc:
            raise ResumeCliError(f"AI 返回内容不是合法 JSON：{exc}") from exc


def find_first(patterns: list[str], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip(" ：:\n\t")
    return ""


def detect_skills(resume_text: str) -> list[str]:
    skill_keywords = [
        "Java",
        "Python",
        "Spring Boot",
        "Spring Cloud",
        "Spring",
        "MySQL",
        "Redis",
        "MyBatis",
        "MyBatis-Plus",
        "Elasticsearch",
        "RabbitMQ",
        "Kafka",
        "RocketMQ",
        "Docker",
        "Docker Compose",
        "Git",
        "Vue3",
        "Vue",
        "TypeScript",
        "FastAPI",
        "DeepSeek",
        "OpenAI",
        "LangChain",
        "LangGraph",
        "FAISS",
        "Chroma",
        "RAG",
        "AI Agent",
    ]
    found: list[str] = []
    for skill in skill_keywords:
        if re.search(re.escape(skill), resume_text, re.IGNORECASE):
            found.append(skill)
    return found


def mock_education(resume_text: str) -> list[dict[str, str]]:
    education = []
    for match in re.finditer(
        r"(\d{4}[./-]\d{2}\s*[-~至]\s*\d{4}[./-]\d{2})\s+([^\n]+?学院|[^\n]+?大学)\s+([^\n]+)",
        resume_text,
    ):
        education.append(
            {
                "school": match.group(2).strip(),
                "major": match.group(3).strip(),
                "degree": "本科",
                "graduation_time": match.group(1).split("-")[-1].strip(),
            }
        )
    if education:
        return education
    return [
        {
            "school": "",
            "major": "",
            "degree": "",
            "graduation_time": "",
        }
    ]


def mock_extract(resume_text: str) -> dict[str, Any]:
    email_match = re.search(r"[\w.+-]+@[\w.-]+\.\w+", resume_text)
    phone_match = re.search(r"(?:\+?\d[\d\s-]{7,}\d)", resume_text)
    name = find_first([r"^([\u4e00-\u9fff]{2,4})\s+意向岗位", r"姓名[:：]\s*([\u4e00-\u9fff]{2,4})"], resume_text)
    city = find_first([r"籍贯[:：]\s*([^\s]+)", r"城市[:：]\s*([^\s]+)"], resume_text)
    skills = detect_skills(resume_text)

    return {
        "name": name or "未知",
        "phone": phone_match.group(0) if phone_match else "",
        "email": email_match.group(0) if email_match else "",
        "city": city or "未知",
        "education": mock_education(resume_text),
        "skills": skills or ["Java", "后端开发", "AI API"],
    }


def mock_score(resume_text: str, jd_text: str) -> dict[str, Any]:
    resume_tokens = set(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", resume_text.lower()))
    jd_tokens = set(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", jd_text.lower()))
    overlap = len(resume_tokens & jd_tokens)
    base = min(95, max(55, 55 + overlap * 3))
    return {
        "overall_score": base,
        "skill_score": min(100, base + 5),
        "experience_score": base,
        "education_score": max(0, base - 8),
        "comment": "mock 模式基于简历与 JD 的关键词重合度生成评分，仅用于本地演示。",
        "interview_questions": [
            "请介绍一个你主导过的全栈项目。",
            "你是否有调用大模型 API 的实际经验？",
        ],
    }


def resolve_model(provider: str, model: str | None) -> str:
    return model or DEFAULT_MODELS.get(provider, DEFAULT_MODEL)


def call_ai_json(
    *,
    provider: str,
    model: str,
    schema_name: str,
    schema: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
) -> dict[str, Any]:
    load_local_env()
    provider = provider.lower()
    if provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY")
        base_url = "https://api.deepseek.com"
        if not api_key:
            raise ResumeCliError("未配置 DEEPSEEK_API_KEY，请设置环境变量或使用 --mock")
    elif provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        base_url = None
        if not api_key:
            raise ResumeCliError("未配置 OPENAI_API_KEY，请设置环境变量或使用 --mock")
    else:
        raise ResumeCliError(f"不支持的 AI provider：{provider}")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise ResumeCliError("缺少 OpenAI SDK，请先安装：pip install -e .") from exc

    try:
        client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
        if provider == "deepseek":
            schema_prompt = json.dumps(schema, ensure_ascii=False)
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            f"{system_prompt}\n"
                            "请严格返回合法 JSON，不要输出 Markdown 或解释。"
                            f"JSON Schema：{schema_prompt}"
                        ),
                    },
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                max_tokens=2048,
            )
            output_text = response.choices[0].message.content or ""
        else:
            response = client.responses.create(
                model=model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": schema_name,
                        "schema": schema,
                        "strict": True,
                    }
                },
            )
            output_text = getattr(response, "output_text", "")
    except Exception as exc:
        raise ResumeCliError(f"AI 调用失败：{exc}") from exc

    if not output_text:
        raise ResumeCliError("AI 返回内容为空")
    return parse_json_response(output_text)


def extract_resume_info(
    resume_text: str,
    *,
    mock: bool,
    model: str | None,
    provider: str = DEFAULT_PROVIDER,
) -> dict[str, Any]:
    if mock:
        payload = mock_extract(resume_text)
    else:
        payload = call_ai_json(
            provider=provider,
            model=resolve_model(provider, model),
            schema_name="resume_profile",
            schema=RESUME_SCHEMA,
            system_prompt="你是招聘场景中的简历解析助手，只能返回 JSON。",
            user_prompt=(
                "请从以下简历文本中提取候选人结构化信息。"
                "无法确定的字段使用空字符串或空数组。\n\n"
                f"{resume_text}"
            ),
        )
    try:
        validate_resume_payload(payload)
    except ValueError as exc:
        raise ResumeCliError(f"AI 返回结构校验失败：{exc}") from exc
    return payload


def score_resume(
    resume_text: str,
    jd_text: str,
    *,
    mock: bool,
    model: str | None,
    provider: str = DEFAULT_PROVIDER,
) -> dict[str, Any]:
    if mock:
        payload = mock_score(resume_text, jd_text)
    else:
        payload = call_ai_json(
            provider=provider,
            model=resolve_model(provider, model),
            schema_name="resume_jd_score",
            schema=SCORE_SCHEMA,
            system_prompt=(
                "你是招聘匹配评估助手。请基于简历和岗位描述输出客观评分，"
                "所有分数必须是 0-100 的整数，只能返回 JSON。"
            ),
            user_prompt=f"简历文本：\n{resume_text}\n\n岗位描述：\n{jd_text}",
        )
    try:
        validate_score_payload(payload)
    except ValueError as exc:
        raise ResumeCliError(f"AI 返回评分校验失败：{exc}") from exc
    return payload
