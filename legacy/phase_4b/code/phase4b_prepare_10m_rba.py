#!/usr/bin/env python3
"""
Phase 4B: Prepare 10M-event RBA dataset for ML retraining.

Streams the 33M-row RBA CSV, filters normals + real attacks, samples to a
target of 10M total events. No red-team mixing — red-team scenarios stay
held-out as external validation. This eliminates the cross-era temporal
gap that broke window-based features in the previous Phase 4 attempt.

Outputs:
  ./data/events_10m_train.jsonl   ~8M events (random 80% split)
  ./data/events_10m_test.jsonl    ~2M events (random 20% split)
"""

import csv
import json
import random
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CSV_PATH = "./data/rba-dataset/rba-dataset.csv"
OUT_TRAIN = "./data/events_10m_train.jsonl"
OUT_TEST = "./data/events_10m_test.jsonl"

TARGET_TOTAL = 10_000_000
TEST_FRACTION = 0.20
ATTACK_TARGET_RATIO = 0.10  # roughly the natural rate in RBA (~9-10%)

random.seed(42)


def rba_row_to_event(row, idx):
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
    target_attacks = int(TARGET_TOTAL * ATTACK_TARGET_RATIO)
    target_normals = TARGET_TOTAL - target_attacks

    print(f"Streaming {CSV_PATH} for up to {TARGET_TOTAL:,} events "
          f"(~{target_normals:,} normals + ~{target_attacks:,} attacks)")
    print()

    # Open both output files
    f_train = open(OUT_TRAIN, "w", encoding="utf-8")
    f_test = open(OUT_TEST, "w", encoding="utf-8")

    n_normal_kept = 0
    n_attack_kept = 0
    n_train = 0
    n_test = 0
    rows_scanned = 0

    try:
        with open(CSV_PATH, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                rows_scanned = i + 1

                is_attack_ip = row.get("Is Attack IP", "").strip().lower() == "true"
                is_ato = row.get("Is Account Takeover", "").strip().lower() == "true"
                is_attack = is_attack_ip or is_ato

                # Sample-and-keep policy
                if is_attack:
                    if n_attack_kept >= target_attacks:
                        # Reservoir-style: replace random older entry; simpler to just skip
                        continue
                    keep = True
                else:
                    if n_normal_kept >= target_normals:
                        continue
                    keep = True

                if not keep:
                    continue

                ev = rba_row_to_event(row, i)
                ev["label"] = "anomaly" if is_attack else "normal"
                ev["attack_subtype"] = (
                    "RBA_ATO" if is_ato else "RBA_AttackIP" if is_attack_ip else None
                )

                # Random 80/20 split
                line = json.dumps(ev) + "\n"
                if random.random() < TEST_FRACTION:
                    f_test.write(line)
                    n_test += 1
                else:
                    f_train.write(line)
                    n_train += 1

                if is_attack:
                    n_attack_kept += 1
                else:
                    n_normal_kept += 1

                # Progress
                total_kept = n_normal_kept + n_attack_kept
                if total_kept % 500_000 == 0 and total_kept > 0:
                    pct = total_kept / TARGET_TOTAL * 100
                    print(f"  scanned {rows_scanned:>10,}  kept {total_kept:>10,}  "
                          f"({pct:>5.1f}%)  normals={n_normal_kept:,}  attacks={n_attack_kept:,}")

                # Early exit if we've filled both quotas
                if n_normal_kept >= target_normals and n_attack_kept >= target_attacks:
                    print(f"  reached quota at row {rows_scanned:,}")
                    break

    finally:
        f_train.close()
        f_test.close()

    print()
    print(f"Done.")
    print(f"  CSV rows scanned: {rows_scanned:,}")
    print(f"  Total events kept: {n_normal_kept + n_attack_kept:,}")
    print(f"    normals:   {n_normal_kept:,}")
    print(f"    attacks:   {n_attack_kept:,}")
    print(f"    attack rate: {n_attack_kept / max(n_normal_kept + n_attack_kept, 1) * 100:.1f}%")
    print(f"  Train file: {OUT_TRAIN}  ({n_train:,} events, {Path(OUT_TRAIN).stat().st_size / 1024 / 1024:.0f} MB)")
    print(f"  Test  file: {OUT_TEST}  ({n_test:,} events, {Path(OUT_TEST).stat().st_size / 1024 / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
