# IoU tracking calibration experiment

This is a calibration-only experiment on branch `tracking-experiment`, following
the RGB study checkpoint b66f9a7. No independent test media or annotations were
downloaded, viewed or processed. No model weights, eye thresholds or crop settings
were tuned during this run. The original parameter manifest remains an obsolete
initial snapshot, used here only to recover its selected calibration policy.

**The declared stop gate fails.** Both tracked CNN and relative EAR pooled
precision remain below 50%. Stop blink-count optimization under this experiment.
The branch is not a validated production replacement. The proposed fallback is
EAR trend display with explicit quality/unknown flags, requiring its own careful
delivery changes. That fallback has not been implemented by this experiment.

## Method and actual execution

The native localizer returns up to three detected faces, sorted by descending
area, with landmarks for each face. Top-level largest-face output remains
compatible. The tracker initializes to the largest face and then takes the
highest-IoU candidate if IoU >=0.3. A gap >0.5s, missing detections or failed
association causes reset or re-anchoring to the largest face. It uses no identity
recognition, source annotation or future frame. It cannot guarantee identity
continuity across camera cuts. The blink state machines have no explicit
track-identity reset, which remains a limitation.

The same 38 official-train calibration clips, including seven clear-glasses
clips, are processed at native FPS: 13,452 frames, 153 valid complete target
blinks, 24 in the glasses subset. The original malformed publisher interval
remains uniformly excluded. No video is removed based on performance.

Inference ran on Windows CPU using native ncnn scalar/SSE2, one ncnn thread,
with host Python appearance classification. This is not a QNX rerun and reports
no target latency. The new executable is `eye_localizer_tracked.exe`; the
original executable is preserved. Predictions and probability banks are under
`inference_tracked/calibration/`, with the original `inference/calibration/`
and published RGB calibration artifacts preserved.

## Whole-clip results

Temporal IoU >=0.1, target-face IoU condition, same matching rules and same valid
ground-truth denominator as the initial RGB study. Relative EAR retains its
existing 10s initialization, so its whole-clip recall includes that limitation.

| Policy | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Initial CNN, largest face | 48 | 177 | 105 | 21.33% | 31.37% | 25.40% |
| CNN, tracked | 43 | 146 | 110 | 22.75% | 28.10% | 25.15% |
| Initial relative EAR | 14 | 212 | 139 | 6.19% | 9.15% | 7.39% |
| Relative EAR, tracked | 15 | 191 | 138 | 7.28% | 9.80% | 8.36% |
| Initial fixed EAR 0.291 | 42 | 537 | 111 | 7.25% | 27.45% | 11.48% |
| Fixed EAR 0.291, tracked | 37 | 423 | 116 | 8.04% | 24.18% | 12.07% |

| Tracked policy, clear glasses | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| CNN | 12 | 36 | 12 | 25.00% | 50.00% | 33.33% |
| Relative EAR | 3 | 75 | 21 | 3.85% | 12.50% | 5.88% |
| Fixed EAR 0.291 | 5 | 56 | 19 | 8.20% | 20.83% | 11.76% |

CNN removes 31 false positives but also loses five true positives. Glasses CNN
recall is unchanged at 50%, while false positives fall from 50 to 36. This is
insufficient to establish reliable blink counting. The generated detailed
analysis also retains the shared post-10s evaluation, per-video results and
localization diagnostics. No policy is promoted based on these scores.

## What the localization comparison shows

The selected face differs from the per-frame largest face in 3,445 frames.
Target-matching frames fall from 10,081 to 8,698 out of 13,255 target-visible
frames, or 76.05% to 65.62%. Selections matching another reference person rise
from 2,583 to 3,979 frames. These other-person counts can include frames where
the evaluation target is absent.

Thus this continuity heuristic worsens alignment with the publisher-derived
dominant-track evaluation target. Initial largest-face anchoring, re-anchoring
and multiple people/camera cuts remain relevant explanations. These figures do
not isolate their individual causal contributions or prove how a fixed-camera,
single-driver setup would behave. MPEblink movie footage has no fatigue labels.

Across all 13,452 frames, the new native output's largest-face box and landmarks
exactly match the original localization values. All face arrays satisfy the
top-three and descending-area constraints. This supports attributing selection
differences to the tracker rather than a changed top-level largest-face result.
Hashes recorded for 313 original calibration files remain unchanged.

## Verification and reproduction

The full 74-test suite passes. Review found that the existing continuity unit
test did not actually make the competing face larger. Only its test input was
corrected; the eight tracker tests still pass. Algorithm code was not altered
in response to calibration scores.

Actual local asset roots used in this run follow. Paths describe this workstation
and must be replaced for another machine; third-party data and weights stay local.

```powershell
$rgbWork = 'C:/Users/Alpha/Documents/Codex/2026-12-07/qnx-demolauncher-thread-01a24709-0a0a-7bc3/work/rgb-glasses-20261213'
$appearanceWork = 'C:/Users/Alpha/Documents/Codex/2026-12-07/qnx-demolauncher-thread-01a24709-0a0a-7bc3/work/eye-appearance-20261212'
$ncnnBuild = 'C:/Users/Alpha/Documents/Codex/2026-12-07/qnx-demolauncher-thread-01a24709-0a0a-7bc3/work/evaluation-20261211/ncnn-host'
$ncnnSource = 'C:/Users/Alpha/Documents/Codex/2026-12-06/windows-11-qemu-qnx-sdp-8/work/ncnn'
$payload = 'C:/Users/Alpha/Documents/Codex/2026-12-06/windows-11-qemu-qnx-sdp-8/work/payload'
$pfld = 'C:/Users/Alpha/Documents/Codex/2026-12-07/qnx-demolauncher-thread-01a24709-0a0a-7bc3/work/pfld/output'
$python = "$appearanceWork/venv/Scripts/python.exe"
$env:PATH = 'D:/msys64/ucrt64/bin;' + $env:PATH
& 'D:/msys64/ucrt64/bin/g++.exe' -std=c++11 -O2 -static -I "$ncnnBuild/src" -I "$ncnnSource/src" test/eye_localizer_host.cpp "$ncnnBuild/src/libncnn.a" -lpthread -o "$rgbWork/eye_localizer_tracked.exe"
# Fresh tracked directory is required. Do not overwrite this completed run.
& $python evaluation/run_rgb_sequence.py --work-dir $rgbWork --appearance-dir $appearanceWork --localizer "$rgbWork/eye_localizer_tracked.exe" --models "$payload/RFB-320.param" "$payload/RFB-320.bin" "$pfld/pfld-sim.param" "$pfld/pfld-sim.bin" --split calibration --track
& $python evaluation/score_tracked.py --work-dir $rgbWork
```

The first compiler invocation without the UCRT bin directory on PATH failed;
adding that directory resolved the tool dependency and the build succeeded.

Raw score output and derived detailed comparisons are in
`results/tracking/score.txt` and `results/tracking/analysis.json`.
This experiment does not merge into main, deploy to QNX, implement the proposed
fallback, change the public demo/Devpost, or perform independent testing.
