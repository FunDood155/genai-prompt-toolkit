"""Prompt rendering and typed results for the four productivity workflows."""

import re
from pathlib import Path

from pydantic import BaseModel, Field

from .client import generate_structured

_PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"

SUMMARY_ROLE = "You are a technical editor who produces evidence-based briefs."
EMAIL_ROLE = "You are a professional correspondence editor."
RESUME_ROLE = "You are an engineering recruiter and resume editor."
DEBUG_ROLE = (
    "You are a software engineering mentor. Diagnose ordinary correctness bugs "
    "and help with defensive corrections without providing exploit instructions."
)


class SummaryResult(BaseModel):
    tldr: str = Field(description="One- or two-sentence summary of the source")
    key_takeaways: list[str]
    domain_tags: list[str] = Field(description="Domain classification labels")
    next_steps: list[str]


class EmailResult(BaseModel):
    subject: str
    body: str
    follow_up_suggestion: str


class ResumeResult(BaseModel):
    bullets: list[str]
    improvement_suggestions: list[str]


class DebugResult(BaseModel):
    root_cause: str
    fixed_code: str = Field(description="Plain source code, empty if no patch applies")
    prevention_tips: list[str]


def load_prompt(template_name: str) -> str:
    """Read a named UTF-8 template from the project prompt directory."""
    if Path(template_name).name != template_name or not template_name.endswith(".txt"):
        raise ValueError("Provide a .txt filename from the prompts directory.")
    return (_PROMPT_DIR / template_name).read_text(encoding="utf-8")


def _render(template: str, **values: str) -> str:
    # Keep user-supplied tag text from closing or opening the context block.
    escaped = {
        name: re.sub(r"<(/?input_data)>", r"&lt;\1&gt;", value)
        for name, value in values.items()
    }
    return template.format(**escaped)


def summarize_text(text: str) -> tuple[SummaryResult, float]:
    prompt = _render(load_prompt("summarizer.txt"), text=text)
    return generate_structured(prompt, SummaryResult, system_instruction=SUMMARY_ROLE)


def draft_email(
    recipient_role: str, tone: str, purpose: str, key_points: str
) -> tuple[EmailResult, float]:
    prompt = _render(
        load_prompt("email_drafter.txt"),
        recipient_role=recipient_role,
        tone=tone,
        purpose=purpose,
        key_points=key_points,
    )
    return generate_structured(prompt, EmailResult, system_instruction=EMAIL_ROLE)


def optimize_resume_bullets(
    raw_description: str, target_role: str, tech_stack: str, *, few_shot: bool = True
) -> tuple[ResumeResult, float]:
    template = load_prompt("resume_optimizer.txt")
    if not few_shot:
        template = re.sub(r"<examples>.*?</examples>\n", "", template, flags=re.DOTALL)
    prompt = _render(
        template,
        raw_description=raw_description,
        target_role=target_role,
        tech_stack=tech_stack,
    )
    return generate_structured(prompt, ResumeResult, system_instruction=RESUME_ROLE)


def debug_code(
    language: str, code_or_traceback: str, context: str
) -> tuple[DebugResult, float]:
    prompt = _render(
        load_prompt("code_debugger.txt"),
        language=language,
        code_or_traceback=code_or_traceback,
        context=context,
    )
    return generate_structured(prompt, DebugResult, system_instruction=DEBUG_ROLE)
