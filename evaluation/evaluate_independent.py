"""Evaluate frozen EAR predictions against Eyeblink8 capture times and tags."""

import argparse
import hashlib
import json
from pathlib import Path


def intervals(values, times):
    result = []
    start = None
    for i, value in enumerate(values + [False]):
        if value and start is None:
            start = i
        if not value and start is not None:
            end = times[i] if i < len(times) else times[-1]
            result.append((times[start], end, start, i))
            start = None
    return result


def metrics(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def match_events(predicted, truth):
    pairs = []
    for i, p in enumerate(predicted):
        for j, t in enumerate(truth):
            intersection = max(0, min(p[1], t[1]) - max(p[0], t[0]))
            union = max(p[1], t[1]) - min(p[0], t[0])
            iou = intersection / union if union > 0 else 0
            if iou >= 0.1:
                pairs.append((iou, i, j))
    used_p, used_t, matches = set(), set(), []
    for iou, i, j in sorted(pairs, reverse=True):
        if i not in used_p and j not in used_t:
            used_p.add(i)
            used_t.add(j)
            matches.append({"predicted": i, "truth": j, "iou": iou})
    return {**metrics(len(matches), len(predicted) - len(matches), len(truth) - len(matches)),
            "matches": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--tags", type=Path, required=True)
    parser.add_argument("--timestamps", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.predictions.read_text(encoding="utf-8").splitlines()]
    timestamp_rows = [line.split() for line in args.timestamps.read_text().splitlines()]
    times_all = {int(i): float(t) for i, t in timestamp_rows}
    start_time = times_all[0]
    times = [times_all[i] - start_time for i in range(len(rows))]
    tag_rows = {}
    for line in args.tags.read_text().splitlines():
        if line and not line.startswith("#"):
            fields = line.split(":")
            if len(fields) == 19:
                tag_rows[int(fields[0])] = fields
    protocol = json.loads(Path(__file__).with_name("frozen_protocol.json").read_text())
    assert len(rows) == protocol["selected_frames"] and all(i in tag_rows for i in range(len(rows)))
    for row in rows:
        if row["ear"] is not None:
            assert (row["eye_state"] == "closed") == (row["ear"] < protocol["ear_threshold"])
    assert all(row["frame"] == i for i, row in enumerate(rows))
    assert times[-1] < 60
    tags = [tag_rows[i] for i in range(len(rows))]
    closed = [r["eye_state"] == "closed" for r in rows]
    known_prediction = [r["ear"] is not None for r in rows]
    visible = [tag[4] != "N" and tag[6] != "N" for tag in tags]
    truth_closed = [tag[3] == "C" and tag[5] == "C" for tag in tags]
    # End-to-end frame metrics count unknown predictions as negative,
    # with coverage reported separately.
    tp = sum(p and t and v for p, t, v in zip(closed, truth_closed, visible))
    fp = sum(p and not t and v for p, t, v in zip(closed, truth_closed, visible))
    fn = sum(not p and t and v for p, t, v in zip(closed, truth_closed, visible))

    predicted_all = intervals(closed, times)
    predicted = [p for p in predicted_all
                 if p[2] > 0 and p[3] < len(rows)
                 and rows[p[2] - 1]["eye_state"] == "open" and rows[p[3]]["eye_state"] == "open"]
    # Blink identifiers can change between adjacent annotated blink events.
    ids = [int(tag[1]) for tag in tags]
    truth = []
    for blink_id in sorted(set(ids) - {-1}):
        truth += intervals([value == blink_id for value in ids], times)
    truth_all = truth
    truth = [t for t in truth_all if t[2] > 0 and t[3] < len(rows)]
    result = {
        "dataset": "Eyeblink8/video1", "independent_of_original_calibration_clip": True,
        "threshold": 0.291, "threshold_retuned": False, "frames": len(rows),
        "capture_duration_s": round(times[-1] - times[0], 6),
        "time_source": "original capture sidecar; nominal container rate is 30 fps",
        "inference": "Windows native x86_64 host, ncnn scalar configuration with SSE2 baseline, one thread",
        "fatigue_ground_truth": False,
        "coverage": {"landmark_frames": sum(known_prediction), "total_frames": len(rows),
                     "ratio": sum(known_prediction) / len(rows), "visible_both_eyes": sum(visible)},
        "frame_fully_closed": {**metrics(tp, fp, fn),
                              "tn": sum(not p and not t and v for p, t, v in zip(closed, truth_closed, visible)),
                              "definition": "positive = both eyes tagged 90-100% closed; invisible frames excluded"},
        "blink_events": {**match_events(predicted, truth),
                         "predicted_complete": len(predicted), "truth_complete": len(truth),
                         "predicted_boundary_or_interrupted": len(predicted_all) - len(predicted),
                         "truth_boundary": len(truth_all) - len(truth),
                         "matching": "one-to-one interval IoU >= 0.1; no timing tolerance added"},
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (args.tags, args.timestamps)},
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "independent_summary.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    manifest = Path(__file__).with_name("frozen_protocol.json")
    # Retain only our derived telemetry; original video and publisher tags stay outside the repo.
    with (args.output_dir / "independent_events.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        for row, ts in zip(rows, times):
            row["timestamp_s"] = ts
            row.pop("closure_s", None)
            row.pop("event", None)
            out.write(json.dumps(row, separators=(",", ":"))+"\n")
    event_data = {"truth": truth, "predicted": predicted, "protocol_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()}
    (args.output_dir / "intervals.json").write_text(json.dumps(event_data, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
