"""Proste testy dla scripts/check.py (uruchom: pytest)."""

import subprocess
import sys
from pathlib import Path

from scripts import check

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"


def test_build_steps_check_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=False)}
    assert "--check" in steps["ruff format"]
    assert "--fix" not in steps["ruff check"]
    assert "-check" in steps["terraform fmt"]


def test_build_steps_fix_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=True)}
    assert "--fix" in steps["ruff check"]
    assert "--check" not in steps["ruff format"]
    assert "-check" not in steps["terraform fmt"]


def test_run_skips_missing_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "narzedzie-ktorego-nie-ma-xyz")
    assert check.run(step) is True
    assert "SKIP" in capsys.readouterr().out


def test_help_exits_zero():
    result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "--fix" in result.stdout


def test_build_steps_exact_commands(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.build_steps(fix=False) == [
        check.Step("ruff check", "ruff", ["ruff", "check", "scripts"], "ruff"),
        check.Step("ruff format", "ruff", ["ruff", "format", "scripts", "--check"], "ruff"),
        check.Step(
            "terraform fmt",
            "terraform",
            ["terraform", "fmt", "-recursive", "-check", "-diff"],
            "terraform",
        ),
    ]


def test_validate_runs_only_after_terraform_init(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    (tmp_path / ".terraform").mkdir()
    assert check.build_steps(fix=True)[-1] == check.Step(
        "terraform validate", "terraform", ["terraform", "validate"], "terraform"
    )


def python_step(code):
    return check.Step("krok", "ruff", [sys.executable, "-c", code], sys.executable)


def test_run_success_hides_tool_output(capsys):
    assert check.run(python_step("print('szczegóły')")) is True
    assert capsys.readouterr().out == "OK    krok\n"


def test_run_failure_shows_stdout_and_stderr(capsys):
    code = "import sys; print('na stdout'); print('na stderr', file=sys.stderr); sys.exit(3)"
    assert check.run(python_step(code)) is False
    assert capsys.readouterr().out == "FAIL  krok\nna stdout\nna stderr\n"


def test_run_uses_project_root(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.run(python_step("open('slad.txt', 'w').close()")) is True
    assert (tmp_path / "slad.txt").exists()


def run_main(monkeypatch, *args, failing=()):
    """Uruchamia main() bez prawdziwych narzędzi. Zwraca kod wyjścia i wykonane kroki."""
    executed = []

    def fake_run(step):
        executed.append(step)
        return step.name not in failing

    monkeypatch.setattr(check, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["check.py", *args])
    return check.main(), executed


def test_main_success(monkeypatch, capsys):
    code, executed = run_main(monkeypatch)
    assert code == 0
    assert executed == check.build_steps(fix=False)
    assert capsys.readouterr().out == "\nWszystko OK.\n"


def test_main_reports_every_failed_step(monkeypatch, capsys):
    code, executed = run_main(monkeypatch, failing=("ruff check", "terraform fmt"))
    assert code == 1
    assert len(executed) >= 3
    assert capsys.readouterr().out == "\nNiepowodzenia: ruff check, terraform fmt\n"


def test_main_fix_and_skip_options(monkeypatch):
    _, executed = run_main(monkeypatch, "--fix", "--skip", "terraform")
    assert [step.cmd for step in executed] == [
        ["ruff", "check", "scripts", "--fix"],
        ["ruff", "format", "scripts"],
    ]
