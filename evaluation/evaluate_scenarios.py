"""Deterministic scenario and feature-ablation evaluation for the host policy."""

import argparse
import csv
import json
import random
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from dms_agent import Frame, PerceptionWindow, PREVENTIVE_THRESHOLD, SEVERE_CLOSED_S, LEGACY_BLINK_WINDOW_S
from driver_profile import Context, fit_profile, generate_history

FPS = 5
DURATION_S = 120
POLICIES = ("closure_only", "context_only", "generic_30s", "personal_4s", "personal_30s")
CONTEXTS = {
    "day_city_short": (Context(datetime(2026, 12, 11, 10), "city", 24, "day"), 20),
    "day_highway_100": (Context(datetime(2026, 12, 11, 10), "highway", 24, "day"), 100),
    "night_highway_cool_100": (Context(datetime(2026, 12, 11, 21), "highway", 24, "night"), 100),
    "night_highway_hot_100": (Context(datetime(2026, 12, 11, 21), "highway", 27, "night"), 100),
    "day_highway_180": (Context(datetime(2026, 12, 11, 10), "highway", 24, "day"), 180),
}
SIGNALS = ("regular_blinks", "four_second_gap_then_regular", "no_blinks", "fast_blinks", "prolonged_closure")


def synthetic_frames(signal: str, phase_s: float = 0) -> list[Frame]:
    frames = []
    count = 0
    previous_closed = False
    period = 2.0 if signal == "fast_blinks" else 60 / 14
    # Place exactly one closed sample per short blink, avoiding floating-point
    # modulo errors that could accidentally produce two adjacent closed samples.
    blink_indices = {round((k * period - phase_s) * FPS)
                     for k in range(int((DURATION_S + phase_s) / period) + 2)}
    for i in range(DURATION_S * FPS + 1):
        ts = i / FPS
        blink = i in blink_indices
        if signal == "no_blinks":
            blink = False
        if signal == "four_second_gap_then_regular" and ts <= 4:
            blink = False
        closed = blink or (signal == "prolonged_closure" and 60 <= ts < 62)
        if previous_closed and not closed:
            count += 1
        frames.append(Frame(i, ts, "closed" if closed else "open",
                            0.27 if closed else 0.31, count, 1.0))
        previous_closed = closed
    return frames


def evaluate(frames, profile, context, driven, policy):
    window = PerceptionWindow(LEGACY_BLINK_WINDOW_S if policy == "personal_4s" else 30)
    if policy == "generic_30s":
        profile = {**profile, "baseline_fatigue_onset_min": 150,
                   "blink_baseline_bpm": 14,
                   "context_advance_min": {key: 0 for key in profile["context_advance_min"]}}
    first_preventive = first_severe = None
    crossings = 0
    last_active = False
    peak = 0
    for frame in frames:
        risk = window.update(frame, profile, context, driven + frame.ts / 60)
        precursor = risk.precursor_score
        if policy == "closure_only":
            precursor = 0
        if policy == "context_only":
            precursor = 55 * risk.context
        severe = window.closed_s + 1e-9 >= SEVERE_CLOSED_S
        if severe and first_severe is None:
            first_severe = frame.ts
        preventive = precursor >= PREVENTIVE_THRESHOLD and not severe
        if preventive and first_preventive is None:
            first_preventive = frame.ts
        active = preventive or severe
        crossings += int(active and not last_active)
        last_active = active
        peak = max(peak, precursor)
    return {
        "first_preventive_s": first_preventive,
        "first_sustained_closure_s": first_severe,
        "gate_entry_count": crossings,
        "peak_precursor": round(peak, 4),
        "sample_time_lead_s": (round(first_severe - first_preventive, 3)
                               if first_severe is not None and first_preventive is not None else None),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("out/evaluation"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    events = Path(__file__).resolve().parents[1] / "agent/demo_events.jsonl"
    source = [json.loads(line) for line in events.read_text(encoding="utf-8").splitlines()]
    profile = fit_profile(generate_history(), [r["ear"] for r in source if r["eye_state"] == "open"], events)
    rows = []
    for context_name, (context, driven) in CONTEXTS.items():
        for signal in SIGNALS:
            frames = synthetic_frames(signal)
            for policy in POLICIES:
                rows.append({"context": context_name, "signal": signal, "policy": policy,
                             **evaluate(frames, profile, context, driven, policy)})
    with (args.output_dir / "scenarios.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    # A held-out random phase changes where short natural blink gaps fall.
    # These are synthetic nuisance-alert stress cases, with no fatigue labels.
    rng = random.Random(20261211)
    phase_rows = []
    context, driven = CONTEXTS["night_highway_hot_100"]
    for trial in range(100):
        frames = synthetic_frames("regular_blinks", rng.uniform(0, 60 / 14))
        for policy in ("personal_4s", "personal_30s"):
            result = evaluate(frames, profile, context, driven, policy)
            phase_rows.append({"trial": trial, "policy": policy, **result})
    summary = {
        "synthetic": True, "duration_s_per_case": DURATION_S, "fps": FPS,
        "scenarios": len(rows), "phase_trials_per_policy": 100,
        "nuisance_alert_trials": {
            policy: sum(r["first_preventive_s"] is not None for r in phase_rows if r["policy"] == policy)
            for policy in ("personal_4s", "personal_30s")
        },
        "caveat": "Synthetic normal-blink stress cases; these counts are not real-driver false-positive rates.",
        "ablation": "Removed feature weights are set to zero without renormalizing or retuning threshold 65.",
    }
    (args.output_dir / "scenario_summary.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf-8")
    (args.output_dir / "phase_trials.json").write_text(json.dumps(phase_rows, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for row in rows:
        if row["context"] == "night_highway_hot_100":
            print(row)


if __name__ == "__main__":
    main()
