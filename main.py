"""Command-line entry point for the Codomax AI Productivity Toolkit."""

import argparse
import sys
from typing import Callable

from pydantic import BaseModel

from toolkit.client import ToolkitError, rate_limit_buffer, require_api_key
from toolkit.evaluator import run_evaluation
from toolkit.workflows import debug_code, draft_email, optimize_resume_bullets, summarize_text


def _read_line(label: str) -> str:
    while True:
        value = input(f"{label}: ").strip()
        if value:
            return value
        print("Please enter a value.")


def _read_block(label: str) -> str:
    while True:
        print(f"{label} (enter . on its own line to finish):")
        lines = iter(input, ".")
        value = "\n".join(lines).strip("\n")
        if value.strip():
            return value
        print("Please enter a value.")


def _print_result(label: str, result: tuple[BaseModel, float]) -> None:
    model, seconds = result
    print(f"\n{label} ({seconds:.3f} s)")
    print(model.model_dump_json(indent=2))


def _summarize() -> None:
    _print_result("Summarizer", summarize_text(_read_block("Article or notes")))


def _email() -> None:
    _print_result("Email Drafter", draft_email(
        _read_line("Recipient role"),
        _read_line("Tone"),
        _read_line("Purpose"),
        _read_block("Key points"),
    ))


def _resume() -> None:
    _print_result("Resume Optimizer", optimize_resume_bullets(
        _read_block("Project description"),
        _read_line("Target role"),
        _read_line("Tech stack"),
    ))


def _debug() -> None:
    _print_result("Code Debugger", debug_code(
        _read_line("Programming language or technical topic"),
        _read_block("Code, traceback, or research question"),
        _read_block("Context and expected behavior"),
    ))


_TOOLS: dict[str, tuple[str, Callable[[], None]]] = {
    "summarize": ("Summarize text", _summarize),
    "email": ("Draft an email", _email),
    "resume": ("Optimize résumé bullets", _resume),
    "debug": ("Debug code or ask a research question", _debug),
}


def _demo() -> int:
    require_api_key()
    samples: tuple[tuple[str, Callable[[], tuple[BaseModel, float]]], ...] = (
        ("Summarizer", lambda: summarize_text(
            "An analytics team piloted a daily cache. Median dashboard load time fell "
            "from 2.1 s to 0.9 s in the pilot. Cached data may lag by one day, so the team "
            "will add a freshness label before expanding the rollout."
        )),
        ("Email Drafter", lambda: draft_email(
            "QA lead", "Concise and collaborative", "Request a staging smoke test",
            "Check CSV import and validation on staging. Share blockers before Friday.",
        )),
        ("Resume Optimizer", lambda: optimize_resume_bullets(
            "Built a Python CSV cleanup script. It validated 3,200 records in a sample "
            "dataset and wrote rejected rows to a separate file.",
            "Junior data engineer", "Python, csv",
        )),
        ("Code Debugger", lambda: debug_code(
            "Python",
            "def average(values):\n    return sum(values) / len(values)\n\naverage([])",
            "An empty list raises ZeroDivisionError. Return None for empty input.",
        )),
    )
    status = 0
    for index, (label, run) in enumerate(samples):
        if index:
            rate_limit_buffer()
        try:
            _print_result(label, run())
        except ToolkitError as exc:
            print(f"{label}: {exc}", file=sys.stderr)
            status = 1
    return status


def _menu() -> int:
    menu = {str(index): value for index, value in enumerate(_TOOLS.values(), 1)}
    while True:
        print("\nAI Productivity Toolkit")
        for index, (label, _) in menu.items():
            print(f"{index}. {label}")
        print("0. Exit")
        choice = input("Select a workflow: ").strip()
        if choice == "0":
            return 0
        if choice not in menu:
            print("Select one of the listed numbers.")
            continue
        require_api_key()
        _, action = menu[choice]
        try:
            action()
        except ToolkitError as exc:
            print(f"Error: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Codomax AI Productivity Toolkit")
    commands = parser.add_mutually_exclusive_group()
    for flag, (label, _) in _TOOLS.items():
        commands.add_argument(f"--{flag}", dest="tool", action="store_const", const=flag, help=label)
    commands.add_argument("--demo", action="store_true", help="Run all four sample workflows")
    commands.add_argument("--eval", action="store_true", help="Run the prompt benchmark")
    args = parser.parse_args(argv)
    try:
        if args.demo:
            return _demo()
        if args.eval:
            return 0 if run_evaluation() else 1
        if args.tool:
            require_api_key()
            _TOOLS[args.tool][1]()
            return 0
        return _menu()
    except ToolkitError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"File or console error: {exc}", file=sys.stderr)
        return 1
    except EOFError:
        print("\nInput ended.", file=sys.stderr)
        return 0 if not (args.tool or args.demo or args.eval) else 1
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
