#!/usr/bin/env python3
"""Liczy mutation score z raportu mutmut i sprawdza minimalny próg.

    mutmut run && mutmut export-cicd-stats
    python3 scripts/mutation_score.py mutants/mutmut-cicd-stats.json --min 60

Wynik = (killed + timeout) / (total - skipped). Mutanty bez testów obniżają wynik.
Kod wyjścia: 0 = próg osiągnięty, 1 = wynik za niski, 2 = brak poprawnych danych.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def mutation_score(stats: dict) -> float:
    """Zwraca procent wykrytych mutantów."""
    tested = stats["total"] - stats["skipped"]
    if tested <= 0:
        raise ValueError("raport nie zawiera żadnych mutantów")
    return 100 * (stats["killed"] + stats["timeout"]) / tested


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stats", type=Path, help="plik mutmut-cicd-stats.json")
    parser.add_argument("--min", type=float, default=60, help="minimalny wynik w procentach")
    args = parser.parse_args(argv)

    try:
        stats = json.loads(args.stats.read_text("utf-8"))
        score = mutation_score(stats)
    except (OSError, ValueError, KeyError) as error:
        print(f"Nie mogę odczytać raportu mutmut: {error!r}", file=sys.stderr)
        return 2

    ok = score >= args.min
    print(f"Mutation score: {score:.1f}% (minimum {args.min:g}%) {'OK' if ok else 'FAIL'}")
    print(
        f"Wykryte: {stats['killed'] + stats['timeout']}, przeżyły: {stats['survived']}, "
        f"bez testów: {stats['no_tests']}, razem: {stats['total']}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
