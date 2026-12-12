# agent-checks — five small scripts to check Claude Code / Codex runs

Dependency-free Python scripts that check an AI coding agent's work before you read its report. Most are about 40 lines (`last_session.py` is about 120), so you can read and change them.

| Script | What it checks |
| --- | --- |
| `last_session.py` | Run it in your project folder right after a Claude Code session. It reads the session log Claude Code already keeps, checks the final report's "tests passed" against the last test command's summary line, and lists uncommitted files the report doesn't mention (CI, dependency and test files are flagged). No setup, no hooks. |
| `watch_run.py` | Whether the agent has stalled (the log stops growing). It stops the whole process group and records which files changed. |
| `scope_check.py` | Whether the changed files stay inside the allowed paths, and whether the files that should change did change. |
| `claim_vs_log.py` | Whether a report's "all tests passed" matches the last line of the test log. A log cut off before the summary line is "unverified", not "OK". |
| `one_at_a_time.py` | Runs a heavy command (like the full test suite) one at a time across agents and sessions: a `mkdir` lock, only dead owners' locks are cleared, and it never runs without the lock. |

## Usage

No install. Try it with one line in a folder where you just used Claude Code (Python 3 only):

```sh
curl -fsSL https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/last_session.py | python3 -
curl -fsSL https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/claim_vs_log.py | python3 - report.txt test.log
```

On Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/kengot0205-web/agent-checks/main/last_session.py | python -
```

Output is English, or Japanese when your system language is Japanese (force it with `AGENT_CHECKS_LANG=en` or `ja`).

The same tests run on macOS, Linux and Windows on every push (Python 3.10 and 3.13, `.github/workflows/test.yml`).


```sh
# log file, minutes before "stalled", expected files (comma-separated), then the command after --
python3 watch_run.py agent.log 5 src/app.py,tests/test_app.py -- codex exec "..."
# base commit, allowed-paths file, required-paths file
python3 scope_check.py main allowed.txt required.txt
# report file, test log file
python3 claim_vs_log.py report.txt test.log
# lock directory, then the command after -- (the exit code is the command's own)
python3 one_at_a_time.py /tmp/full-test.lock -- python3 -m pytest
```

`last_session.py` and `claim_vs_log.py` exit 0 (OK or nothing to check), 1 (mismatch) or 2 (unverified). `last_session.py` prints English; `claim_vs_log.py` prints Japanese; the exit codes are what CI or your own runner should read.

## Want more checks?

These scripts are small pieces of AI Agent Guard, a Mac tool that puts weakened tests, new skips, unreported changes and more into one table, and builds a weekly page and an evidence ZIP for a client. Free trial (Japanese for now): https://aiagentguard.pages.dev/

## License

MIT
