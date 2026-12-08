# NetDrift

A small, portable Python + batch utility I built during my IT internship to check for configuration changes on switches and routers after a PuTTY session.

It works offline on the saved PuTTY session log (`latest.log`), so it never sends write commands to live devices and doesn't need `pip` or admin rights to run on shared laptops.

## What it does
- Launches PuTTY with session logging (`latest.log`) and copies the read-only show commands to your clipboard:
  - `[A]` **Alcatel-Lucent AOS:** `no more`, `show running-directory`, `show configuration snapshot`
  - `[C]` **Cisco IOS:** `terminal length 0`, `show running-config`
  - `[O]` **Alcatel OmniStack (LS 6224 / 6200):** `terminal datadump`, `show running-config`
- Cleans up ANSI escape codes, PuTTY headers, and `--More--` pagination lines from `latest.log`.
- Detects the OS and hostname automatically.
- On Alcatel AOS, checks `show running-directory` and warns if flash isn't synced (`CERTIFY NEEDED` / `NOT SYNCHRONIZED`).
- Compares the config against `baselines/<hostname>.cfg` using Python's built-in `difflib`, prints a colored diff in the terminal, updates the baseline, and logs a summary line to `audit_history.csv`.

## Files
- `switch_session.bat` — menu, clipboard helper, PuTTY launcher, and runs the audit when PuTTY closes
- `audit.py` — log parser, flash check, and diff script (Python standard library only)
- `putty.exe` — drop your own portable PuTTY here (ignored by git)
- `python/` — optional portable Windows Python embeddable folder if Python isn't installed on the laptop (ignored by git)

## How to use
1. Put `putty.exe` in the folder (and optionally Python in `python/` if the laptop doesn't have Python in `PATH`).
2. Double-click `switch_session.bat` and pick `A`, `C`, or `O`.
3. Connect to the device in PuTTY, right-click to paste the read-only commands, then close PuTTY.
4. Check the terminal window for the diff (or run `python audit.py latest.log` manually).
