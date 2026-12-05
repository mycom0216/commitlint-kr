import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from commitlint_kr.cli import main
from commitlint_kr.config import DEFAULTS, ConfigError, load_config
from commitlint_kr.parser import InputError, parse_git_log, parse_text
from commitlint_kr.report import Result, summarize
from commitlint_kr.rules import check_message

SAMPLES = ROOT / "samples"


def rules_of(text, **override):
    cfg = dict(DEFAULTS)
    cfg.update(override)
    return {f.rule for f in check_message(parse_text(text), cfg)}


class TestRules(unittest.TestCase):
    def test_good_message_is_clean(self):
        self.assertEqual(rules_of((SAMPLES / "good.txt").read_text(encoding="utf-8")), set())

    def test_not_conventional_format(self):
        self.assertIn("CK001", rules_of("로그인 버그 수정함"))

    def test_space_before_colon_is_format_error(self):
        self.assertIn("CK001", rules_of("feat : 추가"))

    def test_empty_message(self):
        self.assertEqual(rules_of(""), {"CK001"})
        self.assertEqual(rules_of("# 주석만 있는 메시지\n"), {"CK001"})

    def test_unknown_type_and_case_hint(self):
        findings = check_message(parse_text("Feat: 추가"), DEFAULTS)
        ck002 = [f for f in findings if f.rule == "CK002"]
        self.assertEqual(len(ck002), 1)
        self.assertIn("소문자 'feat'", ck002[0].message)
        self.assertIn("CK002", rules_of("hotfix: 긴급 수정"))

    def test_header_length_counts_characters(self):
        ok = "feat: " + "가" * 44      # 6 + 44 = 50
        too_long = "feat: " + "가" * 45  # 51
        self.assertNotIn("CK003", rules_of(ok))
        self.assertIn("CK003", rules_of(too_long))

    def test_header_length_configurable(self):
        self.assertIn("CK003", rules_of("feat: 로그인 추가", max_header_length=8))

    def test_trailing_period(self):
        self.assertIn("CK004", rules_of("docs: 설명 보강."))
        self.assertIn("CK004", rules_of("docs: 설명 보강。"))
        self.assertNotIn("CK004", rules_of("docs: 설명 보강.", allow_trailing_period=True))

    def test_colon_spacing(self):
        self.assertIn("CK005", rules_of("feat:추가"))
        self.assertIn("CK005", rules_of("feat:  추가"))
        self.assertNotIn("CK005", rules_of("feat: 추가"))

    def test_empty_subject(self):
        self.assertIn("CK006", rules_of("feat:"))
        self.assertIn("CK006", rules_of("feat(api): "))

    def test_body_line_length_and_url_exemption(self):
        long_line = "가" * 73
        self.assertIn("CK007", rules_of(f"feat: 추가\n\n{long_line}"))
        self.assertNotIn("CK007", rules_of("feat: 추가\n\n참고 https://example.com/" + "a" * 90))
        self.assertNotIn("CK007", rules_of(f"feat: 추가\n\n{long_line}", max_body_line_length=80))

    def test_blank_line_between_header_and_body(self):
        self.assertIn("CK008", rules_of("feat: 추가\n본문 바로 시작"))
        self.assertNotIn("CK008", rules_of("feat: 추가\n\n본문"))
        self.assertNotIn("CK008", rules_of("feat: 추가"))

    def test_fix_issue_recommendation(self):
        self.assertIn("CK009", rules_of("fix: 오류 수정"))
        self.assertNotIn("CK009", rules_of("fix: 오류 수정 #12"))
        self.assertNotIn("CK009", rules_of("fix: 오류 수정\n\nRefs ABC-123"))
        self.assertNotIn("CK009", rules_of("fix: 오류 수정", require_issue_for_fix=False))
        self.assertNotIn("CK009", rules_of("feat: 추가"))

    def test_ck009_is_info_severity(self):
        f = [x for x in check_message(parse_text("fix: 오류 수정"), DEFAULTS) if x.rule == "CK009"]
        self.assertEqual(f[0].severity, "info")

    def test_emoji_option(self):
        self.assertNotIn("CK010", rules_of("feat: 추가 \U0001F680"))
        self.assertIn("CK010", rules_of("feat: 추가 \U0001F680", no_emoji=True))
        self.assertIn("CK010", rules_of("feat: 추가\n\n본문 ✨", no_emoji=True))

    def test_lowercase_subject_option(self):
        self.assertNotIn("CK011", rules_of("feat: Add login"))
        self.assertIn("CK011", rules_of("feat: Add login", lowercase_subject=True))
        self.assertNotIn("CK011", rules_of("feat: 로그인", lowercase_subject=True))

    def test_scope_rules(self):
        self.assertIn("CK012", rules_of("feat: 추가", require_scope=True))
        self.assertNotIn("CK012", rules_of("feat(api): 추가", require_scope=True))
        self.assertIn("CK013", rules_of("feat(): 추가"))

    def test_breaking_bang_is_accepted(self):
        self.assertEqual(rules_of("feat(api)!: 응답 형식 변경"), set())

    def test_merge_and_revert_ignored_by_default(self):
        self.assertEqual(rules_of("Merge branch 'x' into main"), set())
        self.assertEqual(rules_of('Revert "feat: 추가"'), set())
        self.assertIn("CK001", rules_of("Merge branch 'x' into main", ignore_merge=False))

    # 메시지 편집기나 CI에서 고칠 위치를 바로 표시하려면 규칙 ID 외에 줄 위치도 보존해야 한다.
    def test_findings_have_line_numbers(self):
        findings = check_message(parse_text("feat: 추가\n본문\n" + "가" * 80), DEFAULTS)
        by_rule = {f.rule: f.line for f in findings}
        self.assertEqual(by_rule["CK008"], 2)
        self.assertEqual(by_rule["CK007"], 3)


class TestParser(unittest.TestCase):
    def test_comment_lines_and_blank_edges_removed(self):
        m = parse_text("\n\nfeat: 추가\n\n본문\n# 주석\n\n")
        self.assertEqual(m.header, "feat: 추가")
        self.assertEqual(m.body, ["", "본문"])

    def test_git_log_parsing(self):
        msgs = parse_git_log((SAMPLES / "git-log.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(msgs), 5)
        self.assertEqual(msgs[0].header, "feat(order): 주문 취소 API 추가")
        self.assertEqual(msgs[0].body[1], "취소 가능 상태(결제 전, 배송 전)에서만 허용한다.")
        self.assertTrue(msgs[0].source.endswith(":9f1c2a7d3b5e"))

    def test_git_log_without_commits_is_input_error(self):
        with self.assertRaises(InputError):
            parse_git_log("아무 내용")


class TestConfig(unittest.TestCase):
    def _write(self, d, data):
        p = Path(d) / ".commitlintrc.json"
        p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return p

    def test_defaults_when_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load_config(cwd=d), DEFAULTS)

    def test_override_and_discovery(self):
        with tempfile.TemporaryDirectory() as d:
            self._write(d, {"max_header_length": 30})
            cfg = load_config(cwd=d)
            self.assertEqual(cfg["max_header_length"], 30)
            self.assertEqual(cfg["types"], DEFAULTS["types"])

    def test_invalid_configs(self):
        with tempfile.TemporaryDirectory() as d:
            for bad in ({"nope": 1}, {"max_header_length": 0}, {"no_emoji": "yes"},
                        {"types": []}, {"max_header_length": True}, [1, 2]):
                with self.assertRaises(ConfigError, msg=str(bad)):
                    load_config(self._write(d, bad))
            with self.assertRaises(ConfigError):
                load_config(self._write(d, "{깨진 json"))
            with self.assertRaises(ConfigError):
                load_config(Path(d) / "없는파일.json")

    def test_sample_example_config_is_valid(self):
        cfg = load_config(SAMPLES / "commitlintrc.example.json")
        self.assertTrue(cfg["require_scope"])


class TestCli(unittest.TestCase):
    def run_cli(self, *argv, stdin=""):
        out = io.StringIO()
        code = main(list(argv), stdin=io.StringIO(stdin), out=out)
        return code, out.getvalue()

    def test_good_file_exit_0(self):
        code, text = self.run_cli("check", str(SAMPLES / "good.txt"))
        self.assertEqual(code, 0)
        self.assertIn("문제 없음", text)

    def test_bad_file_exit_1_with_json(self):
        code, text = self.run_cli("check", str(SAMPLES / "bad_many.txt"), "--format", "json")
        self.assertEqual(code, 1)
        data = json.loads(text)
        found = set(data["summary"]["by_rule"])
        self.assertTrue({"CK002", "CK003", "CK005", "CK007", "CK008"} <= found, found)

    def test_fail_on_levels(self):
        f = str(SAMPLES / "fix_no_issue.txt")  # CK004(error) + CK009(info)
        self.assertEqual(self.run_cli("check", f)[0], 1)
        self.assertEqual(self.run_cli("check", f, "--fail-on", "none")[0], 0)
        with tempfile.TemporaryDirectory() as d:
            only_info = Path(d) / "m.txt"
            only_info.write_text("fix: 오류 수정\n", encoding="utf-8")
            self.assertEqual(self.run_cli("check", str(only_info))[0], 0)
            self.assertEqual(self.run_cli("check", str(only_info), "--fail-on", "info")[0], 1)

    def test_stdin_input(self):
        code, text = self.run_cli("check", "--stdin", "--format", "json", stdin="docs: 문서 추가\n")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(text)["results"][0]["source"], "<stdin>")

    # 여러 커밋을 입력하면 커밋과 이슈의 수가 다를 수 있다. 리포트에서 두 집계가 섞이지 않는지 검증한다.
    def test_git_log_summary_counts(self):
        code, text = self.run_cli("check", "--git-log", str(SAMPLES / "git-log.txt"),
                                  "--format", "json")
        data = json.loads(text)
        self.assertEqual(data["summary"]["messages"], 5)
        self.assertEqual(data["summary"]["clean"], 3)  # feat, fix(#42), Merge(무시)
        self.assertEqual(data["summary"]["with_errors"], 2)  # Update README, 마침표 test
        self.assertEqual(code, 1)

    def test_missing_file_and_bad_config_exit_2(self):
        self.assertEqual(self.run_cli("check", "없는파일.txt")[0], 2)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "c.json"
            bad.write_text('{"nope": 1}', encoding="utf-8")
            self.assertEqual(
                self.run_cli("check", str(SAMPLES / "good.txt"), "--config", str(bad))[0], 2)

    def test_config_changes_result(self):
        cfg = str(SAMPLES / "commitlintrc.example.json")  # scope 필수, types 6종, 이모지 금지
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "m.txt"
            m.write_text("style: 들여쓰기 정리\n", encoding="utf-8")
            self.assertEqual(self.run_cli("check", str(m))[0], 0)               # 기본 설정: 통과
            self.assertEqual(self.run_cli("check", str(m), "--config", cfg)[0], 1)  # style 미허용+scope 필수
        self.assertEqual(self.run_cli("check", str(SAMPLES / "good.txt"), "--config", cfg)[0], 0)

    def test_markdown_escapes_pipes(self):
        code, text = self.run_cli("check", "--stdin", stdin="feat: a | b.\n")
        self.assertIn("CK004", text)
        self.assertEqual(code, 1)

    def test_summarize_clean_counts(self):
        a = Result(parse_text("feat: 추가"), [])
        s = summarize([a])
        self.assertEqual((s["messages"], s["clean"], s["with_errors"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
