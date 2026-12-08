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
```text
=== NetDrift Report ===
Log File : latest.log
OS Type  : Alcatel-AOS
Hostname : TEST_SW1
[ALERT] FLASH NOT SYNCED (working != certified)!
  Running Configuration : WORKING
  Certify/Restore Status : CERTIFY NEEDED

--- Configuration Drift Detected (TEST_SW1) ---
--- baselines/TEST_SW1.cfg
+++ current_session
@@ -2,3 +2,4 @@
 vlan 60 enable name "Guest_WiFi"
 vlan 60 port default 1/1-12
+vlan 60 port default 1/13
 vlan 60 802.1q 1/24

[+] Updated baseline: baselines/TEST_SW1.cfg (+1 / -0)
[+] Logged session receipt to audit_history.csv
```
