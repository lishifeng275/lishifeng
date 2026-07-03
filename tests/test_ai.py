import pytest

from resume_cli.ai import parse_json_response
from resume_cli.pdf import ResumeCliError
from resume_cli.schemas import validate_score_payload


def test_parse_json_response_repairs_code_fence_and_trailing_comma():
    payload = parse_json_response(
        """```json
        {
          "name": "张三",
        }
        ```"""
    )

    assert payload["name"] == "张三"


def test_validate_score_rejects_out_of_range_score():
    with pytest.raises(ValueError, match="overall_score"):
        validate_score_payload(
            {
                "overall_score": 101,
                "skill_score": 80,
                "experience_score": 80,
                "education_score": 80,
                "comment": "ok",
                "interview_questions": ["问题"],
            }
        )


def test_parse_json_response_rejects_invalid_json():
    with pytest.raises(ResumeCliError, match="合法 JSON"):
        parse_json_response("not json")
