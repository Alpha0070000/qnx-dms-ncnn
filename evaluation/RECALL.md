# Blink recall optimization — 2026-12-12

This follow-up optimizes **blink-event counting**, with a separate causal temporal channel. The original stricter eye-state classifier remains unchanged. Better blink recall does not establish better severe-closure recognition, fatigue prediction or intervention efficacy.

**New holdout outcome:** recall rises from 65.43% to 72.84% and precision from 25.24% to 33.15% on the SAME 81 annotated blinks. Missed events fall from 28 to 22; false events fall from 157 to 119. The calibration precision floor of 50% did not transfer. Video 11 remains a substantial failure (TP10/FP59/FN16). This is a limited improvement, not a reliable generalized blink detector.

## Calibration-only diagnosis

Only Eyeblink8 videos 2 and 3 were used to diagnose and select parameters. Already inspected videos 1, 4 and 8 were excluded from tuning and from the new independent evaluation. New holdout is videos **9, 10, 11**, each first 120 seconds of original capture time; all native frames, 320x240 BGR. The split is video/session-disjoint, not verified subject-disjoint and not cross-dataset validation.

The prior relative policy missed 28/45 calibration blinks. In 26, even the raw minimum EAR stayed above the old cutoff; in 2, raw EAR crossed but the 80ms median did not. Five of video 3's 20 annotated blinks had no both-eyes-fully-closed samples, and all five were missed. Video 2 had 25 blinks containing fully closed samples, but the prior policy detected only 9. This points to shallow landmark responses, baseline/threshold mismatch, and temporal filtering; it does not isolate lighting, crop, pose or regression error as the underlying cause.

The initial 600 threshold-only configurations did not solve recall under the declared precision constraint. The selected rolling-open variant gave TP13/FP9/FN32 on calibration (recall 28.89%). These failed results and code are retained in commit **59a00a2** and threshold_only_* artifacts, not silently discarded.

## Separate blink and closure channels

- eye_state, ear_filtered, ear_baseline and ear_threshold use the prior **10s P90 startup / 0.890 ratio / 80ms median** classifier, unchanged. All 7152 calibration rows matched these prior fields exactly.
- blink_count uses confirmed temporal events. A rolling quantile of prior EAR samples supplies a local reference. The current sample never contributes to its own reference.
- Selected local history **1.0s**, quantile **0.50**, blink median **0.00s**, dip ratio **0.960**, recovery ratio **0.970**, duration **0.08–1.00s**.
- Reference is frozen during a candidate. Count only after observed recovery within duration bounds. Missing/gapped data interrupt candidates; timeout invalidates a candidate without incrementing blink_count. A suppression period waits for return to the rolling reference. Candidate states are detector internals, not physical eye-closure labels.
- Added JSON fields are blink_event `[start_s,end_s,start_frame,end_frame]` on confirmation, blink_candidate_state, blink_baseline, blink_ear_filtered and policy_family. blink_baseline reports the prior rolling reference; an active candidate uses its cached onset reference internally. A shallow blink can increment blink_count while the stricter eye_state stays open. Consumers must not derive this count solely from eye_state transitions.
- Initial 10s warmup stays unknown and is excluded from every compared policy's scoring. The 30-valid-second Agent rate window remains unchanged.

## Preregistration and freezing

Initial split/protocol commit **69cbe81**. A calibration-only amendment added the temporal event channel after the threshold-only failure. Of 432 temporal candidates, select maximum macro event F2 subject to pooled calibration precision >=0.50 and each calibration video's precision >=0.35. F2 = 5TP / (5TP + FP + 4FN), averaged per calibration video. Tie breaks are macro recall, macro F1, macro strict-frame F1, fewer FP, then enumeration order. If no candidate qualifies, the declared fallback is highest macro F1 and report the failed constraint. The chosen candidate met the precision constraint; calibration TP35/FP17/FN10 gives pooled P67.31%, R77.78%, F1 72.16%. This is calibration performance.

All selected parameters, protocol, scoring code hashes, failed attempts, diagnostics and checks were **committed and pushed as 54863b3 before extracting or inferring the new holdout**. Holdout folder absence was checked. New models, weights, detector score, crop and NMS were not tuned. Test results did not change any selected parameter, duration or matcher.

## New held-out results

The SAME new video inputs are run through all four policies. These results do not reuse the previous 31-event test as a fresh holdout.

| Split | Policy | TP | FP | FN | Precision | Recall | F1 | F2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Calibration 2+3 | raw_0.291 | 30 | 402 | 15 | 6.94% | 66.67% | 12.58% | 24.51% |
| Calibration 2+3 | previous_absolute | 14 | 9 | 31 | 60.87% | 31.11% | 41.18% | 34.48% |
| Calibration 2+3 | previous_relative | 17 | 30 | 28 | 36.17% | 37.78% | 36.96% | 37.44% |
| Calibration 2+3 | selected | 35 | 17 | 10 | 67.31% | 77.78% | 72.16% | 75.43% |
| New holdout 9+10+11 | raw_0.291 | 26 | 219 | 55 | 10.61% | 32.10% | 15.95% | 22.85% |
| New holdout 9+10+11 | previous_absolute | 31 | 102 | 50 | 23.31% | 38.27% | 28.97% | 33.92% |
| New holdout 9+10+11 | previous_relative | 53 | 157 | 28 | 25.24% | 65.43% | 36.43% | 49.63% |
| New holdout 9+10+11 | selected | 59 | 119 | 22 | 33.15% | 72.84% | 45.56% | 58.76% |

| New video | Frames | Truth events | TP/FP/FN | Precision | Recall | F1 |
|---|---:|---:|---|---:|---:|---:|
| 9 | 3602 | 26 | 24/18/2 | 57.14% | 92.31% | 70.59% |
| 10 | 3598 | 29 | 25/42/4 | 37.31% | 86.21% | 52.08% |
| 11 | 3600 | 26 | 10/59/16 | 14.49% | 38.46% | 21.05% |

On the new holdout, temporal versus previous relative gives recall **72.84% vs 65.43%**, precision **33.15% vs 25.24%**, with **22 vs 28** missed blinks. Both false positives and false negatives remain visible in the report. The strict fully-closed frame metrics in test_summary.json are unchanged from previous_relative by construction; they are not evidence of a new closure detector.

The figure can be regenerated with `python evaluation/plot_recall.py` (optional Matplotlib dependency). All 10800 new output rows were accepted by the existing Agent stream parser with monotonic frame times and blink counts.

## Metric and environment limits

Ground-truth blink intervals, prefix, missing-label rules, acquisition gaps >0.5s and the greedy one-to-one temporal IoU>=0.1 matcher remain the same. The new detector's predictions are confirmed dip/recovery intervals with an explicitly fitted duration rule; previous policies predict complete eye_state closed runs. All truth events remain in recall denominators when the detector abstains or times out. This differs from the publisher's per-eye and >0.2 benchmark, so do not compare the values as official benchmark scores.

All new full inference is **native Windows x86_64 ncnn f8cd618, scalar/SSE2 baseline, one thread**, with unchanged RFB-320/PFLD weights. This is not a full QNX evaluation. Historical 16-frame QNX equivalence evidence remains limited to that check. The C++ raw tool hardcodes 5fps timestamps/closure durations; original capture sidecars are restored before classification and scoring. Do not treat its printed sampled_closed_s as the duration of these native-rate clips. QEMU TCG timing is not real-device performance or online warning lead time.

This is a small same-dataset session split with a repeatedly used calibration set. It does not establish subject generalization, cross-dataset robustness or clinical fatigue validity. Duration/ratio filtering can miss unusual blinks, head motion can imitate dips, slow drift can corrupt the reference, and 5fps input cannot resolve all short events. The old strict eye-state limitations and startup blind period remain. No test outcomes were used to choose the new parameters.

## Post-hoc diagnosis, without retuning

Publisher tags mark calibration videos 2/3 and new videos 9/10 as no glasses, but video 11 as glasses. Visual inspection of its first false-event frame confirmed eyewear. This is a calibration coverage gap and a possible contributor, not proof of a glasses-specific causal effect: there is only one such new session, with identity/pose/illumination confounded. No videos or labels were excluded from the primary result.

All three new sessions have 100% model output coverage after the common prefix, so missing model outputs do not account for the errors. Median frame-to-frame face-center movement during false versus matched events was 0.098 vs 0.153 input pixels in video 9, 0.281 vs 0.349 in video 10, and 0.256 vs 0.424 in video 11. These post-hoc aggregates do not support assuming a simple high-head-motion cutoff would remove the false events. None of the false events overlapped an invisible-eye tag. Coverage and publisher visibility tags do not establish correct landmark placement.

The next development step should examine eye-feature separability and calibration coverage (eyewear, pose, illumination), with additional independently held-out material. Simply scanning more EAR thresholds on these now-inspected sessions would invalidate the next test. The existing severe-closure classifier and synthetic driver profile/risk weights remain separate limitations. Detailed diagnostic aggregates are retained in posthoc_diagnosis.json; parameters and scoring code stayed frozen.

## Agent integration regression

The frozen event detector plus the unchanged 30-second Agent window was run on 100 seeded synthetic normal-blink phases (120s, 5fps, 14/min, one low-EAR sample per blink, high synthetic night/hot/highway context). There were 0 preventive-alert trials and 0 sustained-closure trials. This narrow regression does not establish real-driver false-alarm performance. Results and reproduction are in policy_integration.json and `python evaluation/check_recall_policy.py`. Driver-profile constants and risk weights were not tuned from the new test footage.

## Reproduce

Python 3.10+ and FFmpeg are required; evaluation itself uses the standard library.

```sh
# Native scalar executable build and model download are documented in evaluation/README.md.
# Reuse the registered calibration sessions only.
python evaluation/optimize_recall.py --split calibration --work-dir /path/sessions --output-dir out/recall
# Freeze parameters and source before preparing/inferencing new holdout.
python evaluation/prepare_calibration.py --protocol evaluation/recall_protocol.json --archive /path/eyeblink8.zip --work-dir /path/sessions --split test
# For N=9,10,11, run unchanged perception and retain the raw output.
dms_pipeline_host models/RFB-320.param models/RFB-320.bin models/pfld-sim.param models/pfld-sim.bin /path/sessions/N/frames.bgr /path/sessions/N/raw-events.jsonl 0.291
python evaluation/optimize_recall.py --split test --work-dir /path/sessions --output-dir out/recall
python -m unittest discover -s evaluation -p 'test_*.py' -v
```

Use the frozen artifact on another perception stream, without fitting on its labels:

```sh
python agent/adaptive_ear.py --events events.jsonl --parameters evaluation/results/recall/parameters.json --output out/blink-events.jsonl
python agent/dms_agent.py --events out/blink-events.jsonl --output-dir out/agent
```

For native-rate C++ evaluation output, also pass `--timestamps-json /path/sessions/N/times.json`; normal 5fps QNX source timestamps need no such override. The production CLI matched all 3574 calibration video-2 JSON objects from the evaluator. Thirty-five regression checks passed before the new holdout, including unchanged closure state, shallow blink counting, spike rejection, sustained-closure freeze, gap interruption, causality and scorer FN denominators.

Source: [Eyeblink8 publisher](https://www.blinkingmatters.com/research), GPL3 as stated there. Original video/tags remain outside this source repository. Archive/model hashes, selected code hashes and results are retained under evaluation/results/recall and recall_protocol.json. Project integration code is MIT with upstream attribution.
