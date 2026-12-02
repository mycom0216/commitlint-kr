# CommitLint-KR

한국어 커밋 메시지 컨벤션 린터. Conventional Commits(`type(scope): 제목`)와 한국어 관습을 규칙 13종으로 검사합니다. 외부 의존성 없음(Python 3.10+ 표준 라이브러리), git 실행 없음.

## 사용
PowerShell 기준입니다.

```powershell
$env:PYTHONPATH = "src"
python -m commitlint_kr check samples/good.txt
python -m commitlint_kr check samples/bad_many.txt --format json
python -m commitlint_kr check --git-log samples/git-log.txt
"fix: 오류 수정" | python -m commitlint_kr check --stdin --fail-on info
python -I -m unittest discover -s tests
```

| 옵션 | 설명 |
|---|---|
| `파일...` | 파일 1개 = 메시지 1건. `-` 는 stdin |
| `--git-log 파일` | 저장해 둔 `git log` 기본 출력 파일 |
| `--config 파일` | 설정 JSON (기본: 현재 폴더의 `.commitlintrc.json`) |
| `--format md\|json` | 리포트 형식 (기본 md) |
| `--fail-on error\|warning\|info\|none` | 이 수준 이상이 있으면 종료 코드 1 (기본 error) |

종료 코드: **0** 정상 · **1** 기준 이상 발견 · **2** 입력·설정 오류

## 규칙
CK001 형식 · CK002 type · CK003 제목 길이(기본 50자) · CK004 마침표 · CK005 콜론 뒤 공백 · CK006 빈 제목 · CK007 본문 줄 길이(기본 72자, URL 제외) · CK008 제목-본문 빈 줄 · CK009 fix 이슈 번호(권장) · CK010 이모지(옵션) · CK011 영문 대문자 시작(옵션) · CK012 scope 필수(옵션) · CK013 빈 scope.
자세한 내용은 [요구사항 명세서](docs/02_요구사항명세서.md)를 참고하세요.

## 설정
`.commitlintrc.json` 예시는 [samples/commitlintrc.example.json](samples/commitlintrc.example.json)입니다. 알 수 없는 키와 잘못된 값은 오류(종료 코드 2)입니다.

## git 훅 (예시)
[hooks/commit-msg](hooks/commit-msg)를 대상 저장소의 `.git/hooks/commit-msg`로 복사해 사용합니다. 예시 스크립트이며 실제 저장소에서 실행해 검증하지는 않았습니다.

## 구조
```
src/commitlint_kr/  config · parser · rules · report · cli
samples/            샘플 메시지, git log, 예제 설정
hooks/              commit-msg 예시
tests/              unittest 36개
docs/               분석서·명세서·일정표·포트폴리오·순서도·데이터정의서
```

## 한계
- 글자(코드포인트) 수 기준이며 전각 문자의 표시 폭은 반영하지 않습니다.
- `git log` 기본 형식만 지원합니다.
- 이모지는 주요 유니코드 범위만 판별합니다.
- 자동 수정 기능은 없습니다.

문서는 [docs/](docs/) 참고.
