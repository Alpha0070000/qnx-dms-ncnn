# Eye presentation: EAR trend + quality flag (P1)

This note documents the P1 presentation change: the pipeline no longer presents
itself as a validated blink detector. Each emitted perception row carries the
smoothed EAR as a **trend**, the eye state as a **state estimate**, and an
explicit **quality** flag; any blink count is marked experimental and is never a
headline metric. It changes presentation only. QNX perception, thresholds, crop
settings, model weights and the frozen calibration parameters are untouched.

## Fields added

| Field | Meaning |
|---|---|
| `ear_trend` | The smoothed EAR (`ear_filtered` when it is finite, else the raw `ear`). A value to display, not a classification; a non-numeric trend logs as `none`. |
| `ear_state` | The existing `open` / `closed` / `unknown` state estimate. |
| `quality` | `ok` \| `low` \| `unknown` — whether this frame's eye signal is worth trusting. |
| `blink_count_experimental` | `true` when a `blink_count` is present; it stays internal/experimental. |

## Quality derivation

`agent/eye_presentation.py::quality` applies these rules in order:

1. **unknown** — no face, no landmarks, or no usable EAR (`ear` missing/NaN), or
   the EAR session is still warming up (`calibration_state != 'ready'`, i.e. the
   first ~10 s prefix or a missing baseline).
2. **low** — a face and EAR are present, but the paired eye-crop probabilities are
   not exactly two finite values in `[0, 1]`, so the per-eye appearance signal is
   coverage-degraded (one eye, none, or out-of-range).
3. **ok** — a face and EAR are present with both eye crops valid, or the
   paired-crop signal is not part of the pipeline.

Signal quality is independent of the state estimate: a frame with valid crops but
an `unknown` state estimate (the classifier's dead-band) is still `quality = ok`.

## Where it is applied

- **RGB sequence records** — `agent/eye_sequence.py::event_row` runs every row
  through `present()`, so the emitted RGB JSONL carries the new fields. Scoring
  reads only its existing keys, so scores are unchanged.
- **Any events stream** — `python agent/eye_presentation.py --events in.jsonl
  --output out.jsonl` rewrites a stream with the fields, e.g. to show the
  warmup→`unknown` transition on calibration rows that carry `calibration_state`.
- **Demo replay** — `agent/dms_agent.py` prints `ear` and `qual` per frame and its
  safety report states that the eye state is an EAR trend with a quality flag and
  that `blink_count` is experimental. The demo's `demo_events.jsonl` is a legacy
  fixed-threshold QNX clip with no `calibration_state`, so its quality there is
  driven by EAR/face presence only.

## Why this changed

The calibration-only RGB study and its IoU-tracking follow-up both failed the
declared 50% precision stop gate (tracked CNN 22.75% precision / 25.15% F1;
relative EAR ~7% precision). Rather than surface a best-looking blink number, the
presentation moves to an EAR trend with explicit quality handling. Blink counting
is not promoted and is reported as a negative result.

## Freeze note

`evaluation/results/rgb_sequence/frozen.json` is a superseded initial snapshot
whose source hashes already diverge from this review checkpoint (see README); the
P1 edit to `eye_sequence.py` is another divergence and does not change any score
or the independent test set, which is never decoded. The recall hashes
(`evaluation/results/recall/parameters.json`) — `ear_calibration.py`,
`adaptive_ear.py`, `temporal_blink.py`, `calibrate_ear.py` — are left byte-for-byte
unchanged, so the 3,574-row CLI/eval equivalence still holds.
