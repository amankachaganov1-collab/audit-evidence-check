"""An AI's audit conclusion counts only if its evidence is really there.

The control under test: access is approved by someone else, before it is granted. A model proposes a
verdict and cites a file, a line and a quote. This check opens the file and re-derives the verdict
from the text it finds there. The model's words are never used as evidence.
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Any


class Verdict(str, Enum):
    PASS = "PASS"
    EXCEPTION = "EXCEPTION"  # the evidence is there and shows the control failed
    GAP = "GAP"  # the evidence is missing or does not hold: a person decides


@dataclass(frozen=True)
class Cited:
    value: str
    source: str  # "tickets/REQ-101.txt:4"
    sha256: str  # of the whole file, so a later change to the evidence shows


@dataclass(frozen=True)
class Finding:
    sample: str
    model_said: str
    verdict: Verdict
    reason: str
    evidence: tuple[Cited, ...] = ()

    @property
    def overturned(self) -> bool:
        return self.model_said != self.verdict.value


class _Gap(Exception):
    pass


FIELDS = {"approver": "Approved by", "approved_on": "Approved on"}


def _open_citation(folder: Path, sample: str, field: str, citation: Any) -> Cited:
    if not isinstance(citation, Mapping):
        raise _Gap(f"no citation for '{FIELDS[field]}'")
    name, number, quote = citation.get("file"), citation.get("line"), citation.get("quote")
    if not isinstance(name, str) or type(number) is not int or not isinstance(quote, str):
        raise _Gap(f"the citation for '{FIELDS[field]}' is incomplete")

    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise _Gap(f"{name} is not in the evidence folder")
    raw = path.read_bytes()
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        raise _Gap(f"{name} is not readable text") from None

    if f"Request: {sample}" not in lines:
        raise _Gap(f"{name} is about another request")
    if not 1 <= number <= len(lines) or lines[number - 1].strip() != quote.strip():
        raise _Gap(f"the quote '{quote}' is not on line {number} of {name}")
    label, _, value = lines[number - 1].partition(":")
    if label.strip() != FIELDS[field] or not value.strip():
        raise _Gap(f"line {number} of {name} does not state '{FIELDS[field]}'")
    return Cited(value.strip(), f"{name}:{number}", hashlib.sha256(raw).hexdigest())


def _parse_date(text: str, where: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise _Gap(f"'{text}' in {where} is not a date") from None


def check_sample(folder: Path, row: Mapping[str, str], answer: Any) -> Finding:
    sample = row["request"]
    if not isinstance(answer, Mapping):
        return Finding(sample, "nothing", Verdict.GAP, "the model skipped this sample")
    said = str(answer.get("verdict", "nothing"))
    evidence: list[Cited] = []
    try:
        for field in FIELDS:
            evidence.append(_open_citation(folder, sample, field, answer.get(field)))
        approver, approved_on = evidence
        approved = _parse_date(approved_on.value, approved_on.source)
        granted = _parse_date(row["granted_on"], "population.csv")
    except _Gap as gap:
        return Finding(sample, said, Verdict.GAP, str(gap), tuple(evidence))

    if approver.value.casefold() == row["employee"].strip().casefold():
        verdict, reason = Verdict.EXCEPTION, f"{row['employee']} approved their own access"
    elif approved > granted:
        verdict, reason = Verdict.EXCEPTION, f"granted {granted}, approved only on {approved}"
    else:
        verdict, reason = Verdict.PASS, f"{approver.value} approved on {approved}, granted {granted}"
    return Finding(sample, said, verdict, reason, tuple(evidence))


def check_all(folder: Path, answers: Mapping[str, Any]) -> list[Finding]:
    """One finding for every row of the population, whether or not the model mentioned it."""
    with (folder / "population.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    names = [row["request"] for row in rows]
    if not names or len(set(names)) != len(names):
        raise ValueError("The population is empty or lists a request twice.")
    if unknown := set(answers) - set(names):
        raise ValueError(f"The model answered for requests outside the population: {sorted(unknown)}")
    return [check_sample(folder, row, answers.get(row["request"])) for row in rows]
