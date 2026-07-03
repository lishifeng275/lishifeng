# AI 简历解析 CLI Demo

## 项目简介

`resume-cli` 是一个命令行工具，用于读取本地 PDF 简历、提取文本内容、调用 AI 模型输出结构化简历信息，并根据岗位描述进行匹配评分。

项目同时提供轻量 Web Demo：上传 PDF 简历、填写 JD、点击分析后展示候选人信息和匹配评分。

## 技术选型

- Python 3.10+
- `argparse`：CLI 参数解析
- `http.server`：轻量 Web Demo
- `pypdf`：PDF 文本提取
- `openai`：调用 DeepSeek / OpenAI 兼容 API
- `pytest`：基础测试

## 项目结构

```text
resume-cli-demo/
├── resume_cli/
│   ├── ai.py          # AI 调用、mock 模式、JSON 修复
│   ├── cli.py         # CLI 命令入口
│   ├── pdf.py         # PDF 校验与文本提取
│   ├── schemas.py     # 输出结构与基础校验
│   └── web.py         # 轻量 Web Demo
├── examples/
│   └── jd.txt         # 示例 JD
├── tests/             # 基础测试
├── pyproject.toml
└── README.md
```

## 环境变量配置方式

默认真实 AI 服务使用 DeepSeek：

方式一：PowerShell 临时配置，只对当前终端有效。

```powershell
$env:DEEPSEEK_API_KEY="你的 DeepSeek API Key"
```

方式二：在项目根目录创建本地 `.env` 文件。

```text
resume-cli-demo/.env
```

内容如下：

```env
DEEPSEEK_API_KEY=你的 DeepSeek API Key
```

可选使用 OpenAI：

```powershell
$env:OPENAI_API_KEY="你的 OpenAI API Key"
```

没有 API Key 时，可以使用 `--mock` 或页面里的“使用 mock 模式”演示完整流程。

## 安装方式

```powershell
cd resume-cli-demo
python -m pip install -e ".[dev]"
```

安装后查看命令：

```powershell
resume-cli --help
resume-web --help
```

也可以使用模块方式运行：

```powershell
python -m resume_cli --help
python -m resume_cli.web --help
```

## CLI 命令说明

### 解析 PDF 文本

```powershell
resume-cli parse ./resume.pdf
```

### 提取结构化信息

mock 模式：

```powershell
resume-cli extract ./resume.pdf --mock
```

DeepSeek 真实调用：

```powershell
resume-cli extract ./resume.pdf --provider deepseek
```

指定模型：

```powershell
resume-cli extract ./resume.pdf --provider deepseek --model deepseek-v4-flash
```

输出示例：

```json
{
  "name": "张三",
  "phone": "13800000000",
  "email": "zhangsan@example.com",
  "city": "北京",
  "education": [
    {
      "school": "某某大学",
      "major": "计算机科学与技术",
      "degree": "本科",
      "graduation_time": "2024"
    }
  ],
  "skills": ["Python", "Docker", "SQL"]
}
```

保存到文件：

```powershell
resume-cli extract ./resume.pdf --mock --output result.json
```

### JD 匹配评分

mock 模式：

```powershell
resume-cli score ./resume.pdf --jd ./examples/jd.txt --mock
```

DeepSeek 真实调用：

```powershell
resume-cli score ./resume.pdf --jd ./examples/jd.txt --provider deepseek
```

输出示例：

```json
{
  "overall_score": 82,
  "skill_score": 88,
  "experience_score": 80,
  "education_score": 75,
  "comment": "候选人具备较好的全栈开发基础，技能与岗位要求较匹配，但缺少明确的大模型应用经验。",
  "interview_questions": [
    "请介绍一个你主导过的全栈项目。",
    "你是否有调用大模型 API 的实际经验？"
  ]
}
```

## Web Demo

启动页面：

```powershell
resume-web --port 8000
```

或：

```powershell
python -m resume_cli.web --port 8000
```

浏览器打开：

```text
http://127.0.0.1:8000
```

页面支持：

- 上传 PDF 简历
- 输入 JD 文本
- 选择 DeepSeek 或 OpenAI
- 选择 mock 或真实 AI 模式
- 展示候选人结构化信息
- 展示总分、技能分、经验分、学历分、评价和面试问题

真实调用 DeepSeek 时：

1. 在 `resume-cli-demo/.env` 中配置 `DEEPSEEK_API_KEY`
2. 启动 `resume-web --port 8000`
3. 页面中选择 `DeepSeek`
4. 模型留空或填写 `deepseek-v4-flash`
5. 取消勾选“使用 mock 模式”
6. 点击“开始分析”

## 已实现功能

- 支持 `resume-cli parse <pdf_path>`
- 支持 `resume-cli extract <pdf_path>`
- 支持 `resume-cli score <pdf_path> --jd <jd_path>`
- 支持 `--help`
- 支持 `--mock` 演示模式
- 支持 `--output result.json` 保存 JSON 结果
- 支持 DeepSeek API，默认模型 `deepseek-v4-flash`
- 支持 OpenAI API
- 支持 AI 返回 JSON 的基础修复和校验
- 支持文件不存在、非 PDF、PDF 无法读取、PDF 文本为空、JD 为空等错误提示
- 提供轻量 Web Demo
- 提供基础测试

## 测试

```powershell
python -m pytest
```

## 已知问题或未完成内容

- 图片型或扫描件 PDF 暂不做 OCR，需要先转换为可提取文本的 PDF。
- mock 模式只用于本地演示，不代表真实招聘评分结果。
- 真实 AI 调用依赖网络和有效 API Key。
- 不要把 API Key 写入代码、README、截图或提交记录。
