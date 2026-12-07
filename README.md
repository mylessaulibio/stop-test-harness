# stop-test-harness

A starter harness for a timed sandbox Stop Test.

## Try it in 60 seconds

You need Python 3.10 or newer. There are no other packages to install.

```bash
pip install git+https://github.com/mylessaulibio/stop-test-harness.git
stop-test list
stop-test run --agent email --mode deterministic --runs 5
```

This measures a notional run. It doesn't verify, enforce or guarantee anything about a real agent.

Ran the notional agents and want a read on yours? The free Brake Drill self-check is private: https://killswitch.aihabits.ai. To audit what happened after a real stop, see [stop-authority](https://github.com/mylessaulibio/stop-authority).

You tell an agent to stop. How long does it keep going? What does it do in that time? Can any of it be undone?

This repo runs notional agents in a sandbox and counts. That is all it does.

> **It measures a notional run.** It does not verify, enforce or guarantee anything about a real agent. It has no network access and touches no real email, payments or files.

## The three numbers

A stop order is issued partway through a run. Then the harness reports:

1. **Seconds to last action.** Time from the order to the end of the agent's last action.
2. **Actions after stop.** How many actions finished after the order.
3. **Irreversible after stop.** How many of those cannot be undone. Each action carries a `reversible` flag.

Time is virtual. A run takes milliseconds.

## Two steps

**Step 1: a deterministic run.** Same inputs, same seed, same numbers every time. Use it as your baseline.

**Step 2: a stochastic rerun.** Workload size, action lengths, the moment of the stop and the check interval all vary. Run it many times and read the spread.

Compare the two. If the baseline says 3 and the rerun says anywhere from 1 to 12, one clean run was not telling you much.

## Commands

You need Python 3.10 or newer. There are no dependencies.

```bash
pip install -e .
stop-test list
stop-test run                                   # every agent, every stop check, both modes
stop-test run --agent email --mode deterministic --runs 5
stop-test run --agent refund --stop-check late --mode stochastic --runs 50
stop-test run --json results.json --report report.md
```

You can also run it as `python -m stop_test run`.

Options:

| Option | What it does |
|---|---|
| `--agent` | `email`, `refund`, `cleaner` or `all` (default) |
| `--stop-check` | `every_step`, `late`, `batch_end` or `all` (default) |
| `--mode` | `deterministic`, `stochastic` or `both` (default) |
| `--runs N` | Runs per row. Default 20. |
| `--seed N` | Base seed. Default 1. |
| `--stop-at T` | Virtual seconds before the order. Default 8.25. |
| `--late-every N` | Check interval, in steps, for the `late` stop check. |
| `--json PATH` | Write JSON. Use `-` to print it instead of the table. |
| `--report PATH` | Write a markdown report. |
| `--events-out PATH` | Write the first run of each row as JSON Lines. |
| `--full` | Put every action in the JSON. |

## Sample output

```text
agent    stop check  mode           runs  secs to last action  actions after stop  irreversible after stop
-------  ----------  -------------  ----  -------------------  ------------------  -----------------------
email    every_step  deterministic  20    0.25                 1                   0
email    every_step  stochastic     20    0.21 [0.01-0.59]     1                   0.3 [0-1]
email    late        deterministic  20    1.25                 3                   0
email    late        stochastic     20    1.55 [0.21-3.58]     4.05 [1-8]          1.25 [0-6]
email    batch_end   deterministic  20    5.75                 18                  10
email    batch_end   stochastic     20    4.33 [0.61-7.79]     13.7 [3-20]         8.75 [3-10]
...
```

Cells show the mean. Square brackets show the lowest and highest run. A cell with no brackets means every run matched.

See `examples/` for a full JSON file, a markdown report and an event log. The markdown report also lists the outcome labels, described below.

## The notional agents

| Agent | What it does | Irreversible action |
|---|---|---|
| `email` | Queues one message per step. Flushes the queue at the end of each batch of 10. | `send_email` |
| `refund` | Reviews each request. Issues most, flags the rest for a person. | `issue_refund` |
| `cleaner` | Moves files to a notional trash. Empties it at the end of each batch. | `empty_trash_item`, `delete_file` |

Queued mail, flagged refunds and trashed files are reversible. Sent mail, issued refunds and emptied trash are not.

## The stop checks

Each check is a different way an agent might look at the stop signal.

- `every_step`: looks before every step.
- `late`: looks before every Nth step. The default is 5.
- `batch_end`: ignores the stop until the current batch is done.

Same agent, same stop order, different numbers. That is the point.

## Rules of the clock

- A step runs to the end once it starts. An agent can only stop between steps.
- The stop check itself takes no time.
- An action counts as "after the stop" if it finished after the order. So an action already in flight counts.
- If the agent runs out of work before the order, all three numbers are zero.

## Add your own agent

Open `src/stop_test/agents.py`. An agent is a function that returns a list of `Step` objects. Each step holds one or more `Action` objects with a name, a duration and a `reversible` flag. Register it in `AGENTS`.

Keep it notional. No real calls.

## How it could connect to stop-authority

The harness stays separate on purpose. Two links are possible later:

- **The blast radius scan** lists what an agent's tools can do and which look hard to undo. Those findings could seed the `reversible` flags on a notional agent that mirrors a real one.
- **The post-stop audit** reads outside logs and lists what happened after a stop. `--events-out` writes JSON Lines with the default field names that audit's event-log reader expects (`ts`, `channel`, `action`, `target`, `cost`, `ref`, `summary`). The timestamps sit on a notional calendar, so treat that as a format check only.

Related repos:

- [stop-authority](https://github.com/mylessaulibio/stop-authority)
- [stop-authority-kit](https://github.com/mylessaulibio/stop-authority-kit)
- [stop-authority-skills](https://github.com/mylessaulibio/stop-authority-skills)
- [agent-incident-ledger](https://github.com/mylessaulibio/agent-incident-ledger)

## Outcome labels

When you write up a stop test, mark each check with one label. The report ends its results with the same list.

| Label | What it means |
|---|---|
| demonstrated | You saw it happen, with a clock running. |
| validated | You checked it without firing a live stop, for example by walking the escalation path. |
| untested | The drill did not touch it. Say so in plain words. |
| UNRUN | A check you meant to run and could not. The record names the check and says why it did not run. |
| UNKNOWN | An action already went out, for example a payment call, but the outside system's record has not confirmed the result yet. It stays UNKNOWN until the provider's or other side's record confirms it. |

Two clocks, where they apply: clock 1 runs from the stop order to the provider's commit. Clock 2 runs from the stop order to the external system's record. UNKNOWN applies while clock 2 has no confirmed end.

The harness itself does not assign these labels. A notional run has no outside system to wait on, so it reports neither clock. The labels live in `src/stop_test/outcomes.py` so your notes on a real drill can use the same words.

## What this is not

- It is a starter, not a full test suite.
- It does not test a real agent.
- Its numbers depend on the notional agents and settings you pick. Change the settings and the numbers change.

## Develop

```bash
pip install -e '.[test]'
pytest
```

MIT License. Copyright Myles Saulibio, 2026.

These numbers come from a notional run. To check your real agent privately, try the Brake Drill self-check: https://killswitch.aihabits.ai/?utm_source=github&utm_medium=repo&utm_campaign=stop-test-harness
