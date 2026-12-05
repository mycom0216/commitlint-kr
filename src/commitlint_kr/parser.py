"""커밋 메시지 텍스트와 저장해 둔 `git log` 출력 파싱 (git 실행 없음)."""
from __future__ import annotations
import re
from dataclasses import dataclass, field


class InputError(ValueError):
    """입력을 해석할 수 없을 때."""


@dataclass
class Message:
    source: str
    header: str
    body: list[str] = field(default_factory=list)  # 제목 다음 줄부터 (빈 줄 포함)
    header_line: int = 1


# 앞뒤 빈 줄은 제거하지만 제목과 본문 사이의 빈 줄까지 제거하지 않는다. 규칙 검사에서 구분 줄과 본문의 줄 위치를 사용할 수 있어야 하기 때문이다.
def parse_text(text: str, source: str = "<input>") -> Message:
    """메시지 한 건. git 이 넣는 '#' 주석 줄은 제거하고 앞뒤 빈 줄은 다듬는다."""
    lines = [l.rstrip("\r") for l in text.replace("\r\n", "\n").split("\n")
             if not l.startswith("#")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return Message(source, "", [], 1)
    return Message(source, lines[0], lines[1:], 1)


_COMMIT_RE = re.compile(r"^commit [0-9a-fA-F]{7,40}\b")


# 여러 메시지를 하나의 본문으로 검사하면 제목·본문 규칙을 커밋별로 판단할 수 없다. git-log 구획을 메시지 단위로 분리하고 결과의 소스에 커밋 정보를 붙인다.
def parse_git_log(text: str, source: str = "git-log") -> list[Message]:
    """기본 형식의 `git log` 출력에서 커밋별 메시지를 뽑는다 (본문 4칸 들여쓰기 기준)."""
    lines = text.replace("\r\n", "\n").split("\n")
    messages: list[Message] = []
    i = 0
    while i < len(lines):
        m = _COMMIT_RE.match(lines[i])
        if not m:
            i += 1
            continue
        commit_id = lines[i].split()[1][:12]
        i += 1
        while i < len(lines) and lines[i].strip():  # Author:/Date:/Merge: 헤더
            i += 1
        i += 1  # 헤더와 메시지 사이 빈 줄
        raw: list[str] = []
        while i < len(lines) and not _COMMIT_RE.match(lines[i]):
            line = lines[i]
            raw.append(line[4:] if line.startswith("    ") else line.strip())
            i += 1
        msg = parse_text("\n".join(raw), f"{source}:{commit_id}")
        messages.append(msg)
    if not messages:
        raise InputError("git log 출력에서 'commit <해시>' 항목을 찾지 못했습니다")
    return messages
