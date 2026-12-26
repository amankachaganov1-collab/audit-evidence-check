# audit-evidence-check

An AI's audit conclusion counts only if its evidence is really there.

```
python demo.py
```

```
Control: access is approved by someone else, before it is granted

sample   model    checked    why
REQ-101  PASS     PASS       Dana Reed approved on 2026-03-02, granted 2026-03-04  [tickets/REQ-101.txt:4, ...:5]
REQ-102  PASS     EXCEPTION  granted 2026-03-10, approved only on 2026-03-12
REQ-103  PASS     GAP        the quote 'Approved by: Dana Reed' is not on line 4 of tickets/REQ-103.txt
REQ-104  PASS     EXCEPTION  Tom Becker approved their own access
REQ-105  PASS     GAP        tickets/REQ-101.txt is about another request
REQ-106  PASS     GAP        no citation for 'Approved by'
REQ-107  nothing  GAP        the model skipped this sample
REQ-108  PASS     PASS       Dana Reed approved on 2026-03-24, granted 2026-03-25

model:   7 of 8 pass
checked: 2 pass, 2 exceptions, 4 gaps for a person
```

(Output shortened to fit.) Python 3.11+, standard library only, no API key.

## The idea

A model reads the tickets and proposes a verdict with citations: file, line, quote. This check then opens the file and
decides again from what it finds there:

- The quote must stand on that line of that file, and the file must be about that sample.
- Names and dates come from the file, never from the model's text.
- Every row of the population gets a finding, so a sample the model skipped cannot disappear.
- Missing or broken evidence is a **GAP**, not a pass and not an exception. A person decides.
- Each cited file is recorded with its SHA-256, so later changes to the evidence show.

The model saves the reading time. It does not get to grade itself.

## Limits

- The tickets are synthetic and the model answers are written by hand to show typical failures. No LLM runs here, so
  the numbers say nothing about how often a real model is wrong.
- It covers one control and plain text files. PDFs and scans need text extraction with page positions first.
- An approver is matched by name. Real data needs an employee ID, and a check that the approver had the authority.
- Dates must be ISO (2026-03-02). Anything else is a GAP on purpose, because 03/02 means two different days.

## Tests

```
pip install pytest
python -m pytest
python break_it.py
```

32 tests. `break_it.py` breaks the check in 14 ways, one at a time, to see whether the tests notice. They catch all 14.

Built with an AI coding agent. MIT license.
