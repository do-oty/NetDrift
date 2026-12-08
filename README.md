# NetDrift

A portable, zero-dependency Python and batch utility built during my IT internship to audit switch configuration changes and flash sync states after a PuTTY console session.

It runs **100% offline** against saved PuTTY session logs (`latest.log`), so it never sends write commands to live network gear and requires no `pip` installs or admin rights on shared laptops.

## Why I Built This
In environments where switches receive frequent manual console edits from shared laptops, two issues happen easily:
1. **No change receipt:** When something breaks days later, it is hard to tell which port or VLAN was changed.
2. **Silent rollbacks:** On Alcatel-Lucent AOS switches, forgetting `copy working certified` after an edit means a reboot or power drop silently reverts the switch to its old config.

NetDrift solves both without touching live switch automation or needing a centralized server.

## How It Works
- **Session Launcher (`switch_session.bat`):** Prompts for the switch family, copies read-only `show` commands to the clipboard, launches PuTTY with session logging (`latest.log`), and triggers the audit automatically on exit:
  - **[A] Alcatel-Lucent AOS:** `no more`, `show running-directory`, `show configuration snapshot`
  - **[C] Cisco IOS:** `terminal length 0`, `show running-config`
  - **[O] Alcatel OmniStack (LS 6224 / 6200):** `terminal datadump`, `show running-config`
- **Log Normalizer & OS Detection (`audit.py`):** Strips ANSI escape codes, `\r` overwrites, PuTTY headers, and `--More--` pagination prompts, then auto-detects the OS and hostname.
- **Flash-Sync Guardrail:** On Alcatel AOS, isolates `show running-directory` output and raises a red alert if `CERTIFY NEEDED` or `NOT SYNCHRONIZED` is detected.
- **Rolling Diff & Audit Trail:** Uses Python's built-in `difflib` to print an ANSI-colored diff against `baselines/<hostname>.cfg`, updates the rolling baseline, and appends a summary row to `audit_history.csv`.

## Sample Output
![NetDrift Sample Output](assets/sample_output.png)
