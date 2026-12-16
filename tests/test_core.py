import json

from parity.cli import main
from parity.core import (
    EnvVar,
    check_required,
    compare,
    parse_dotenv,
    parse_required,
    render_example,
    render_json,
    render_text,
)


def test_parse_basic_dotenv():
    text = "FOO=bar\nBAZ=qux\n# comment\n\nexport N=42\n"
    assert parse_dotenv(text) == {"FOO": "bar", "BAZ": "qux", "N": "42"}


def test_parse_quoted_values():
    text = 'A="hello world"\nB=\'single quoted\'\n'
    parsed = parse_dotenv(text)
    assert parsed["A"] == "hello world"
    assert parsed["B"] == "single quoted"


def test_parse_inline_comment():
    assert parse_dotenv("URL=postgres://x # db url\n")["URL"] == "postgres://x"


def test_secret_value_is_masked():
    v = EnvVar("AWS_SECRET_ACCESS_KEY", "supersecretvalue123")
    display = v.display_value()
    assert "supersecret" not in display
    assert "sha256" in display


def test_non_secret_value_shown():
    assert EnvVar("LOG_LEVEL", "debug").display_value() == "debug"


def test_compare_detects_all_drift():
    base = {"A": "1", "B": "2", "C": "3"}
    cand = {"A": "1", "B": "changed", "D": "4"}
    changes = compare(base, cand)
    codes = {(c.code, c.key) for c in changes}
    assert ("KEY_REMOVED", "C") in codes
    assert ("VALUE_CHANGED", "B") in codes
    assert ("KEY_ADDED", "D") in codes


def test_identical_envs_no_changes():
    env = {"A": "1", "B": "2"}
    assert compare(env, dict(env)) == []


def test_check_required():
    changes = check_required({"A": "1"}, ["A", "B", "C"])
    assert [c.key for c in changes] == ["B", "C"]
    assert all(c.severity == "error" for c in changes)


def test_parse_required_ignores_comments():
    assert parse_required("A\n# note\n\nB\n") == ["A", "B"]


def test_json_report_masks_secret_changes():
    base, cand = {"DB_PASSWORD": "old"}, {"DB_PASSWORD": "new"}
    data = json.loads(render_json(compare(base, cand), base, cand))
    assert data[0]["code"] == "VALUE_CHANGED"
    assert "old" not in data[0]["baseline_value"]
    assert "new" not in data[0]["candidate_value"]


def test_text_report_no_drift():
    assert "no configuration drift" in render_text([], {}, {})


def test_cli_diff_and_fail(tmp_path):
    b = tmp_path / "dev.env"
    c = tmp_path / "prod.env"
    b.write_text("PORT=8080\nDEBUG=true\n", encoding="utf-8")
    c.write_text("PORT=9090\nDEBUG=true\n", encoding="utf-8")
    assert main(["diff", str(b), str(c)]) == 0
    assert main(["diff", str(b), str(c), "--fail-on-drift"]) == 1


def test_cli_required_gate(tmp_path):
    b = tmp_path / "dev.env"
    c = tmp_path / "prod.env"
    r = tmp_path / "required.txt"
    b.write_text("A=1\n", encoding="utf-8")
    c.write_text("A=1\n", encoding="utf-8")
    r.write_text("A\nDATABASE_URL\n", encoding="utf-8")
    assert main(["diff", str(b), str(c), "--required", str(r), "--fail-on-drift"]) == 1



def test_render_example_blanks_secret_values():
    env = parse_dotenv("APP_NAME=demo\nDB_PASSWORD=sup3rs3cret\nAPI_KEY=abc123\nPORT=8080\n")
    out = render_example(env)
    assert "APP_NAME=demo" in out
    assert "PORT=8080" in out
    assert "DB_PASSWORD=" in out and "sup3rs3cret" not in out
    assert "API_KEY=" in out and "abc123" not in out


def test_cli_init_generates_example(tmp_path):
    src = tmp_path / ".env"
    src.write_text("APP_NAME=demo\nSECRET_TOKEN=verysecretvalue\n", encoding="utf-8")
    out = tmp_path / ".env.example"
    assert main(["init", str(src), "-o", str(out)]) == 0
    content = out.read_text(encoding="utf-8")
    assert "APP_NAME=demo" in content
    assert "verysecretvalue" not in content
    # second run without --force should refuse
    assert main(["init", str(src), "-o", str(out)]) == 2
    assert main(["init", str(src), "-o", str(out), "--force"]) == 0
