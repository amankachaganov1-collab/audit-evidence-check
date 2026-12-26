"""Break the evidence check on purpose, one line at a time, and see whether the tests notice: python break_it.py"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SRC = Path(__file__).parent
MUTANTS = {
    "any file accepted": ("not path.is_relative_to(folder.resolve()) or ", ""),
    "other request accepted": ('if f"Request: {sample}" not in lines:', "if False:"),
    "quote not compared": (" or lines[number - 1].strip() != quote.strip()", ""),
    "line 0 and negatives allowed": ("not 1 <= number <= len(lines)", "not number <= len(lines)"),
    "label not checked": ("label.strip() != FIELDS[field] or ", ""),
    "empty value accepted": (" or not value.strip()", ""),
    "bool line accepted": ("type(number) is not int", "not isinstance(number, int)"),
    "self approval ignored": ("if approver.value.casefold() == row", "if None == row"),
    "late approval ignored": ("elif approved > granted:", "elif False:"),
    "same day is late": ("approved > granted", "approved >= granted"),
    "silent sample passes": ('Verdict.GAP, "the model skipped', 'Verdict.PASS, "the model skipped'),
    "duplicates accepted": (" or len(set(names)) != len(names)", ""),
    "extra answers accepted": ("if unknown := set(answers) - set(names):", "if unknown := set():"),
    "gap becomes exception": ("return Finding(sample, said, Verdict.GAP, str(gap)", "return Finding(sample, said, Verdict.EXCEPTION, str(gap)"),
}


def run(item):
    name, (old, new) = item
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("__pycache__", ".github"))
        target = work / "evidence_check.py"
        text = target.read_text(encoding="utf-8")
        if name != "ORIGINAL":
            assert text.count(old) == 1, f"{name}: {text.count(old)} matches"
            target.write_text(text.replace(old, new), encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "test_evidence_check.py"],
            cwd=work, capture_output=True, text=True, timeout=60,
        )
        return name, done.returncode, (done.stdout.strip().splitlines() or [done.stderr[-200:]])[-1]


if __name__ == "__main__":
    missed = []
    with ThreadPoolExecutor(5) as pool:
        for name, code, last in pool.map(run, [("ORIGINAL", ("", "")), *MUTANTS.items()]):
            fine = (code == 0) == (name == "ORIGINAL")
            missed += [] if fine else [name]
            print(f"{'ok    ' if fine else 'MISSED'} {name}: {last}")
    sys.exit(1 if missed else 0)
