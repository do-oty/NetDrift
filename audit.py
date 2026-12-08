#!/usr/bin/env python3
"""
NetDrift - Read-only post-session network device log auditor, flash validator, and rolling diff engine.
Uses Python standard library only.
"""

import csv
import datetime
import difflib
import os
import re
import sys
from pathlib import Path

# Enable ANSI escape sequence processing on Windows consoles (stdlib-only)
if os.name == "nt":
    os.system("")

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

ANSI_ESCAPE_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]"       # CSI sequences
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC sequences
    r"|\x1b[@-Z\\-_]"                  # 2-byte ESC sequences
)
PUTTY_HEADER_RE = re.compile(r"^=~=~=~=.*PuTTY log.*=~=~=~=$")
PAGINATION_RE = re.compile(
    r"^\s*(?:--+\s*More\s*--+|<---+\s*More\s*---+>|Press any key to continue\.{0,3})\s*$",
    re.IGNORECASE,
)


def clean_log(raw_text: str) -> list[str]:
    """Strip ANSI escapes, backspaces, CR artifacts, PuTTY headers, and pagination prompts."""
    text = raw_text.replace("\r\n", "\n")
    cleaned_lines: list[str] = []

    for raw_line in text.split("\n"):
        # If a line has bare \r (e.g. '--More--\r' overwritten by next output), keep final segment
        if "\r" in raw_line:
            raw_line = raw_line.split("\r")[-1]

        line = ANSI_ESCAPE_RE.sub("", raw_line)
        line = line.replace("\x08", "")

        if PUTTY_HEADER_RE.match(line.strip()):
            continue
        if PAGINATION_RE.match(line):
            continue

        cleaned_lines.append(line.rstrip())

    return cleaned_lines


def detect_os_and_hostname(lines: list[str]) -> tuple[str, str]:
    """Auto-detect switch OS (Alcatel-AOS vs Cisco-IOS) and extract hostname."""
    joined = "\n".join(lines)

    os_type = "Unknown"
    if (
        "show configuration snapshot" in joined
        or "show running-directory" in joined
        or re.search(r"^\s*system name\s+", joined, re.MULTILINE)
        or "Certify/Restore Status" in joined
    ):
        os_type = "Alcatel-AOS"
    elif (
        "show running-config" in joined
        or "Building configuration..." in joined
        or "Current configuration :" in joined
        or re.search(r"^\s*hostname\s+", joined, re.MULTILINE)
    ):
        os_type = "Cisco-IOS"

    hostname = ""
    if os_type == "Alcatel-AOS":
        for line in lines:
            m = re.match(r'^\s*system name\s+"?([A-Za-z0-9._-]+)"?\s*$', line)
            if m:
                hostname = m.group(1)
                break
        if not hostname:
            for line in lines:
                m = re.match(r"^([A-Za-z0-9._-]+)(?:->|#)\s*(?:show|no\s+more)", line)
                if m:
                    hostname = m.group(1)
                    break
    elif os_type == "Cisco-IOS":
        for line in lines:
            m = re.match(r"^\s*hostname\s+([A-Za-z0-9._-]+)\s*$", line)
            if m:
                hostname = m.group(1)
                break
        if not hostname:
            for line in lines:
                m = re.match(r"^([A-Za-z0-9._-]+)[#>]\s*(?:show|terminal)", line)
                if m:
                    hostname = m.group(1)
                    break

    if not hostname:
        hostname = "unknown_switch"
    else:
        hostname = re.sub(r"[^A-Za-z0-9._-]", "_", hostname)

    return os_type, hostname


def check_flash_sync(lines: list[str], os_type: str) -> tuple[str, list[str]]:
    """On Alcatel AOS, inspect show running-directory for unsaved/uncertified flash state."""
    if os_type != "Alcatel-AOS":
        return "N/A", []

    in_rundir = False
    rundir_lines: list[str] = []

    for line in lines:
        if "show running-directory" in line:
            in_rundir = True
            continue
        if in_rundir:
            if "show configuration snapshot" in line or re.match(r"^[A-Za-z0-9._-]+(?:->|#)\s*$", line):
                if rundir_lines:
                    break
            if line.strip():
                rundir_lines.append(line.strip())

    if not rundir_lines:
        return "UNKNOWN", ["No 'show running-directory' output found in log."]

    joined = "\n".join(rundir_lines)
    if re.search(r"CERTIFY NEEDED|NOT SYNCHRONIZED", joined, re.IGNORECASE):
        return "UNSAVED_ALERT", rundir_lines
    if re.search(r"CERTIFIED|SYNCHRONIZED", joined, re.IGNORECASE):
        return "SYNCED", rundir_lines

    return "UNKNOWN", rundir_lines


def extract_config_body(lines: list[str], os_type: str) -> list[str]:
    """Slice out the configuration snapshot/running-config body from the cleaned log."""
    config: list[str] = []
    prompt_re = re.compile(r"^[A-Za-z0-9._-]+(?:\([^)]+\))?(?:->|[#>])")

    if os_type == "Alcatel-AOS":
        start_idx = max(
            (i for i, line in enumerate(lines) if "show configuration snapshot" in line),
            default=-1,
        )
        if start_idx == -1:
            return []

        started_body = False
        for line in lines[start_idx + 1 :]:
            # Stop when the CLI prompt returns after config output
            if started_body and prompt_re.match(line):
                break

            if not started_body:
                if not line.strip():
                    continue
                started_body = True

            config.append(line)

    elif os_type == "Cisco-IOS":
        cmd_re = re.compile(r"show\s+running-.*config")
        start_idx = -1
        for i, line in enumerate(lines):
            if cmd_re.search(line) or "Current configuration :" in line:
                # Skip failed attempts (e.g. '% Unrecognized command' in user '>' mode)
                next_non_empty = next((l.strip() for l in lines[i + 1 :] if l.strip()), "")
                if next_non_empty.startswith("%"):
                    continue
                start_idx = i
        if start_idx == -1:
            return []

        started_body = False
        for line in lines[start_idx + 1 :]:
            if not started_body:
                # Skip 'Building configuration...' and 'Current configuration : X bytes'
                if (
                    not line.strip()
                    or line.startswith("Building configuration")
                    or line.startswith("Current configuration")
                ):
                    continue
                started_body = True

            # Stop when 'end' or the returning CLI prompt (e.g. 'test#', 'test(config)# exit') appears
            if line.strip() == "end":
                config.append(line)
                break
            if prompt_re.match(line):
                break

            config.append(line)

    # Trim leading/trailing blank lines
    while config and not config[0].strip():
        config.pop(0)
    while config and not config[-1].strip():
        config.pop()

    return config


def diff_and_update_baseline(
    hostname: str, config_lines: list[str], base_dir: Path
) -> tuple[str, int, int]:
    """Diff config against baselines/<hostname>.cfg, print colored diff, and update baseline."""
    baselines_dir = base_dir / "baselines"
    baselines_dir.mkdir(parents=True, exist_ok=True)
    baseline_file = baselines_dir / f"{hostname}.cfg"

    new_text = "\n".join(config_lines) + "\n"

    if not baseline_file.exists():
        baseline_file.write_text(new_text, encoding="utf-8")
        print(f"{CYAN}[+] Created initial baseline: baselines/{hostname}.cfg ({len(config_lines)} lines){RESET}")
        return "NEW_BASELINE", 0, 0

    old_lines = baseline_file.read_text(encoding="utf-8").splitlines()
    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            config_lines,
            fromfile=f"baselines/{hostname}.cfg",
            tofile="current_session",
            lineterm="",
        )
    )

    if not diff_lines:
        print(f"{GREEN}[OK] No configuration drift detected vs baselines/{hostname}.cfg.{RESET}")
        return "NO_CHANGES", 0, 0

    added = 0
    removed = 0
    print(f"\n{BOLD}--- Configuration Drift Detected ({hostname}) ---{RESET}")
    for line in diff_lines:
        if line.startswith("+++") or line.startswith("---"):
            print(f"{BOLD}{line}{RESET}")
        elif line.startswith("+"):
            added += 1
            print(f"{GREEN}{line}{RESET}")
        elif line.startswith("-"):
            removed += 1
            print(f"{RED}{line}{RESET}")
        elif line.startswith("@@"):
            print(f"{YELLOW}{line}{RESET}")
        else:
            print(line)

    baseline_file.write_text(new_text, encoding="utf-8")
    print(f"\n{CYAN}[+] Updated baseline: baselines/{hostname}.cfg (+{added} / -{removed}){RESET}")
    return "DRIFT_DETECTED", added, removed


def append_audit_history(base_dir: Path, row: dict[str, object]) -> None:
    """Append a 1-line audit receipt to audit_history.csv."""
    history_file = base_dir / "audit_history.csv"
    fieldnames = [
        "timestamp",
        "hostname",
        "os_type",
        "flash_status",
        "diff_status",
        "lines_added",
        "lines_removed",
        "log_file",
    ]
    write_header = not history_file.exists()

    with history_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python audit.py <logfile>")
        return 1

    log_path = Path(sys.argv[1]).resolve()
    if not log_path.exists():
        print(f"{RED}[!] Log file not found: {log_path}{RESET}")
        return 1

    base_dir = Path(__file__).resolve().parent
    raw_text = log_path.read_text(encoding="utf-8", errors="replace")

    lines = clean_log(raw_text)
    os_type, hostname = detect_os_and_hostname(lines)

    print(f"{BOLD}=== NetDrift Report ==={RESET}")
    print(f"Log File : {log_path.name}")
    print(f"OS Type  : {os_type}")
    print(f"Hostname : {hostname}")

    flash_status, flash_details = check_flash_sync(lines, os_type)
    if os_type == "Alcatel-AOS":
        if flash_status == "UNSAVED_ALERT":
            print(f"{RED}{BOLD}[ALERT] FLASH NOT SYNCED (working != certified)!{RESET}")
            for detail in flash_details:
                print(f"  {RED}{detail}{RESET}")
        elif flash_status == "SYNCED":
            print(f"{GREEN}[OK] Flash state synchronized (working == certified).{RESET}")
        else:
            print(f"{YELLOW}[WARN] Flash state unknown.{RESET}")
            for detail in flash_details:
                print(f"  {YELLOW}{detail}{RESET}")

    config_lines = extract_config_body(lines, os_type)
    if not config_lines:
        print(f"{RED}[!] Could not extract configuration body from {log_path.name}.{RESET}")
        return 1

    diff_status, added, removed = diff_and_update_baseline(hostname, config_lines, base_dir)

    append_audit_history(
        base_dir,
        {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "hostname": hostname,
            "os_type": os_type,
            "flash_status": flash_status,
            "diff_status": diff_status,
            "lines_added": added,
            "lines_removed": removed,
            "log_file": log_path.name,
        },
    )
    print(f"{CYAN}[+] Logged session receipt to audit_history.csv{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
