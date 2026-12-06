"""규칙 CK001~CK013. 글자 수는 코드포인트 기준(한글 1자 = 1)이다."""
from __future__ import annotations
import re
from dataclasses import dataclass

from .parser import Message

SEVERITY_RANK = {"info": 0, "warning": 1, "error": 2}

HEADER_RE = re.compile(
    r"^(?P<type>[^\s():!]+)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?:(?P<sp>\s*)(?P<subject>.*)$"
)
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕️‍]")
ISSUE_RE = re.compile(r"(?<![\w])#\d+|\b[A-Z][A-Z0-9]+-\d+\b")
URL_RE = re.compile(r"https?://")


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str  # error | warning | info
    message: str
    line: int

    def to_dict(self) -> dict:
        return {"rule": self.rule, "severity": self.severity,
                "message": self.message, "line": self.line}


RULES = {
    "CK001": "제목이 'type(scope): 제목' 형식이 아님",
    "CK002": "허용되지 않은 type",
    "CK003": "제목 줄이 너무 김",
    "CK004": "제목 끝 마침표",
    "CK005": "콜론 뒤 공백이 정확히 1칸이 아님",
    "CK006": "제목 내용이 비어 있음",
    "CK007": "본문 줄이 너무 김",
    "CK008": "제목과 본문 사이에 빈 줄이 없음",
    "CK009": "fix 커밋에 이슈 번호 없음 (권장)",
    "CK010": "이모지 사용 (금지 옵션)",
    "CK011": "제목 첫 글자 영문 대문자 (금지 옵션)",
    "CK012": "scope 필수인데 없음",
    "CK013": "scope 괄호가 비어 있음",
}


def _is_auto_message(header: str) -> bool:
    return header.startswith("Merge ") or header.startswith('Revert "')


# 파서는 커밋 메시지 구조를 나누고, 이 함수는 설정을 기준으로 구조에 어떤 규칙을 적용할지 판단합니다.
# 메시지가 잘못 나뉜 문제인지, 올바르게 읽었지만 규칙에 어긋난 문제인지부터 구분하면 수정 위치가 보입니다.
def check_message(msg: Message, cfg: dict) -> list[Finding]:
    out: list[Finding] = []
    h, hl = msg.header, msg.header_line

    def add(rule: str, sev: str, text: str, line: int = hl) -> None:
        out.append(Finding(rule, sev, text, line))

    if cfg["ignore_merge"] and _is_auto_message(h):
        return out
    if not h.strip():
        add("CK001", "error", "메시지가 비어 있습니다")
        return out

    # 먼저 구조를 쪼갠 뒤 type, scope, 콜론 뒤 공백, 주제를 따로 검사한다. 형식 정규식이 실패해도 길이와 마침표 같은 독립 규칙은 아래에서 계속 확인한다.
    m = HEADER_RE.match(h)
    subject = h
    if not m:
        add("CK001", "error",
            "'type(scope): 제목' 형식이 아닙니다 (예: feat(auth): 로그인 API 추가)")
    else:
        subject = m.group("subject")
        typ, scope, sp = m.group("type"), m.group("scope"), m.group("sp")
        if typ not in cfg["types"]:
            hint = ""
            if typ.lower() in cfg["types"]:
                hint = f" — 소문자 '{typ.lower()}'를 쓰세요"
            add("CK002", "error",
                f"허용되지 않은 type '{typ}' (허용: {', '.join(cfg['types'])}){hint}")
        if scope is not None and scope.strip() == "":
            add("CK013", "error", "scope 괄호가 비어 있습니다: '()'")
        elif scope is None and cfg["require_scope"]:
            add("CK012", "error", "scope가 필요합니다 (예: feat(auth): ...)")
        if not subject.strip():
            add("CK006", "error", "콜론 뒤 제목 내용이 비어 있습니다")
        elif sp != " ":
            add("CK005", "error",
                "콜론 뒤에는 공백이 정확히 1칸이어야 합니다" + (" (없음)" if sp == "" else f" (현재 {len(sp)}칸/탭)"))
        if subject.strip() and cfg["lowercase_subject"] and "A" <= subject.strip()[0] <= "Z":
            add("CK011", "warning", "제목 첫 글자가 영문 대문자입니다")

    if len(h) > cfg["max_header_length"]:
        add("CK003", "warning",
            f"제목 줄이 {len(h)}자로 최대 {cfg['max_header_length']}자를 넘습니다")
    if not cfg["allow_trailing_period"] and subject.rstrip().endswith((".", "。")):
        add("CK004", "error", "제목 끝에 마침표를 쓰지 않습니다")

    body = msg.body
    # 본문에 글자가 있을 때만 제목과 본문의 구분 줄을 검사한다. 빈 본문은 허용하며, 실제 본문 오류에 표시할 줄은 제목 줄 뒤의 상대 위치로 계산한다.
    if any(l.strip() for l in body):
        if body and body[0].strip():
            add("CK008", "error", "제목과 본문 사이에 빈 줄이 필요합니다", hl + 1)
        for idx, line in enumerate(body):
            if len(line) > cfg["max_body_line_length"] and not URL_RE.search(line):
                add("CK007", "warning",
                    f"본문 줄이 {len(line)}자로 최대 {cfg['max_body_line_length']}자를 넘습니다",
                    hl + 1 + idx)

    full = [h] + body
    if cfg["no_emoji"]:
        for idx, line in enumerate(full):
            if EMOJI_RE.search(line):
                add("CK010", "error", "이모지를 사용할 수 없습니다", hl + idx)
                break
    if (cfg["require_issue_for_fix"] and m and m.group("type") == "fix"
            and not ISSUE_RE.search("\n".join(full))):
        add("CK009", "info", "fix 커밋에는 이슈 번호(#123 또는 ABC-123)를 남기길 권장합니다")
    return out
