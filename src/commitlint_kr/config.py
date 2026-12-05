"""JSON 설정(.commitlintrc.json) 로드와 검증."""
from __future__ import annotations
import json
from pathlib import Path

DEFAULTS: dict = {
    "types": ["feat", "fix", "docs", "style", "refactor", "perf",
              "test", "build", "ci", "chore", "revert"],
    "max_header_length": 50,       # 제목 줄(type 포함) 최대 글자 수
    "max_body_line_length": 72,    # 본문 한 줄 최대 글자 수 (URL 줄은 제외)
    "require_scope": False,
    "require_issue_for_fix": True,  # fix 에 이슈 번호 권장 (INFO)
    "no_emoji": False,
    "lowercase_subject": False,    # 제목 첫 글자 영문 대문자 금지
    "allow_trailing_period": False,
    "ignore_merge": True,          # Merge / Revert "..." 자동 메시지 건너뜀
}

CONFIG_FILENAME = ".commitlintrc.json"


class ConfigError(ValueError):
    """설정 파일이 잘못되었을 때."""


# 기본 정책 사전에 사용자 설정을 겹쳐 씌운다. 모르는 설정명과 값 타입을 미리 거절해야 오타나 잘못된 설정이 기본값으로 조용히 작동하는 일을 막을 수 있다.
def _validate(user: dict) -> dict:
    unknown = sorted(set(user) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"알 수 없는 설정 키: {', '.join(unknown)}")
    cfg = dict(DEFAULTS)
    for key, value in user.items():
        default = DEFAULTS[key]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ConfigError(f"'{key}'는 true/false여야 합니다")
        elif isinstance(default, int):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ConfigError(f"'{key}'는 1 이상의 정수여야 합니다")
        else:  # types
            if (not isinstance(value, list) or not value
                    or not all(isinstance(t, str) and t for t in value)):
                raise ConfigError("'types'는 비어 있지 않은 문자열 배열이어야 합니다")
        cfg[key] = value
    return cfg


def load_config(path: str | Path | None = None, cwd: str | Path | None = None) -> dict:
    """path 가 있으면 그 파일을, 없으면 cwd 의 .commitlintrc.json 을, 둘 다 없으면 기본값."""
    if path is None:
        candidate = Path(cwd or Path.cwd()) / CONFIG_FILENAME
        if not candidate.is_file():
            return dict(DEFAULTS)
        path = candidate
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise ConfigError(f"설정 파일을 읽을 수 없습니다: {e}") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"설정 파일이 올바른 JSON이 아닙니다: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError("설정 파일의 최상위는 객체여야 합니다")
    return _validate(data)
