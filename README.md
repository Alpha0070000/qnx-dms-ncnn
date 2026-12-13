# Guardian Agent on QNX 8.0

An offline driver-monitoring prototype with QNX-local perception, an explicit personalized policy, and simulated interventions.

**[Watch the 174.3-second video](https://www.youtube.com/watch?v=jfrmxxP6Zj0) · [Submitted Devpost project](https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0) · [Judge's guide: claims and evidence](JUDGE.md) · [Toolchain codelab](docs/CODELAB.md)**

**Architecture:** QNX perception → local FIFO adapter → native messages → QNX C++ policy → simulated interventions. Python is the reference implementation and host profile trainer/report generator. Perception remains offline batch inference; detection accuracy did not improve and real-world fatigue prediction remains unvalidated.

**Version:** the current video shows the reviewed native-policy extension merged as `0c86f2f` and documented at `cc58520`. [`submitted-20261213`](https://github.com/Alpha0070000/qnx-dms-ncnn/tree/submitted-20261213) freezes the earlier `54f6cfe` snapshot and its [167.7-second archived video](https://www.youtube.com/watch?v=eScSngp7Yq8); it does not identify the current 174.3-second video. [Submission history](docs/SUBMISSION.md).

![Current QNX-native architecture, host synthetic profile training and simulated tools explicitly separated](docs/gallery/architecture.png)

## Repository map

| Location | Purpose and where to start |
|---|---|
| [JUDGE.md](JUDGE.md) | Claim → concrete evidence, all honest limits and shortest verification path |
| [docs/](docs) | [Step-by-step CODELAB](docs/CODELAB.md), submission receipts and [gallery provenance](docs/GALLERY.md) |
| [toolchains/](toolchains) | Project-local x86_64 QNX CMake adaptation; upstream ncnn source unchanged |
| [test/](test) | **Perception C++**: `dms_pipeline.cpp`, landmark/face/SqueezeNet tests, RFB decode/NMS and WFLW helpers |
| [qnx_policy/](qnx_policy) | **Native policy C++**: `policy.hpp`, `service.cpp`, `publisher.cpp`, `ipc.hpp`; [review](qnx_policy/REVIEW.md) and exact target evidence |
| [agent/](agent) | Python reference, synthetic profile generator, host reports, optional experimental eye postprocessing and retained fixtures |
| [evaluation/](evaluation) | Frozen protocols, calibration/independent negative results and tests; new independent RGB media remain unused |
| [demo/](demo) | Video scope, narration, renderer sources, archived versions and publication receipts |

## Verification and scope

The existing reviewed evidence records 95 host tests, 9 parity cases / 3,052 frames per execution path, and 25 target protocol/lifecycle assertions. These are software/integration checks, not fatigue accuracy. Profile history is synthetic; training remains host-side; tools/reply are simulated. All target latency must be read with its **QNX 8.0 / QEMU 11.0.3 TCG software emulation / scalar-SSE2, single-thread ncnn perception** context. [All limits](JUDGE.md#honest-limits).

Start with [JUDGE.md](JUDGE.md#how-to-verify--shortest-path) for inspection without SDK/model/media download, or the [codelab](docs/CODELAB.md) to understand the ncnn toolchain and teardown fixes. No files were moved or renamed for this navigation.

## Build & run

Prerequisites: QNX SDP 8.0 (non-commercial licence), the official QEMU Quick
Start image, ncnn, CMake >= 3.13, Ninja.

### 1. Cross-compile ncnn for QNX x86_64

The upstream ncnn tree ships a QNX toolchain file for aarch64 only. This repo
adds `toolchains/x86_64-qnx.toolchain.cmake` (same file, adapted to x86_64) so
it matches the official QEMU Quick Start image, which is x86_64.

```bat
:: run from a cmd.exe shell, from this repo's root
call C:\Users\Alpha\qnx800\qnxsdp-env.bat
set "PATH=D:\anaconda\Scripts;D:\msys64\ucrt64\bin;%PATH%"

git clone https://github.com/Tencent/ncnn.git ../ncnn
git -C ../ncnn checkout f8cd618ea92cf9247196b7383687491ac6e84b81
cmake -S ../ncnn -B ../ncnn/build-qnx-scalar -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_TOOLCHAIN_FILE=%CD%\toolchains\x86_64-qnx.toolchain.cmake ^
  -DNCNN_BUILD_TOOLS=OFF -DNCNN_BUILD_EXAMPLES=OFF ^
  -DNCNN_BUILD_BENCHMARK=OFF -DNCNN_BUILD_TESTS=OFF ^
  -DNCNN_VULKAN=OFF -DNCNN_OPENMP=OFF -DNCNN_SHARED_LIB=OFF ^
  -DNCNN_AVX=OFF -DNCNN_AVX2=OFF -DNCNN_AVX512=OFF -DNCNN_FMA=OFF ^
  -DNCNN_FMA4=OFF -DNCNN_XOP=OFF -DNCNN_F16C=OFF
cmake --build ../ncnn/build-qnx-scalar -j 8
:: result: ../ncnn/build-qnx-scalar/src/libncnn.a
```

The build above was verified on 2026-12-07: it produces an ELF64 x86-64
`libncnn.a` with QNX SDP 8.0's `x86_64-pc-nto-qnx8.0.0-g++` (GNU 12.2.0).

### 2. Build the perception tests

Use the ncnn source headers and the generated headers from the **same**
scalar build as the archive. The validation used [ncnn f8cd618](https://github.com/Tencent/ncnn/tree/f8cd618ea92cf9247196b7383687491ac6e84b81)
with AVX, AVX2, AVX512, FMA, FMA4, XOP and F16C disabled. The x86-64 SSE2
baseline remained enabled. Use the direct QNX C++ compiler for both the
archive and the applications. In this SDK, the qcc wrapper defines unix
macros that change the inline ncnn allocator path.

From the QNX SDP environment, with this repo and the ncnn checkout under the
same parent and an existing scalar build in ncnn/build-qnx-scalar, compile the four programs.

~~~
$ncnn = (Resolve-Path ../ncnn).Path
$build = "$ncnn/build-qnx-scalar"
foreach ($name in 'test_face_detect', 'test_landmark', 'test_squeezenet', 'dms_pipeline') {
    & "$env:QNX_HOST/usr/bin/x86_64-pc-nto-qnx8.0.0-g++.exe" -std=gnu++11 -O2 "-I$ncnn/src" "-I$build/src" -o $name "test/$name.cpp" "$build/src/libncnn.a"
    if ($LASTEXITCODE) { throw "QNX build failed for $name" }
}
~~~

### 3. Prepare the sequence and run inside QEMU

- [UltraFace RFB-320 weights](https://github.com/Linzaer/Ultra-Light-Fast-Generic-Face-Detector-1MB/tree/dffdddda9794a50607cba8f318507a28c1c27cab/ncnn/data/version-RFB)
- [PFLD WFLW-98 ncnn weights](https://github.com/polarisZhao/PFLD-pytorch/tree/b00750c37deaf5d133933d080d4b7a6421826812/output).
  The upstream [ncnn example](https://github.com/polarisZhao/PFLD-pytorch/tree/b00750c37deaf5d133933d080d4b7a6421826812#5-pytorch---onnx---ncnn)
  specifies 112×112 BGR divided by 255, with blobs named input_1 and 415.
  [camera.py](https://github.com/polarisZhao/PFLD-pytorch/blob/b00750c37deaf5d133933d080d4b7a6421826812/camera.py)
  supplies the padded, 1.1× square crop.
- The test clip is [Woman Looking at Camera and Blinking](https://www.pexels.com/video/woman-looking-at-camera-and-blinking-5336774/)
  by Andy Barbour under the [Pexels License](https://www.pexels.com/license/).
  Download the [640×360 rendition](https://videos.pexels.com/video-files/5336774/5336774-sd_640_360_25fps.mp4)
  as blink.mp4. The command below starts after the initial eye-closure
  interval and preserves the aspect ratio.

~~~sh
ffmpeg -ss 1.4 -i blink.mp4 -an -vf "fps=5,scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2" -frames:v 60 -pix_fmt bgr24 -f rawvideo frames.bgr
ffmpeg -f rawvideo -pixel_format bgr24 -video_size 320x240 -framerate 5 -i frames.bgr -vf "select=eq(n\,5)" -frames:v 1 -pix_fmt bgr24 -f rawvideo front.bgr
~~~

Launch QEMU from the official Quick Start image directory.

~~~bat
qemu-system-x86_64.exe -smp 8 --cpu max -m 4G ^
  -drive file=output/disk-qemu.vmdk,if=ide -kernel output/ifs.bin -nographic ^
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 ^
  -device virtio-net-pci,netdev=net0
~~~

From the Windows directory containing the executables and prepared assets,
use the Quick Start guest account to transfer them.

~~~sh
ssh -p 2222 -o MACs=hmac-sha2-512 qnxuser@127.0.0.1 "mkdir -p dms-sequence-validation"
scp -P 2222 -o MACs=hmac-sha2-512 test_face_detect test_landmark dms_pipeline RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin front.bgr frames.bgr qnxuser@127.0.0.1:dms-sequence-validation/
ssh -p 2222 -o MACs=hmac-sha2-512 qnxuser@127.0.0.1
~~~

Run the tests inside QNX.

~~~sh
cd ~/dms-sequence-validation
chmod +x test_face_detect test_landmark dms_pipeline
./test_face_detect RFB-320.bin RFB-320.param front.bgr
./test_landmark pfld-sim.param pfld-sim.bin front.bgr 98.67 35.70 216.29 201.34
./dms_pipeline RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin frames.bgr events.jsonl 0.291
~~~

For a different image, replace the four coordinates with its RFB face box.
For the automatic 70%-of-open-median threshold, omit the final argument.
Run this command on Windows to retrieve the output file.

~~~sh
scp -P 2222 -o MACs=hmac-sha2-512 qnxuser@127.0.0.1:dms-sequence-validation/events.jsonl .
~~~

### EAR and events

For each eye, EAR = (d(p2,p6) + d(p3,p5)) / (2 × d(p1,p4)), where d is
Euclidean distance. The two EARs are averaged. The
[WFLW index reference](https://huggingface.co/arthursilvadantas/drowsiness-detection-landmarks)
gives the zero-based six-point order as (60,61,63,64,65,67) for the
subject's right eye and (72,71,69,68,75,73) for the subject's left eye.

The calibration assumes most usable frames show open eyes. EARs below 70%
of the clip median are excluded from the provisional open set, then 70% of
that set's median is the closure threshold. The optional last argument
allows a measured per-clip calibration. The sample setting of 0.291 is
the rounded midpoint between 0.286894 (highest EAR among the visually
closed calibration frames) and 0.295071 (lowest EAR among the reopened
calibration frames). A run of closed samples
bracketed by open observations increments blink_count upon reopening.
Missing faces yield unknown eye state and interrupt a possible blink.
Each sample represents 0.2 seconds of clip time. head_move is the change
in face-box center in pixels between adjacent detections, including detector
jitter and any image motion. Both stage times include pre/postprocessing.


## Agent layer

The Python implementation below remains the profile trainer and reference. The same risk/windows/state-machine logic now also runs in the reviewed [QNX C++ policy service](qnx_policy/README.md), merged as `0c86f2f`. Training and template reports remain host-side. The new target path uses imported synthetic profile parameters and simulated tool requests. Its 9-case / 3,052-frame parity and fault results are in [REVIEW.md](qnx_policy/REVIEW.md).

The host-side Python 3.10+ demo generates a synthetic driver's history,
learns a profile, and replays the 52 QNX perception rows in timestamp order.
The [input fixture](agent/demo_events.jsonl) contains measured telemetry from
the Pexels clip above. The trip context, driver reply, service-area lookup,
and cabin cooling are simulated. The end-of-trip safety report uses a
deterministic template.

Run from the repository root.

~~~sh
python agent/dms_agent.py --events agent/demo_events.jsonl --output-dir out/agent
~~~

The command generates trip_history.json, driver_profile.json and
safety_report.txt, and prints the frame observations and tool calls.
The repository includes the [generated profile](agent/driver_profile.json)
and [full demo transcript](agent/demo_transcript.txt).

### Driver profile

Seed 487 generates two trips per day for 14 days (28 trips). Each trip has
local departure time, duration, road type, cabin temperature, light level,
rested blink rate, and fatigue onset with blink rate at that point. The
generator starts from 150 minutes on a cool daytime highway trip. Night
advances onset by 60 minutes, temperature above 26 °C by 12 minutes, and
city driving delays onset by 55 minutes, with up to 3 minutes of noise.

The profile marks the driver and history as synthetic. It reports the
rested blink rate learned from the synthetic trips, mean EAR seeded from
46 measured open-eye rows, the baseline onset, and the scenario estimates.
Context advances are the mean matched-cell differences across the other
factors. A negative advance means later onset. The learned baseline was
149.84 minutes, with advances of 59.64 minutes at night and 12.84 minutes in
a hot cabin, and a delay of 55.92 minutes in the city.

### Risk score and interventions

The four inputs are scaled to [0, 1].

- **C** = clip(0.5 + (minutes driven − predicted onset) / 60). Predicted
  onset is the learned baseline minus the sum of active context advances.
  Night hours and dark lighting share one factor. Road and cabin temperature
  select the other learned advances.
- **B** = clip(abs(recent blink rate − personal baseline) / personal
  baseline), using the trailing 30 seconds of valid observed eye time. The legacy
  configuration used four seconds.
- **E** = clip(positive change in closed-eye share / 0.5), comparing the
  last 1.2 seconds with the preceding 1.2 seconds.
- **M** = clip(1 − recent mean head_move / preceding mean head_move), using
  the same windows. Unavailable estimates contribute zero.

Total risk = 100 × (0.55C + 0.25B + 0.15E + 0.05M).
The preventive gate uses 100 × (0.55C + 0.25B) and fires at 65. The demo starts
at 100 minutes on a night highway trip with a 27 °C cabin, compared with
77.36 minutes of learned onset. In the legacy four-second-window demonstration, frame 20 (4.00 s) crosses the preventive
gate at 73.31. The simulated tools call voice_reminder, rest_stop_lookup and
cabin_precool in that order. They report an 8.4 km service area and a
25 °C cabin target.

Frame 30 injects the driver's reply and puts escalation on a one-second
hold while monitoring continues. Frame 31 reaches 0.40 seconds of closure.
Frame 32 worsens to 0.60 seconds and overrides the hold, issuing a strong
warning. A second sustained closure issues a warning on frame 42.
The Agent returns to monitoring after at least 0.80 seconds of open eyes
and a decline in closed-eye share. Observed recovery refers to improvement
in the underlying replay after the simulated intervention. The 5 fps clip
and four-second blink window are intended for demonstrating the policy.

## Challenges

Earlier builds retained _exit to bypass destructors. The older failure's
GDB stack reached ncnn::fastFree through Mat::release and Mat::~Mat.
In this SDK the qcc wrapper defines __unix__ and the direct C++ compiler
used for the archive omits it. ncnn's inline allocator takes different
branches: POSIX allocation/free versus manual alignment with a stored
base pointer. A mismatch across the application and archive can hand
the wrong base pointer to free. The prior installed headers also differed
from the scalar build in generated configuration. The allocator mismatch
is the supported explanation for the observed abort; the evidence
localizes it to the application/library build boundary.

The test programs now return normally. After rebuilding with the archive's
direct compiler and matching headers, test_face_detect, test_landmark,
test_squeezenet and dms_pipeline all returned 0 in the QNX 8.0 guest with
normal cleanup. The 52 replay rows match the original output field for
field with the same input and threshold. This exit verification leaves
the perception algorithms and ncnn upstream sources as they were.

## Demo and license

- Current public video: https://www.youtube.com/watch?v=jfrmxxP6Zj0
- Submitted project: https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0
- Project code: [MIT LICENSE](LICENSE); SDK/model/data terms are separate.

## Experiment log

The following previous opening, overview and experiment/validation records are retained verbatim from `cc58520`, including failures, scope notes and original numbers. They are historical records; the current judge's guide and version mapping are above.

<details>
<summary>Open the complete retained experiment record</summary>

**Reviewed QNX policy extension merged to main — December 14, 2026.** Merge commit [0c86f2f](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/0c86f2f) adds QNX-local C++ risk/state-machine execution, a JSONL/FIFO adapter, native IPC, lifecycle fault handling and slog2. Review fixes pass 95 host tests, 9 parity cases / 3,052 frames per path, and 25 target protocol/lifecycle assertions. [Full review](qnx_policy/REVIEW.md) · [Current evidence](qnx_policy/review-evidence). The original submitted version remains frozen at [`submitted-20261213`](https://github.com/Alpha0070000/qnx-dms-ncnn/tree/submitted-20261213) (`54f6cfe`). Profile training remains host-side and imports synthetic parameters. Perception remains an offline batch. Tool effects are simulated.

**Submitted to QNX Global Hackathon on December 13, 2026.** The Devpost page confirmed **Project submitted!** The initial submission code baseline is [d92fea6](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/d92fea6). [Project page](https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0) · [Submission record and evidence](docs/SUBMISSION.md) · [Current public video, December 14, 174.3 seconds](https://www.youtube.com/watch?v=jfrmxxP6Zj0).

An edge-AI driver-monitoring prototype for QNX 8.0 x86_64. The current
perception test processes a recorded image sequence in the QEMU Quick
Start guest and writes per-frame JSONL. It uses UltraFace for face boxes and
PFLD for eye landmarks, then derives eye closure, sampled blink counts
(experimental), and face-box center motion. Python on the host learns a synthetic driver profile and provides the reference replay. A reviewed C++ policy now also runs in QNX and consumes events through native messages, with simulated interventions.

The project adapts ncnn's existing QNX support to the x86_64 Quick Start
image. Timing on the QEMU TCG validation setup measures this offline
pipeline under software emulation.

Current demonstration (2026-12-14): [174.3-second English video](https://www.youtube.com/watch?v=jfrmxxP6Zj0), with reviewed QNX-local policy, native IPC/fault/slog2 evidence, measured EAR visualization, unchanged negative RGB results and a labeled synthetic replay executed on QNX. [Video sources and publication receipt](demo/VIDEO_V4.md).

Archived December 13 demonstration: [167.7-second video](https://www.youtube.com/watch?v=eScSngp7Yq8).

Archived evaluation (2026-12-11): [176.2-second narrated demonstration](https://www.youtube.com/watch?v=uHOWshWpifg). It separates measured integration, held-out blink results and synthetic policy behavior.

## System and evidence overview

The image below records the original submitted architecture. The current [QNX-local extension diagram](qnx_policy/README.md#execution-boundary) adds a target policy service and native message channel. Host profile training and visualization remain separate.

![Project overview showing measured QNX telemetry, host Python processing, synthetic inputs and a separate host calibration experiment](docs/project-overview.png)

[Vector diagram](docs/project-overview.svg) · [Diagram source](docs/render_overview.py)

| Part | Execution and input | What it establishes |
|---|---|---|
| QNX perception | C++ / ncnn in QNX 8.0 x86_64, QEMU TCG; 52 recorded public-video frames | Measured face boxes, 98 landmarks, EAR and motion telemetry; offline integration |
| Host profile | Python; 14 synthetic days / 28 trips, seeded with measured open-eye EAR | Recovery of injected personal patterns; profile files remain on the host |
| QNX policy + Python reference | Local FIFO adapter and native IPC; retained or synthetic vectors | Target decision execution with exact state/action parity; simulated tool requests |
| Host visualization/report | Retained JSONL and synthetic replay | EAR-trend quality display and fixed-template reports |
| Host RGB experiments | Full-frame calibration clips, eye crops, appearance classifiers and tracking | Negative blink-count evidence; this experimental chain has not been deployed to QNX |

Solid teal arrows carry measured telemetry; dashed amber arrows carry synthetic inputs. The new RGB holdout remains unused. Real-driver fatigue prediction, causal intervention benefit and real-hardware performance remain unvalidated. The December 13 video and submitted story include the RGB/tracking negative results and current EAR-trend presentation. The earlier December 11 video remains archived.

## RGB continuous-video study status — 2026-12-13

**Blink-count optimization is stopped. A calibration-only IoU-tracking experiment failed its declared stop gate, so this work does not claim reliable blink detection. The independent test material remains unacquired and unviewed.**

The [full study and review handoff](evaluation/RGB_SEQUENCE.md) connects host-side RFB-320, PFLD-98, full-resolution eye crops, appearance classification and causal blink events. Calibration covers 38 RGB clips, including 7 clear-glasses clips, with 13,452 frames and 153 valid complete target blinks. All 288 initial candidates fail the declared precision requirements. The fallback yields TP48/FP177/FN105, precision 21.33%, recall 31.37%, F1 25.40%. Two controlled corner-smoothing variants reduce F1 to 23.65% and 22.74%. These are calibration results only.

The [published artifacts](evaluation/results/rgb_sequence) preserve the initial failed run. Their `frozen.json` is a **superseded initial snapshot**, whose source hashes no longer match this review checkpoint. It is not a final freeze or authorization to start independent testing. Final parameter selection is not pursued. No reliability improvement is established. This host-only experiment has not been deployed to QNX. The December 13 video and submitted story include these negative results.

**IoU tracking experiment (calibration only, negative).** A last attempt before stopping replaced largest-face selection with IoU-continuity tracking over up to three detected faces. The new localizer reproduces the original largest-face boxes and landmarks on all 13,452 frames, so differences are attributable to tracking, not to a changed detector. Tracking cut CNN false positives from 177 to 146 but lost five true positives; pooled precision stayed essentially flat (21.33%→22.75%) and F1 slipped (25.40%→25.15%), while relative-EAR precision remained near 7%. Target-face coverage fell from 76.05% to 65.62% of 13,255 target-visible frames, because continuity follows a face that diverges from the publisher-derived dominant track. Unlike the single-subject 2026-12-11 Eyeblink8 comparison (relative precision 68.75%), this multi-person RGB corpus is where blink counting fails. Both tracked CNN and relative-EAR precision stay far below the 50% gate, so blink counting is not promoted. The prototype keeps the largest-face policy; the tracker is calibration-only evidence. The prototype now presents eye state as an EAR trend with an explicit quality/unknown flag rather than a blink count (see [`evaluation/PRESENTATION.md`](evaluation/PRESENTATION.md)). Full report: `evaluation/TRACKING.md`.

## Eye appearance follow-up — 2026-12-13

The [appearance study](evaluation/APPEARANCE.md) adds **infrared glasses and official light-quality groups (MRL)** plus **RGB natural-pose eye patches (RT-BENE, no glasses)**. It compares pixels, HOG and an official small CNN instead of scanning more EAR cutoffs. All learning/selection uses calibration subjects only; new holdout subjects are MRL 21–37 and RT-BENE 8–16. Primary/code freeze [fbf5f18](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/fbf5f18) precedes test acquisition. A documented reference-CNN class-order correction follows upstream demo code and is pushed as [f21c432](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/f21c432) before any test image is decoded. Learned weights are unchanged by that correction.

**4,720 new held-out eye patches; image-level closed-eye metrics:**

| Domain | Frozen primary pixels P / R / F1 | HOG reference P / R / F1 | Official CNN P / R / F1 |
|---|---|---|---|
| MRL infrared | 75.04 / 71.24 / 73.09% | 69.49 / 70.43 / 69.95% | Excluded: MRL pretraining |
| RT-BENE RGB, no glasses | 72.90 / 61.03 / 66.44% | 62.97 / 78.25 / 69.78% | 86.78 / 47.26 / 61.20% |

HOG improves RGB recall with **294 false positives versus 145** for pixels. MRL glasses primary recall is only **65.89%**. The CNN misses all 42 closed patches for one RGB subject. No option establishes reliable generalized eye closure, and no model is switched or retuned using these test results. **Supplied crops bypass localization: these scores are not blink-event accuracy and cannot be compared to the earlier 45.56% event F1.** RGB glasses and angle-binned pose robustness remain unvalidated. Both corpora appear in training; this is a within-corpus subject-disjoint holdout, not zero-shot cross-dataset validation.

43 checks pass. This experiment runs on host Python only; QNX perception and Agent behavior are unchanged. Original crops/annotations and trained weights stay local: MRL redistribution terms remain unresolved; RT-BENE is CC BY-NC-SA 4.0; the reference CNN is Apache-2.0. Repository MIT applies to our code. Sources, caveats, freeze audit, exact commands and [full tables](evaluation/results/appearance/TABLES.md) are recorded in the report. The December 13 video summarizes the later full-frame RGB/tracking failure. Image-level results remain documented here and in the appearance report.

## Blink recall follow-up — 2026-12-12

The [new recall study](evaluation/RECALL.md) tunes **only on calibration
videos 2+3**, then freezes/pushes parameters and code as
[54863b3](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/54863b3)
before extracting/inferencing untouched videos **9+10+11**. Old test videos
4+8 are not reused for tuning or called a new holdout. This is a same-dataset,
video-disjoint split; subject identities were not established.

| Policy on NEW holdout | TP / FP / FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| Raw fixed 0.291 | 26 / 219 / 55 | 10.61% | 32.10% | 15.95% |
| Prior fitted absolute | 31 / 102 / 50 | 23.31% | 38.27% | 28.97% |
| Prior relative 0.890 | 53 / 157 / 28 | 25.24% | 65.43% | 36.43% |
| New temporal event channel | 59 / 119 / 22 | 33.15% | 72.84% | 45.56% |

**Improvement is limited:** the calibration precision floor did not transfer;
test precision is only 33.15%. Video 11 alone has TP10/FP59/FN16. The new
method is experimental and does not establish reliable generalization.

The new holdout contains 10800 input frames; 81 complete annotated blinks
are evaluated after the common 10-second prefix. These are native Windows ncnn scalar/SSE2,
single-thread blink-event metrics, with the same truth/matching rule (IoU
>=0.1) for all policies. They are not fatigue-accuracy or QNX full-run claims.

The new host postprocessor recognizes a causal short EAR dip and recovery
against a prior 1-second median: dip ratio 0.96, recovery 0.97, duration
0.08–1.0 seconds. A confirmed event increments blink_count. The stricter
**eye_state channel stays unchanged** at the earlier 0.890 startup-baseline
rule, so severe-closure detection is not newly solved. Candidate states are
not physical eyelid-closure labels. Source sampling, shallow landmark
responses, drift, head motion and startup warmup remain limitations.

~~~sh
python agent/adaptive_ear.py --events events.jsonl --parameters evaluation/results/recall/parameters.json --output out/blink-events.jsonl
python agent/dms_agent.py --events out/blink-events.jsonl --output-dir out/agent
~~~

Calibration diagnosis, the failed 600-candidate threshold-only experiment,
the 432-candidate temporal grid, per-video results, source/code hashes and
reproduction commands are retained. Thirty-five regression checks passed;
100 narrow synthetic normal-blink phase trials through the new detector
and unchanged Agent produced no alerts. These are not real-driver
false-positive-rate estimates.

## Calibration/test separation — 2026-12-11

The [calibration follow-up](evaluation/CALIBRATION.md) separates Eyeblink8
videos 2+3 for calibration from videos 4+8 for held-out testing. Previously
inspected video 1 is development-only. The split is by video, with no
verified subject-disjointness. Parameters and code were frozen and pushed
as [ec15aff](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/ec15aff)
before held-out media were extracted or inferred.

On the two held-out sessions (7181 frames, 31 annotated complete blinks
after the common prefix), the results were:

| Policy | TP / FP / FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| Original raw EAR, fixed 0.291 | 23 / 335 / 8 | 6.42% | 74.19% | 11.83% |
| Calibration-fitted absolute 0.264 + filter | 19 / 39 / 12 | 32.76% | 61.29% | 42.70% |
| Calibration-fitted relative 0.890 + filter | 11 / 5 / 20 | 68.75% | 35.48% | 46.81% |

Precision improved, but the relative policy missed 20/31 blinks, including
15/19 in video 4. **Threshold transfer is not fully solved.** These are
pooled blink-event metrics on native Windows host inference, using
one-to-one IoU >=0.1. They do not measure fatigue accuracy. The absolute
comparator uses the same filter; the raw-to-relative comparison combines
filtering and normalization.

The experimental host postprocessor uses a causal 80 ms median, a P90
baseline from the first 10 seconds, then a frozen threshold of
`0.890 * session_baseline`. Only calibration labels selected this ratio.
Every compared policy excludes the same prefix. Warmup produces unknown
states and cannot provide eye-closure warnings. Mostly open eyes at startup
are an assumption; pose/light drift and model error remain limitations.
QNX C++ inference is unchanged; the new classifier runs on the host.
The EAR prefix plus the Agent's rate window require roughly 40 seconds
before a full blink-rate feature is available.

~~~sh
python agent/ear_calibration.py --events events.jsonl --parameters evaluation/results/calibrated/ear_parameters.json --output out/calibrated-events.jsonl
python agent/dms_agent.py --events out/calibrated-events.jsonl --output-dir out/agent
python agent/make_policy_demo.py --output-dir out/policy_demo
~~~

The new 60-second policy fixture is **entirely synthetic** and uses the
current 30-second blink window. Its scripted preventive timing and tool
calls exercise the state machine; they do not measure fatigue prediction
or intervention efficacy. Actual held-out results, fitted absolute-threshold
comparison, failed intermediate calibration and reproduction commands are
retained in the linked report and `evaluation/results/calibrated`.

## Earlier evaluation — 2026-12-11

The new [scenario and independent evaluation](evaluation/README.md) found
two material limitations. A four-second no-blink interval could trigger
the original personal policy. The default now requires 30 seconds of
valid blink-rate observation. In 100 synthetic regular-blink phase trials,
the old policy alerted in 100 cases and the revised one in zero cases.
These counts characterize the scripted stress cases.

With the original EAR threshold frozen at 0.291, an independent Eyeblink8
60-second capture slice produced 65 complete predicted blinks against
four annotated intervals: three matches, 62 false positives and one missed
event (precision 4.62%, recall 75.00%, F1 8.70%). The full independent run
used the native Windows host; the first 16 frames were checked on QNX,
with matching eye states and maximum absolute EAR difference 0.000001.

The 52-frame demo is shorter than the new observation window and produces
no preventive alert under the current default. Its two sustained-closure
warnings remain. The earlier 2.20-second lead is retained as a legacy
four-second-window replay, reproducible with --blink-window-s 4.
The [current transcript](agent/demo_transcript.txt) and
[historical transcript](agent/demo_transcript_legacy.txt) identify the change.
The fixed threshold failed to generalize; fatigue-prediction accuracy
remains unmeasured.

## QEMU validation

- The single-image test printed all 98 points. Both eye contours fell
  inside the detected box [98.67, 35.70, 216.29, 201.34].
- The clip contained 52 samples at 5 fps, with valid EAR on all frames. The
  default threshold (0.215094) classified every frame as open.
- With the visually calibrated threshold of 0.291, the pipeline recorded
  two complete sampled blinks and six closed samples (1.20 s, 11.54%).
  The first frame is already in a closure transition, so that segment
  contributes to closure duration without incrementing blink_count.
- The calibrated run averaged 1,506.376 ms/frame for RFB and 4,528.806
  ms/face frame for PFLD on QNX 8.0 x86_64 under Windows QEMU 11.0.3 TCG
  software emulation and the ncnn scalar configuration (single thread,
  SSE2 baseline). These times characterize this emulated offline run.
- The 5 fps interval is 200 ms. Short blinks can fall between samples.
  The per-clip calibration uses the same clip as the result, so the
  demo does not estimate detection accuracy on new inputs.

### Reproduction check on 2026-12-10

A fresh public clone and a new ncnn source/build directory successfully
built the static archive and all four target programs with the installed
QNX SDP. The new landmark test returned 0 in the existing Quick Start
guest. The new pipeline also returned 0, and all 52 JSON objects matched
the recorded fixture. The Python host replay ran with site-packages
disabled and reproduced the checked-in profile. This check reused the
installed SDP, official guest disk, and the downloaded model/input assets.

</details>
