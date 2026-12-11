# EAR calibration and held-out evaluation — 2026-12-11

A [subsequent recall study](RECALL.md) separates blink counting from this stricter closure state and evaluates new untouched videos 9/10/11. The historical results below remain unchanged.

The old absolute threshold failed on independent footage. This follow-up uses an explicit video-disjoint calibration/test split. Eyeblink8 video 1 is now development-only because its result was already inspected. No numbers below establish fatigue accuracy.

**Outcome:** the relative method reduces event FP from 335 to 5, but misses 20/31 annotated blinks. Pooled event precision improves from 6.42% to 68.75%, recall drops from 74.19% to 35.48%. Video 4 detects only 4/19 events. This is a precision/recall tradeoff, not a solved threshold-transfer problem. The classifier remains opt-in and experimental.

## Fixed protocol

- Initial preregistration `5adcb3b`, before new inference; amended after calibration-only diagnostics, then code and selected parameters frozen/pushed as `ec15aff` before any held-out extraction/inference. Calibration videos **2, 3**; held-out videos **4, 8**. First 120 seconds of capture time from each, all native frames scaled to 320x240. The split is by video/session; driver identities were not established, so this is not a verified subject-disjoint study.
- Models, crop, EAR geometry, RFB score 0.7 and NMS 0.3 remain unchanged.
- A fixed trailing **80 ms causal median** filters EAR for both fitted policies (legacy 0.291 retains raw EAR). At 5 fps the filter normally contains only one sample and cannot repair undersampling. Startup baseline is the linearly interpolated **P90** of the filtered valid EAR samples from `[0,10)` seconds, at least 30 samples. Freeze it at 10 seconds. No future data or labels update it. Prefix predictions remain `unknown`; all comparator metrics exclude that same prefix.
- Relative threshold = baseline x fitted ratio. Search ratio 0.700..1.000 in 0.005 steps. Absolute comparator search 0.150..0.350 in 0.002 steps. Maximize macro blink-event F1 on calibration videos, break ties by macro strict-frame F1, fewer event FP, lower threshold. No hysteresis. The initially unsmoothed relative policy achieved only 0.2972 macro event F1 on calibration; its artifacts are retained. The fixed 80 ms median amendment improved calibration macro event F1 to 0.4000 before the held-out run.
- Selected **ratio 0.890**, fitted absolute comparator **0.264**. Artifact and scoring code hashes were committed before any held-out extraction or inference. The operational per-session prefix is unlabeled test-time normalization, not labeled test tuning.
- Event matcher remains greedy one-to-one interval IoU >=0.1, without added tolerance. This differs from the publisher's >0.2 threshold and per-eye benchmark. Complete runs crossing capture gaps >0.5s or a boundary are excluded; unknown/missing frames do not become open samples. Frame labels require both eyes tagged 90–100% closed, excluding invisible frames.
- Full inference ran on native Windows x86_64 ncnn f8cd618, scalar configuration/SSE2 baseline, one thread. **These full-sequence results were not run inside QNX.** The earlier 16-frame QNX TCG spot-check is historical equivalence evidence only. C++ raw output hardcodes 5 fps; this evaluation restores original capture timestamps before classification and scoring, and ignores its printed sampled-closure durations.

## Results

Pooled TP/FP/FN metrics below sum the registered sessions; parameter selection used macro F1, not these pooled values.

| Split | Policy | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Calibration (2+3) | legacy_0.291 | 30 | 402 | 15 | 6.94% | 66.67% | 12.58% |
| Calibration (2+3) | fitted_absolute | 14 | 9 | 31 | 60.87% | 31.11% | 41.18% |
| Calibration (2+3) | relative | 17 | 30 | 28 | 36.17% | 37.78% | 36.96% |
| Holdout (4+8) | legacy_0.291 | 23 | 335 | 8 | 6.42% | 74.19% | 11.83% |
| Holdout (4+8) | fitted_absolute | 19 | 39 | 12 | 32.76% | 61.29% | 42.70% |
| Holdout (4+8) | relative | 11 | 5 | 20 | 68.75% | 35.48% | 46.81% |

| Split | Video | Frames | Prefix baseline | Threshold | TP/FP/FN | Coverage after warmup |
|---|---|---:|---:|---:|---|---:|
| calibration | 2 | 3574 | 0.306778 | 0.273033 | 9/26/16 | 100.00% |
| calibration | 3 | 3578 | 0.298113 | 0.265321 | 8/4/12 | 100.00% |
| test | 4 | 3601 | 0.273881 | 0.243754 | 4/1/15 | 100.00% |
| test | 8 | 3580 | 0.303102 | 0.269761 | 7/4/5 | 100.00% |

Strict both-eyes-fully-closed frame metrics on the same held-out visible frames are also retained. They are not the blink-interval metric and should not be substituted for it.

| Policy | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| legacy_0.291 | 122 | 3414 | 0 | 3055 | 3.45% | 100.00% | 6.67% |
| fitted_absolute | 76 | 306 | 46 | 6163 | 19.90% | 62.30% | 30.16% |
| relative | 53 | 168 | 69 | 6301 | 23.98% | 43.44% | 30.90% |

The raw-to-relative comparison combines filtering and normalization. The fitted absolute comparator uses the same filter and a threshold learned on the same calibration videos. No comparator was selected or retuned from the held-out results.

Full machine-readable summaries, calibration candidate scores, selected parameter hashes and calibrated model telemetry are in [results/calibrated](results/calibrated). Original media and publisher labels remain outside the source repository. A single held-out evaluation is retained, including failures. Neither the ratio nor the policy weights were revised from the held-out outcomes.

The retained figure can be regenerated without scoring again using `python evaluation/plot_calibration.py` (optional Matplotlib dependency).

## Post-hoc error diagnosis (no retuning)

After the frozen test, video 4's prefix baseline was 0.273881 while its later non-blink filtered EAR median was 0.285958. Its fully-closed median was 0.250160, above the frozen 0.243754 threshold; 50/82 fully-closed samples therefore missed that cutoff. In video 8, 19/40 fully-closed samples missed its 0.269761 cutoff. This shows that a fixed initial baseline does not remove within-session feature overlap/drift. It does not isolate pose, illumination, crop or landmark regression as the cause. These diagnostics were computed after testing and were **not** used to tune the ratio, filter, prefix or event rule; `posthoc_error_analysis.json` records them.

## Deployment and reproduction

The new classifier is an explicit **host-side postprocessor** of raw QNX/host EAR telemetry in `agent/ear_calibration.py`. QNX C++ perception is unchanged; its historical absolute-threshold labels are overwritten only in a separate derived JSONL. This does not claim the new normalization runs inside the guest.

```sh
python evaluation/prepare_calibration.py --archive /path/eyeblink8.zip --work-dir /path/sessions --split calibration
# Build the unchanged native executable using evaluation/README.md.
# Repeat this exact invocation for N=2,3 before fitting, then N=4,8 after freeze.
dms_pipeline_host models/RFB-320.param models/RFB-320.bin models/pfld-sim.param models/pfld-sim.bin /path/sessions/N/frames.bgr /path/sessions/N/raw-events.jsonl 0.291
python evaluation/calibrate_ear.py --split calibration --work-dir /path/sessions --output-dir out/calibrated
# Freeze and commit parameters + code before preparing/inferencing test sessions.
python evaluation/prepare_calibration.py --archive /path/eyeblink8.zip --work-dir /path/sessions --split test
# Run the same dms_pipeline on sessions/4 and sessions/8, as above.
python evaluation/calibrate_ear.py --split test --work-dir /path/sessions --output-dir out/calibrated
python -m unittest discover -s evaluation -p 'test_*.py' -v
```

Deploy the frozen artifact without fitting it on a new labeled clip:

```sh
python agent/ear_calibration.py --events events.jsonl --parameters evaluation/results/calibrated/ear_parameters.json --output out/calibrated-events.jsonl
python agent/dms_agent.py --events out/calibrated-events.jsonl --output-dir out/agent
```

For the native-rate evaluation output, also supply `--timestamps-json /path/sessions/4/times.json` to restore capture time. A normal QNX 5 fps stream already has the expected source timestamps. Do not feed nominal 5 fps timestamps to native 30 fps footage.

The calibrated streams were also passed through the unchanged Agent with a synthetic high-risk trip context. Video 4's first sustained-closure gate was at 22.96s, before its preventive gate at 42.06s (reported lead -19.10s); video 8's gates were 76.69s and 112.31s. These are derived model gates with synthetic context, not fatigue-labeled warning outcomes. Full host replay transcripts are retained; neither a positive nor negative gate lead establishes fatigue accuracy.

## Updated demonstration

The old 52-frame, 10.2-second measured clip cannot warm up a 30-second blink-rate estimator. It does not demonstrate a preventive warning with the current default. The legacy 2.20-second lead is not a current validated result.

`python agent/make_policy_demo.py --output-dir out/policy_demo` creates a **separate, entirely synthetic** 60-second fixture. Thirty blinks/minute until 30s and high synthetic context trigger the preventive chain at 30.0s; scripted sustained closure first crosses its gate at 31.2s. Scripted reply at 30.8s defers escalation, worsening resumes it at 31.4s; observed recoveries at 33.6s and 46.6s follow strong warnings. These are state-machine checks, not measured fatigue lead time or intervention efficacy. No real footage is relabeled or repeated to create this fixture.

The new narrated video presents measured QNX integration, synthetic profile learning, actual held-out results and the labeled synthetic closed loop. `demo/render_demo.py` uses retained telemetry, optional original Pexels BGR frames, Pillow, FFmpeg and offline Microsoft Zira synthetic narration. It reads no test labels.

## Remaining limits

The prefix assumes mostly open eyes and an attentive startup session. It abstains during warmup and cannot provide eye-closure alerts in that interval. The 0.890 ratio is an empirical feature cutoff, not a physical eyelid-closure percentage. EAR warmup followed by 30 valid seconds of rate observation needs roughly 40 seconds before the full rate feature is available. A baseline can be wrong if startup eyes are mostly closed, pose changes, tracking fails or lighting shifts. A frozen session baseline does not handle subsequent distribution drift. Model/crop error, 5 fps undersampling, imperfect annotations, a small non-subject-verified split, and event definition mismatch remain. No physiological PERCLOS claim is made from EAR alone.

The agent's long-window nuisance-alert improvement remains a synthetic finding (100/100 legacy vs 0/100 revised phase trials). Long no-blink/high-context intervals can still cause alerts. Eyeblink8 contains blink labels, not fatigue truth; synthetic profile recovery and scripted reopening do not validate fatigue prediction or causal benefit. QEMU TCG timing is not an online lead-time or real-device performance measurement.

Source and license: [Eyeblink publisher](https://www.blinkingmatters.com/research), GPL3 as stated there; archive SHA256 is recorded in `calibration_protocol.json`. Original data and annotations are not bundled. Project integration code remains MIT with upstream attributions.
