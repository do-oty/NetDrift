# NetDrift

A portable, strictly **read-only** post-session CLI log auditor, unsaved-flash validator, and rolling configuration diff utility built for **Alcatel-Lucent AOS (OmniSwitch)**, **Alcatel OmniStack (LS 6224 / 6200)**, and **Cisco IOS** switches and routers.

## Why NetDrift?
- **Zero external dependencies:** Uses **Python standard library only** (`csv`, `difflib`, `os`, `re`, `sys`, `datetime`, `pathlib`)—no `pip install`, no `pyserial`, no external `git` binary required.
- **Portable for locked-down / borrowed laptops:** Runs from a single folder (`NetDrift\`), optionally bundling an embedded Windows Python runtime (`python\`) and `putty.exe`.
- **Zero-risk on live hardware:** Never sends configuration writes, never stores credentials, and never performs automated rollbacks. All auditing happens offline on the captured PuTTY session log (`latest.log`).

## Folder Layout
```text
NetDrift/
├── switch_session.bat   # OS menu, clipboard prep, PuTTY launcher, auto-audit trigger
├── audit.py             # Log cleaner, OS/hostname detector, flash checker, diff engine
├── putty.exe            # Portable PuTTY binary (not tracked in git)
├── python/              # Optional portable Python embeddable runtime (not tracked in git)
├── baselines/           # Auto-created <hostname>.cfg rolling snapshots
└── audit_history.csv    # 1-line audit receipt per session
```

## Quick Start (Windows)
1. Place portable `putty.exe` in the `NetDrift\` folder.
2. Ensure Python 3 is available in `PATH`, **or** extract the official Windows embeddable Python zip into `NetDrift\python\`.
3. Double-click `switch_session.bat` and select your device OS:
   - **`[A]` Alcatel-Lucent AOS:** Copies `no more`, `show running-directory`, `show configuration snapshot`
   - **`[C]` Cisco IOS:** Copies `terminal length 0`, `show running-config`
   - **`[O]` Alcatel OmniStack (LS 6224 / 6200):** Copies `terminal datadump`, `show running-config`
4. Connect to your switch in PuTTY (`putty.exe -sessionlog latest.log`).
5. **Right-click inside PuTTY** to paste the read-only dump commands, wait for the prompt to return, and close PuTTY.
6. `switch_session.bat` automatically runs `audit.py latest.log` and displays the report.

You can also run the auditor manually on any saved log:
```cmd
python audit.py latest.log
```

## How `audit.py` Works
1. **`clean_log`:** Normalizes `\r\n` / bare `\r` overwrite artifacts, strips ANSI escape sequences and backspaces, and removes PuTTY log headers and `--More--` pagination prompts.
2. **`detect_os_and_hostname`:** Auto-detects `Alcatel-AOS` vs. `Cisco-IOS` (including OmniStack) and extracts the hostname (`system name`, `hostname`, or CLI prompt fallback).
3. **`check_flash_sync`:** On Alcatel AOS, inspects `show running-directory` output and raises a red alert if `CERTIFY NEEDED` or `NOT SYNCHRONIZED` (`working != certified`) is detected.
4. **`extract_config_body`:** Slices the active configuration block from the last valid dump command—skipping earlier failed attempts (e.g. `% Unrecognized command`) and stopping cleanly at `end` or the returning CLI prompt (`<host>#`, `<host>(config)#`, `<host>->`).
5. **`diff_and_update_baseline`:** Compares the extracted config against `baselines/<hostname>.cfg` using `difflib.unified_diff` with ANSI colors (`+` green, `-` red, `@@` yellow), updates the baseline, and appends a receipt to `audit_history.csv`.
