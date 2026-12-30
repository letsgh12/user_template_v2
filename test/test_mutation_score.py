"""Testy dla scripts/mutation_score.py."""

import json

import pytest

from scripts import mutation_score


def stats(**overrides):
    base = {"killed": 0, "timeout": 0, "survived": 0, "no_tests": 0, "skipped": 0, "total": 10}
    return base | overrides


def test_timeouts_count_as_detected_and_skipped_are_excluded():
    assert mutation_score.mutation_score(stats(killed=5, timeout=1, skipped=2)) == 75


def test_mutants_without_tests_lower_the_score():
    assert mutation_score.mutation_score(stats(killed=5, no_tests=5)) == 50


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (json.dumps(stats(killed=6)), 0),
        (json.dumps(stats(killed=5, survived=5)), 1),
        (json.dumps(stats(total=0)), 2),
        ("{}", 2),
        ("to nie json", 2),
    ],
)
def test_exit_codes_with_default_threshold(tmp_path, content, code):
    path = tmp_path / "stats.json"
    path.write_text(content, "utf-8")
    assert mutation_score.main([str(path)]) == code


def test_missing_report_is_an_error(tmp_path, capsys):
    assert mutation_score.main([str(tmp_path / "brak.json")]) == 2
    assert "Nie mogę odczytać raportu" in capsys.readouterr().err


def test_custom_threshold_and_output(tmp_path, capsys):
    path = tmp_path / "stats.json"
    path.write_text(json.dumps(stats(killed=6, timeout=1, survived=2, no_tests=1)), "utf-8")
    assert mutation_score.main([str(path), "--min", "70.5"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Mutation score: 70.0% (minimum 70.5%) FAIL",
        "Wykryte: 7, przeżyły: 2, bez testów: 1, razem: 10",
    ]
