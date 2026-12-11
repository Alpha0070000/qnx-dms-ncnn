# Evaluation — 2026-12-11

The subsequent [calibration/held-out follow-up](CALIBRATION.md) has now
been completed on new videos. It reduces false blink events while leaving
substantial missed events. The original failure below remains unchanged.

The policy evaluation found a short-window nuisance-alert problem. The
independent perception test found a separate, substantial threshold-transfer
failure. Both are retained in the results.

## Policy scenarios and ablations

Run from the repository root with Python 3.10+.

~~~sh
python evaluation/evaluate_scenarios.py --output-dir out/evaluation
python -m unittest discover -s evaluation -p test_evaluation.py -v
~~~

Five contexts are crossed with five synthetic signals and five policies,
giving 125 combinations. Each signal lasts 120 seconds at 5 fps.

Contexts cover daytime city driving at 20 minutes, daytime highway at 100
minutes, night highway at 100 minutes with cool/hot cabins, and daytime
highway at 180 minutes. Signals cover regular 14/min blinks, a four-second
initial gap followed by regular blinks, continuous open eyes without blinks,
30/min short blinks, and regular blinks with a two-second closure at 60 s.

Policies are the sustained-closure gate, context-only precursor, a generic
150-minute/14-bpm profile, the legacy personal four-second rate window, and
the updated personal 30-second rate window. Feature removal leaves the
original weights and threshold 65 in place. The context-only precursor is
capped at 55 by construction. This ablation does not establish that no other
context-only policy could work. Closure trend and motion affect total
risk, while the precursor gate uses context and blink deviation only.
gate_entry_count counts stateless threshold crossings, not actual tool
calls in the full intervention state machine.

The 100 seeded phase trials use synthetic regular 14/min blinks, the
night/highway/hot/100-minute context, and uniformly varied blink phase.
The legacy four-second window produced a preventive alert in 100/100
trials. The 30-second window produced none. These are synthetic nuisance
alerts; no real-driver fatigue labels are available.

A four-second interval has only about 0.93 expected blinks at a 14/min
baseline. The old rule turned a zero count into maximum relative deviation.
The new default waits for 30 seconds of valid observations. Missing-rate
windows contribute zero. Sustained-closure warnings remain active during
this warmup. The threshold and other score weights remain unchanged.

In the scripted high-risk cases, the new policy first flags continuous
zero blinks and 30/min blinks at 30.0 s. It does not pre-warn before an abrupt
two-second closure preceded by regular blinks; the closure gate activates
at 60.2 s. The unchanged context mapping still flags a sufficiently long
open-eye/no-blink interval in a high-risk context. This is a heuristic policy
with remaining sensitivity to count noise and detection errors.

## Independent perception protocol

The protocol was committed as c3d16aa before inference. It freezes the
original RFB-320 and PFLD models, the 0.291 EAR threshold, and the selection
of Eyeblink8 video 1's first 60 seconds of capture time. The threshold was
not tuned on the independent slice.

The publisher provides the archive and documents the tags/timestamps.
The publisher states GPL3 for the available data. Original media, tags and
timestamps are downloaded outside the repository and retain their source
terms. This repository stores evaluation code, aggregate results, and
model-derived telemetry. No dataset video or model weights are vendored.

- Publisher and annotation format — https://www.blinkingmatters.com/research
- Archive — https://www.blinkingmatters.com/files/upload/research/eyeblink8.zip
- Archive SHA256 — 856cb82f3437f3c0d94633027cb74cf74186920ca5926aeebb630d715eba9295
- Clip — eyeblink8/1/26122013_223310_cam.avi
- Tags and capture times — matching .tag and .txt files
- ncnn — f8cd618ea92cf9247196b7383687491ac6e84b81

The container advertises 30 fps. The capture-time sidecar has variable
spacing, so the first 60 seconds contain 1665 frames (last sample at
59.984614 s). Decode consecutive frames without fps resampling, resize
640x480 to 320x240, and retain the original frame-index-to-time mapping.
The original C++ tool's output timestamps/closure durations assume a 5 fps
input; the evaluator ignores these intermediate time fields and restores
capture times from the publisher sidecar. One acquisition gap between
frames 1103 and 1104 lasts 4.482 seconds. Frame metrics remain sample-based;
the event rule retains capture-time intervals across the gap as frozen,
so event durations near that gap have additional uncertainty. The intermediate log's 307.8
seconds of closed samples is therefore not a duration measurement for
this test.

### Reproduce

~~~sh
python evaluation/prepare_independent.py --work-dir out/eyeblink8
~~~

Build ncnn for the native Windows host with MinGW CMake/Ninja, Vulkan and
OpenMP off, and the same scalar flags as the QNX build. Use matching source
and generated headers to compile test/dms_pipeline.cpp. The recorded host
used GCC 16.2.0, Release, SSE2 baseline, and one inference thread. AVX-family
features were off.

Example PowerShell commands from the repository root follow. Place model
files from the upstream URLs in the root README under models/.

~~~powershell
cmake -S ../ncnn -B ../ncnn/build-host-scalar -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=D:/msys64/ucrt64/bin/gcc.exe -DCMAKE_CXX_COMPILER=D:/msys64/ucrt64/bin/g++.exe -DNCNN_VULKAN=OFF -DNCNN_OPENMP=OFF -DNCNN_SHARED_LIB=OFF -DNCNN_BUILD_EXAMPLES=OFF -DNCNN_BUILD_TOOLS=OFF -DNCNN_BUILD_BENCHMARK=OFF -DNCNN_BUILD_TESTS=OFF -DNCNN_AVX=OFF -DNCNN_AVX2=OFF -DNCNN_AVX512=OFF -DNCNN_FMA=OFF -DNCNN_FMA4=OFF -DNCNN_XOP=OFF -DNCNN_F16C=OFF
cmake --build ../ncnn/build-host-scalar -j 8
g++ -std=c++11 -O2 -I../ncnn/src -I../ncnn/build-host-scalar/src test/dms_pipeline.cpp ../ncnn/build-host-scalar/src/libncnn.a -o out/dms_pipeline_host.exe
out/dms_pipeline_host.exe models/RFB-320.param models/RFB-320.bin models/pfld-sim.param models/pfld-sim.bin out/eyeblink8/independent.bgr out/eyeblink8/intermediate.jsonl 0.291
python evaluation/evaluate_independent.py --predictions out/eyeblink8/intermediate.jsonl --tags out/eyeblink8/eyeblink8/1/26122013_223310_cam.tag --timestamps out/eyeblink8/eyeblink8/1/26122013_223310_cam.txt --output-dir out/evaluation
~~~

The frozen protocol records model SHA256 values. Native-host timing is
separate from QNX timing.

### Frozen results

| Measurement | Result |
|---|---:|
| Input frames | 1665 |
| Frames with face/landmark output | 1665 / 1665 |
| Predicted closed frames | 1539 / 1665 (92.43%) |
| Both-eyes-fully-closed frame TP / FP / FN / TN | 14 / 1525 / 0 / 126 |
| Frame precision / recall / F1 | 0.91% / 100% / 1.80% |
| Complete annotated blink intervals | 4 |
| Complete predicted blink intervals | 65 |
| Blink TP / FP / FN | 3 / 62 / 1 |
| Blink precision / recall / F1 | 4.62% / 75.00% / 8.70% |
| Boundary/interrupted predicted runs, reported separately | 2 |

Frame positives require both eyes tagged 90–100% closed by the publisher.
Either eye marked invisible excludes that frame. Event labels use the
publisher blink IDs, with left/right closure treated as a combined event.
Predicted runs must be bracketed by observed open frames. Boundary runs
are reported separately. Events are greedily matched one-to-one in
descending interval IoU at a frozen minimum of 0.1; no timing tolerance is
added. This is a small combined-eye evaluation with its own explicit
matching rule, and does not reproduce the publisher's per-eye benchmark.

The independent frame EAR median is 0.277378, below the frozen threshold.
Manual inspection of the first frame shows open eyes; its predicted EAR
is 0.280790 and it is classified closed. The threshold learned on the
original clip fails to transfer to this subject/image condition. Full
output coverage therefore does not indicate correct classification.
The data do not isolate whether face size, crop, landmark regression or
subject-specific geometry contributes most.

These recordings contain blink labels without fatigue-onset ground truth.
They support blink/perception evaluation and policy stress tests.
Real-world fatigue-prediction accuracy and intervention effectiveness
remain unmeasured.

### QNX equivalence spot-check

The first 16 consecutive independent frames were also processed in the
QNX 8.0 guest with the same models and frozen threshold. The program returned
0. All 16 eye states agreed with the native host and the maximum absolute
EAR difference was 0.000001. The full 1665-frame metrics above were measured
on the native host. Host/QNX agreement on these 16 frames supports the
interpretation that the failure is in the shared threshold/model pipeline.
It does not establish full cross-platform numerical equivalence.

The QNX spot run averaged 3030.805 ms/frame for RFB and 8736.590 ms/face frame
for PFLD, including their pre/postprocessing, under Windows QEMU TCG
software emulation with the scalar/SSE2 baseline and one inference thread.
The native Windows run averaged 22.867 and 58.170 ms respectively under its
native scalar/SSE2 host build, one thread. These are separate environments
and are not real-time target-performance claims.

## Effect on the original demo

The original 52-frame clip lasts 10.2 seconds and never completes the new
30-second rate window. The current default has no preventive alert. It
still produces strong warnings at frames 31 and 42. The old 2.20-second
sample-time lead can be reproduced using --blink-window-s 4 and is
retained as a historical demonstration of the fragile short-window rule.
agent/demo_transcript.txt contains the current default run;
agent/demo_transcript_legacy.txt retains the earlier demonstration.

Previously prepared videos or Devpost text that show frame-20 preventive
warning should identify the legacy configuration or be revised before
submission.

## Remaining work

The separate calibration/held-out study is documented in the follow-up.
Its precision/recall tradeoff does not establish reliable transfer. Longer
rate windows address one count-noise mechanism while potentially delaying
warnings. Further independent subjects, higher-rate capture and
fatigue-labeled observations are needed before making performance claims
about fatigue prediction.
