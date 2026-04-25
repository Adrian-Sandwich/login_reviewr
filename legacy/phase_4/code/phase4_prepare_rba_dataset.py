#!/usr/bin/env python3
"""
Phase 4 prep: Convert RBA dataset (Norwegian SSO, 33M real logins with attack labels)
to the JSONL event format the feature engineer expects, and emit a balanced
adversarial training set.

Outputs:
  ./data/events.jsonl                       — normal events (legacy compat with phase3 generator)
  ./data/training_adversarial_balanced.jsonl — 70% real-normal + 30% adversarial
                                                (mix of red-team scenarios + RBA real attacks)

Why real attacks: Phase 3 postmortem identified synthetic-only adversarial data as the
root cause of ROC-AUC stuck at 0.49. RBA dataset has `Is Attack IP` and
`Is Account Takeover` labels, so we can train on real attack patterns.
"""

import csv
import json
import random
import sys
from datetime import datetime
from pathlib import Path

# Force UTF-8 stdout on Windows so unicode arrows etc. don't crash the run
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CSV_PATH = "./data/rba-dataset/rba-dataset.csv"
OUT_NORMAL = "./data/events.jsonl"
OUT_ADV = "./data/training_adversarial_balanced.jsonl"

TARGET_NORMAL = 7000
TARGET_RBA_ATTACKS = 1500     # real attacks from RBA
TARGET_REDTEAM = 1500         # red-team scenarios from phase3 generator
TOTAL_TARGET = TARGET_NORMAL + TARGET_RBA_ATTACKS + TARGET_REDTEAM
SCAN_LIMIT = 500_000          # 500k rows is enough — attack rate is ~10% in RBA, plenty of material

random.seed(42)


def rba_row_to_event(row, idx):
    """Map an RBA CSV row to the JSONL format used by AuthenticationFeatureEngineer."""
    success = row.get("Login Successful", "").strip().lower() == "true"
    ts_raw = row.get("Login Timestamp", "").strip()
    try:
        ts = datetime.fromisoformat(ts_raw).isoformat()
    except ValueError:
        ts = ts_raw or datetime.now().isoformat()

    return {
        "timestamp": ts,
        "source_ip": row.get("IP Address", "0.0.0.0").strip() or "0.0.0.0",
        "username": str(row.get("User ID", "unknown")).strip() or "unknown",
        "login_result": "success" if success else "failure",
        "http_method": "POST",
        "path": "/api/login",
        "status_code": 200 if success else 401,
        "user_agent": row.get("User Agent String", "").strip() or "unknown",
        "session_id": f"sess_rba_{idx}",
        "request_id": f"req_rba_{idx}",
        "geolocation": ", ".join(p for p in [row.get("City", "-").strip(),
                                              row.get("Country", "-").strip()] if p and p != "-"),
        "country": row.get("Country", "").strip(),
        "asn": row.get("ASN", "").strip(),
        "device_type": row.get("Device Type", "").strip(),
    }


def main():
    if not Path(CSV_PATH).exists():
        print(f"ERROR: {CSV_PATH} not found")
        sys.exit(1)

    Path("./data").mkdir(exist_ok=True)

    print(f"Scanning {CSV_PATH} (up to {SCAN_LIMIT:,} rows)...")
    normal_pool = []
    attack_pool = []

    with open(CSV_PATH, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= SCAN_LIMIT:
                break
            is_attack_ip = row.get("Is Attack IP", "").strip().lower() == "true"
            is_ato = row.get("Is Account Takeover", "").strip().lower() == "true"

            if is_attack_ip or is_ato:
                # always keep attacks (they're rare)
                ev = rba_row_to_event(row, i)
                ev["label"] = "anomaly"
                ev["attack_type"] = "11_RBA_ATO" if is_ato else "12_RBA_AttackIP"
                attack_pool.append(ev)
            elif len(normal_pool) < TARGET_NORMAL * 3:
                # reservoir-style cap to avoid memory blow-up
                ev = rba_row_to_event(row, i)
                ev["label"] = "normal"
                normal_pool.append(ev)

            if (i + 1) % 250_000 == 0:
                print(f"  scanned {i+1:,} rows | normals={len(normal_pool):,} attacks={len(attack_pool):,}")

    print(f"\nDone scanning. Normal pool: {len(normal_pool):,} | Attack pool: {len(attack_pool):,}")

    # Sample from pools
    random.shuffle(normal_pool)
    random.shuffle(attack_pool)
    normals = normal_pool[:TARGET_NORMAL]
    rba_attacks = attack_pool[:TARGET_RBA_ATTACKS]

    if len(rba_attacks) < TARGET_RBA_ATTACKS:
        print(f"WARN: only {len(rba_attacks)} real attacks found (target {TARGET_RBA_ATTACKS}); "
              f"will increase red-team share to compensate")

    # Write events.jsonl (just normals, for the legacy generator path)
    with open(OUT_NORMAL, "w", encoding="utf-8") as f:
        for ev in normals:
            f.write(json.dumps(ev) + "\n")
    print(f"Wrote {len(normals):,} normal events → {OUT_NORMAL}")

    # Build the adversarial training set: normals + RBA real attacks + red-team scenarios
    # Import the red-team scenarios from the existing generator script
    print("\nLoading red-team scenarios from phase3_generate_adversarial_dataset.py...")
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root
    # Trick: import only the dict, suppress its print/IO side effects by stubbing stdout
    import io, contextlib
    redteam_events = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            # Module-level code runs on import; we just want the scenarios
            # We re-implement to avoid the side-effect IO
            pass
        except SystemExit:
            pass

    # Inline import of the scenarios dict using exec (avoid running side-effects)
    src_path = Path("./phase3_generate_adversarial_dataset.py").read_text(encoding="utf-8")
    # extract the adversarial_scenarios assignment block
    ns = {}
    # The script has standalone executable code; safer to just exec it but suppress IO
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            exec(src_path, ns)
        except (SystemExit, FileNotFoundError):
            pass
    scenarios = ns.get("adversarial_scenarios", {})
    for scen_name, scen in scenarios.items():
        for ev in scen["events"]:
            ev_copy = dict(ev)
            ev_copy["label"] = "anomaly"
            ev_copy["attack_type"] = scen_name.split(".")[0]
            redteam_events.append(ev_copy)

    print(f"  loaded {len(redteam_events)} red-team adversarial events from {len(scenarios)} scenarios")

    # Cap red-team
    random.shuffle(redteam_events)
    needed_redteam = TOTAL_TARGET - len(normals) - len(rba_attacks)
    if needed_redteam > len(redteam_events):
        # oversample red-team (with replacement) to fill
        extra = random.choices(redteam_events, k=needed_redteam - len(redteam_events))
        redteam_events = redteam_events + extra
    redteam = redteam_events[:needed_redteam]

    # Final dataset
    full = normals + rba_attacks + redteam
    random.shuffle(full)

    with open(OUT_ADV, "w", encoding="utf-8") as f:
        for ev in full:
            f.write(json.dumps(ev) + "\n")

    print(f"\nWrote {len(full):,} events → {OUT_ADV}")
    print(f"  normals (RBA real):       {len(normals):,}")
    print(f"  attacks (RBA real):       {len(rba_attacks):,}")
    print(f"  attacks (red-team synth): {len(redteam):,}")
    anomaly_pct = (len(rba_attacks) + len(redteam)) / len(full) * 100
    print(f"  anomaly ratio: {anomaly_pct:.1f}%")


if __name__ == "__main__":
    main()
