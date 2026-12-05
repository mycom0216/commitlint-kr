"""검사 결과 집계와 마크다운/JSON 출력."""
from __future__ import annotations
import json
from collections import Counter
from dataclasses import dataclass

from .parser import Message
from .rules import SEVERITY_RANK, Finding, RULES


@dataclass
class Result:
    message: Message
    findings: list[Finding]


def summarize(results: list[Result]) -> dict:
    sev = Counter(f.severity for r in results for f in r.findings)
    rules = Counter(f.rule for r in results for f in r.findings)
    return {
        "messages": len(results),
        "clean": sum(1 for r in results if not r.findings),
        "with_errors": sum(1 for r in results if any(f.severity == "error" for f in r.findings)),
        "by_severity": {k: sev.get(k, 0) for k in ("error", "warning", "info")},
        "by_rule": dict(sorted(rules.items())),
    }


def to_json(results: list[Result]) -> str:
    payload = {
        "summary": summarize(results),
        "results": [{"source": r.message.source, "header": r.message.header,
                     "findings": [f.to_dict() for f in r.findings]} for r in results],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(results: list[Result]) -> str:
    s = summarize(results)
    lines = ["# CommitLint-KR 리포트", "",
             f"- 검사한 메시지: {s['messages']}건 (문제 없음 {s['clean']}건, 오류 포함 {s['with_errors']}건)",
             f"- 오류 {s['by_severity']['error']} · 경고 {s['by_severity']['warning']} "
             f"· 권장 {s['by_severity']['info']}", ""]
    for r in results:
        header = r.message.header or "(빈 메시지)"
        lines.append(f"## {_cell(r.message.source)}")
        lines.append(f"`{header}`")
        lines.append("")
        if not r.findings:
            lines += ["문제 없음", ""]
            continue
        lines += ["| 규칙 | 수준 | 줄 | 내용 |", "|---|---|---|---|"]
        for f in sorted(r.findings, key=lambda f: (-SEVERITY_RANK[f.severity], f.line, f.rule)):
            lines.append(f"| {f.rule} | {f.severity} | {f.line} | {_cell(f.message)} |")
        lines.append("")
    if s["by_rule"]:
        lines += ["## 규칙별 건수", "", "| 규칙 | 설명 | 건수 |", "|---|---|---|"]
        for rule, n in s["by_rule"].items():
            lines.append(f"| {rule} | {RULES[rule]} | {n} |")
        lines.append("")
    return "\n".join(lines)


# 발견 사항을 출력하는 형식과 CI 실패 조건은 분리되어 있다. none은 보고서만 남기고, 나머지는 하나라도 설정 심각도 이상이면 실패 여부를 참으로 돌려준다.
def exceeds(results: list[Result], fail_on: str) -> bool:
    if fail_on == "none":
        return False
    level = SEVERITY_RANK[fail_on]
    return any(SEVERITY_RANK[f.severity] >= level for r in results for f in r.findings)
