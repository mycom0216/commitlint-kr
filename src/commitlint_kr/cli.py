"""CLI: commitlint-kr check [파일...] [--git-log 파일] [--stdin]

종료 코드: 0 정상 / 1 --fail-on 기준 이상 발견 / 2 입력·설정 오류
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .parser import InputError, Message, parse_git_log, parse_text
from .report import Result, exceeds, to_json, to_markdown
from .rules import check_message


def _read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"파일을 읽을 수 없습니다: {path} ({e})") from e


# 파일·git log·표준입력을 Message 모델로 바꾸어 검사기에 전달한다. 명시한 입력원이 없을 때는 표준입력을 읽어 Git 훅이나 파이프에서도 사용할 수 있다.
def collect_messages(files: list[str], git_log: str | None, use_stdin: bool, stdin) -> list[Message]:
    messages: list[Message] = []
    for f in files:
        if f == "-":
            use_stdin = True
        else:
            messages.append(parse_text(_read(f), f))
    if git_log:
        messages.extend(parse_git_log(_read(git_log), Path(git_log).name))
    if use_stdin or (not files and not git_log):
        messages.append(parse_text(stdin.read(), "<stdin>"))
    return messages


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="commitlint-kr", description="한국어 커밋 메시지 린터")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="커밋 메시지 검사")
    c.add_argument("files", nargs="*", help="메시지 파일(1개=1건). '-'는 stdin")
    c.add_argument("--git-log", help="저장해 둔 `git log` 출력 파일")
    c.add_argument("--stdin", action="store_true", help="stdin 에서 메시지 읽기")
    c.add_argument("--config", help="설정 JSON 경로 (기본: ./.commitlintrc.json)")
    c.add_argument("--format", choices=["md", "json"], default="md")
    c.add_argument("--fail-on", choices=["error", "warning", "info", "none"], default="error")
    return p


def main(argv: list[str] | None = None, stdin=None, out=None) -> int:
    stdin = stdin or sys.stdin
    out = out or sys.stdout
    for stream in (out, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        messages = collect_messages(args.files, args.git_log, args.stdin, stdin)
    except (ConfigError, InputError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 2
    results = [Result(m, check_message(m, cfg)) for m in messages]
    out.write((to_json(results) if args.format == "json" else to_markdown(results)) + "\n")
    return 1 if exceeds(results, args.fail_on) else 0


if __name__ == "__main__":
    raise SystemExit(main())
