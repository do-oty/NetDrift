# NetDrift

A small Python and batch script I made during my internship to check what changed on a switch or router after a PuTTY session.

It only reads the PuTTY log file (`latest.log`) after you disconnect, so it never writes anything to the switch and doesn't need `pip` or admin rights on borrowed laptops.

## Why I made it
- When multiple people configure switches over console, it's easy to lose track of what port or VLAN was changed.
- On Alcatel-Lucent AOS switches, if someone forgets `copy working certified`, the config resets on the next reboot.

## Setup
- Drop `putty.exe` into the folder.
- Make sure Python 3 is installed on the laptop, or extract the Windows embeddable Python zip into a `python/` folder inside `NetDrift` so it runs without installing anything.

## How it works
1. Run `switch_session.bat` and pick your device:
   - `A` for Alcatel-Lucent AOS (`no more`, `show running-directory`, `show configuration snapshot`)
   - `C` for Cisco IOS (`terminal length 0`, `show running-config`)
   - `O` for Alcatel OmniStack LS 6224 / 6200 (`terminal datadump`, `show running-config`)
2. Connect in PuTTY, right-click to paste the commands, then close PuTTY.
3. `audit.py` cleans up the PuTTY log, checks if AOS flash is out of sync, diffs the config against `baselines/<hostname>.cfg`, and logs a line to `audit_history.csv`.

It only uses Python's standard library (`difflib`, `re`, `csv`, `pathlib`, `os`, `sys`, `datetime`), so there are no third-party packages (`pip`) to install.

## Notes / caveats
- Baselines are saved by hostname (`baselines/<hostname>.cfg`), so renaming a switch starts a new baseline (and two switches with the same default name like `console` would overwrite each other).
- On Cisco IOS / OmniStack, make sure you're in enable mode (`#`) before pasting `show running-config`.
- If you copy or highlight text after running `switch_session.bat`, it will overwrite the clipboard, so paste the commands before copying anything else (or use `Shift + Insert` if PuTTY right-click opens a menu).

## Sample output
![NetDrift Sample Output](assets/sample_output.png)
