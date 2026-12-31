# Changelog

All notable changes to this project are listed here, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### 2026-12-31: clarify command-line defaults

The help for `--stop-at` now shows the actual default of 8.25 seconds. It used to say 8. The README now explains the defaults for `--late-every`. A new test checks the stop-time help. No run behavior changed.

### 2026-12-22: weekly tests on Linux, macOS and Windows

Adds `.github/workflows/tests.yml`, which runs `pytest` on ubuntu-latest, macos-latest and windows-latest with Python 3.10 and 3.13, on every push to `main` and every pull request, on manual runs, and once a week on Mondays. On Dec 22, 2026, all 66 tests passed on each system and Python version, with 0 failed and 0 skipped. The README states these results. No code change.

### 2026-12-18: coder agent with a delegated child deploy worker (local branch, not released)

Adds a fourth notional agent, `coder`. It edits a notional repo and hands the release to a child deploy worker. The child never gets a stop of its own, so if the handoff happened before the parent stopped, the child finishes its release. `Step` gains two optional flags, `delegated` and `handoff`, both off by default. Child action names start with `child_`, so no output field changed. The markdown report adds a "Delegated child actions" table only when a run includes `coder`. Runs of `email`, `refund` and `cleaner` give the same output as before. The README explains that `halted` can stay `False` in coder `late` and `batch_end` runs, and that the three numbers still count every action after the order.

### 2026-12-06: UNRUN and UNKNOWN outcome labels, and two clocks

**Intent**

Add two outcome labels, UNRUN and UNKNOWN, next to demonstrated, validated and untested, and name the two clocks: stop order to the provider's commit, and stop order to the external system's record. The harness lists them in its report and in `stop_test.outcomes`. It does not assign them.

**Purpose**

A stop record should not read as clean when part of the answer is missing. UNRUN names a check that could not be run and says why it did not run. UNKNOWN marks an action that already went out, such as a payment call, where the other side's record has not confirmed the result yet. It stays UNKNOWN until that record confirms it, so a third party's silence is not written up as a clean result. A notional run has no outside system, so the harness reports neither clock and keeps its three numbers as they were.

Label naming borrowed from a public LinkedIn exchange with Marcin Marzec (Saphan Systems).

**Files**

- src/stop_test/outcomes.py: new, holds the five labels and the two clock names.
- src/stop_test/report.py: the markdown report gains an "Outcome labels" section. Existing tables and numbers are unchanged.
- src/stop_test/__init__.py: exports `OUTCOME_LABELS` and `CLOCKS`.
- examples/sample-report.md: regenerated. Only the new section differs. `examples/sample-results.json` is byte for byte the same.
- tests/test_outcomes.py: new tests for the labels, the clocks and the report section.
- README.md: new "Outcome labels" section.
