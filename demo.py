"""Synthetic audit sample, no API key, no install: python demo.py"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from evidence_check import check_all

FOLDER = Path(__file__).parent / "sample"


def main() -> int:
    answers = json.loads((FOLDER / "model_answers.json").read_text(encoding="utf-8"))
    findings = check_all(FOLDER, answers)

    print("Control: access is approved by someone else, before it is granted\n")
    print(f"{'sample':<9}{'model':<9}{'checked':<11}why")
    for f in findings:
        source = f"  [{', '.join(c.source for c in f.evidence)}]" if f.evidence else ""
        print(f"{f.sample:<9}{f.model_said:<9}{f.verdict.value:<11}{f.reason}{source}")

    said = Counter(f.model_said for f in findings)
    checked = Counter(f.verdict.value for f in findings)
    print(f"\nmodel:   {said['PASS']} of {len(findings)} pass")
    print(f"checked: {checked['PASS']} pass, {checked['EXCEPTION']} exceptions, {checked['GAP']} gaps for a person")
    return 0 if checked == {"PASS": 2, "EXCEPTION": 2, "GAP": 4} else 1


if __name__ == "__main__":
    sys.exit(main())
