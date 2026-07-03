RESUME_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "phone", "email", "city", "education", "skills"],
    "properties": {
        "name": {"type": "string"},
        "phone": {"type": "string"},
        "email": {"type": "string"},
        "city": {"type": "string"},
        "education": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["school", "major", "degree", "graduation_time"],
                "properties": {
                    "school": {"type": "string"},
                    "major": {"type": "string"},
                    "degree": {"type": "string"},
                    "graduation_time": {"type": "string"},
                },
            },
        },
        "skills": {"type": "array", "items": {"type": "string"}},
    },
}

SCORE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "overall_score",
        "skill_score",
        "experience_score",
        "education_score",
        "comment",
        "interview_questions",
    ],
    "properties": {
        "overall_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "skill_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "experience_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "education_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "comment": {"type": "string"},
        "interview_questions": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
        },
    },
}


def validate_resume_payload(payload: dict) -> None:
    required = {"name", "phone", "email", "city", "education", "skills"}
    missing = required - payload.keys()
    if missing:
        raise ValueError(f"简历结构化结果缺少字段：{', '.join(sorted(missing))}")
    if not isinstance(payload["education"], list):
        raise ValueError("education 必须是数组")
    if not isinstance(payload["skills"], list):
        raise ValueError("skills 必须是数组")

    for index, item in enumerate(payload["education"], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"education[{index}] 必须是对象")
        edu_required = {"school", "major", "degree", "graduation_time"}
        edu_missing = edu_required - item.keys()
        if edu_missing:
            raise ValueError(
                f"education[{index}] 缺少字段：{', '.join(sorted(edu_missing))}"
            )


def validate_score_payload(payload: dict) -> None:
    score_fields = [
        "overall_score",
        "skill_score",
        "experience_score",
        "education_score",
    ]
    for field in score_fields:
        value = payload.get(field)
        if not isinstance(value, int) or not 0 <= value <= 100:
            raise ValueError(f"{field} 必须是 0-100 的整数")
    if not payload.get("comment"):
        raise ValueError("comment 不能为空")
    questions = payload.get("interview_questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("interview_questions 必须是非空数组")
