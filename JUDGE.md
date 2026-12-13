# Guardian Agent — judge's guide

**What it is:** Guardian Agent is an offline driver-monitoring prototype connecting measured visual telemetry with an explicit personalized risk policy and simulated interventions.
**Who it is for:** It is for automotive developers evaluating lightweight perception and inspectable policy behavior on QNX, with reproducible evidence and visible failure cases.
**What runs on QNX 8.0:** C++/ncnn RFB-320 and PFLD-98 perception, a local FIFO publisher adapter, native message passing, and the C++ risk/window/state-machine service with slog2 run inside the x86_64 guest; Python trains the synthetic profile and remains the host reference/reporting implementation.

[174.3-second public video](https://www.youtube.com/watch?v=jfrmxxP6Zj0) · [Submitted Devpost project](https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0) · [Toolchain codelab](docs/CODELAB.md)

## Claim → evidence

| Claim, with its scope | Specific repository evidence |
|---|---|
| Existing ncnn QNX support was adapted to x86_64; upstream source was not patched | [Toolchain](toolchains/x86_64-qnx.toolchain.cmake), [codelab](docs/CODELAB.md), [build record](README.md#build--run) |
| Original 52-frame perception returns 0 in QNX; same-clip setting is integration evidence | [Actual guest perception/FIFO transcript](qnx_policy/review-evidence/guest-perception-fifo.txt), [measured JSONL](agent/demo_events.jsonl), [perception C++](test/dms_pipeline.cpp) |
| Perception output reaches a QNX-local policy through an adapter and native messages | [Publisher](qnx_policy/publisher.cpp), [protocol/MsgSend](qnx_policy/ipc.hpp), [MsgReceive/MsgReply service](qnx_policy/service.cpp), [FIFO comparison](qnx_policy/review-evidence/comparison.fifo.json) |
| Policy matches the unchanged Python reference on 9 retained/synthetic cases, 3,052 frames per execution path | [Direct QNX comparison](qnx_policy/review-evidence/comparison.qnx.json), [IPC comparison](qnx_policy/review-evidence/comparison.ipc.json), [input manifest](qnx_policy/review-evidence/cases.json), [oracle](qnx_policy/verify.py), [C++ policy](qnx_policy/policy.hpp) |
| 25 protocol/lifecycle assertions passed in the guest; count includes setup assertions | [Raw PASS/fault transcript](qnx_policy/review-evidence/guest-ipc.txt), [test source](qnx_policy/fault_test.cpp), [review](qnx_policy/REVIEW.md) |
| SCHED_FIFO assigned priority 11 was configured on the policy thread and slog2 records retrieved | [Actual diagnostics](qnx_policy/review-evidence/guest-ipc.txt), [service log](qnx_policy/review-evidence/service.log), [implementation](qnx_policy/service.cpp) |
| Reviewed extension passed 95 host tests and preserves original perception/reference files | [Review/environment](qnx_policy/REVIEW.md), [audit with 182 protected-file result/hashes](qnx_policy/review-evidence/audit.json) |
| Original frozen EAR failed on independent material: TP3/FP62/FN1, P4.62%, R75%, F1 8.70% | [Independent result](evaluation/results/independent_summary.json), [report](evaluation/README.md) |
| Later independent validation still missed events/raised false positives: relative EAR P68.75% / R35.48%; temporal channel P33.15% / R72.84% | [Calibration-separated test](evaluation/results/calibrated/test_summary.json), [later new-video test](evaluation/results/recall/test_summary.json), [calibration report](evaluation/CALIBRATION.md), [recall report](evaluation/RECALL.md) |
| RGB tracking failed its calibration stop gate; it is not an independent test or accuracy improvement | [Tracking analysis](evaluation/results/tracking/analysis.json), [report](evaluation/TRACKING.md): CNN P21.33%→22.75%, R31.37%→28.10%, F1 25.40%→25.15% |
| Profile recovers deliberately injected synthetic effects with a measured EAR seed | [Profile/provenance](agent/driver_profile.json), [generator/learner](agent/driver_profile.py), [measured source](agent/demo_events.jsonl) |
| Target executes a clearly synthetic intervention fixture; tools/reply are simulated | [Actual target results](qnx_policy/review-evidence/synthetic300.ipc.jsonl), [synthetic input](demo/evidence-v3/policy/policy_demo_events.jsonl), [reference transcript](demo/evidence-v3/policy/policy_demo_transcript.txt) |
| Current public demonstration and saved submission are documented | [Video scope/source](demo/VIDEO_V4.md), [publication receipt](demo/evidence-v4/publication.json), [submission history](docs/SUBMISSION.md) |

Parity is a software-behavior check, not fatigue accuracy, model generalization, a real-driver warning lead, or a hardware benchmark.

## Honest limits

- Detection accuracy did not improve through the QNX policy/IPC adaptation. Reliable generalized blink counting and real-world fatigue prediction remain unvalidated. The RGB failure is retained; counting optimization stopped.
- Perception accumulates a recorded sequence and emits its batch afterward. FIFO/native IPC does not make it online camera-to-warning processing. At 5 fps, short blinks can fall between samples.
- Original two sampled blinks / 11.54% closed samples use a threshold calibrated on the same clip. They do not estimate independent accuracy. Its original default threshold detected no blinks.
- Glasses, pose/light drift, crop/localization errors, shallow landmark responses and wrong-person selection remain unresolved. Tracking reduced target-face coverage from 76.05% to 65.62%. Quality indicates availability, not correctness, and adds no new policy gating.
- Supplied-eye-patch scores bypass localization and cannot be compared directly to blink-event scores. CNN pretraining overlaps MRL, so its MRL test is excluded. Video-disjoint Eyeblink8 splits do not establish subject-disjointness; both appearance corpora occur in training, so those tests are not zero-shot cross-dataset validation.
- Host postprocessing assumes mostly open eyes in its 10-second baseline prefix and cannot warn from eye closure during it. The 30-second valid blink-rate window can extend feature availability to roughly 40 seconds with prefix calibration. Source-time gaps/missing observations matter.
- The old four-second-window, 2.20-second preventive lead is historical. The original measured clip produces no preventive warning under the current 30-second default. The 100 synthetic phase trials are not real-driver false-alarm rates.
- Head movement is face-box center displacement, including detector jitter/image motion; it is not validated head pose or a fatigue measurement.
- Profile training and deterministic template reports remain host-side. Imported history is synthetic; generator and learner share a linear structure. QNX-local profile learning/persistence and an unconditional "profile never leaves the vehicle" claim are not implemented.
- All inputs/context/reply and tool effects in the 60-second policy fixture are scripted/simulated. Reopening in a fixed replay does not prove intervention efficacy; its timings do not measure real fatigue prediction. No LLM is used.
- Target timing is **QNX 8.0 x86_64 / QEMU 11.0.3 TCG software emulation / existing scalar-SSE2, single-thread ncnn perception**. It is not physical-hardware speed, online throughput, WCET or a deadline guarantee. Effective FIFO priority can inherit from message clients.
- The new 32-clip independent RGB holdout remains unused. Examined tests are not reopened for tuning. Initial/superseded calibration snapshots and reported failures remain retained.
- Review is author-led, not independent safety certification. Production security, real-time safety, equivalence for every input and exactly-once side effects across failures are not established. Failed/uncertain transactions require a new session.
- Autonomous supervision, `/dev/dms`, live per-frame publication, local profile learning and hardware latency measurement remain future work. Derived log metadata still requires deployment-specific retention/access policies.
- Code is MIT; SDK/model/data rights remain separate. Original models/datasets/videos are not bundled. MRL redistribution terms remain unresolved, RT-BENE is CC BY-NC-SA 4.0, and other upstream terms are in the reports. Personal equipment/accounts and public/synthetic inputs are used, with no employer materials.

## How to verify — shortest path

**Read-only, no SDK/model/data download:** open the two parity summaries and raw guest transcript above, then inspect [the audit](qnx_policy/review-evidence/audit.json). To locally check retained derived records with Python's standard library, from repository root:

```sh
python qnx_policy/verify.py --out qnx_policy/review-evidence --compare --suffix .qnx
python qnx_policy/verify.py --out qnx_policy/review-evidence --compare --suffix .ipc
```

Expected: nine cases / 3,052 frames per path, every `states_actions_exact` true, maximum error approximately `7.1e-15`. These commands read retained records and rewrite only comparison summaries; they perform no inference/tuning and require no independent media.

**Execute native policy:** follow [QNX build/deploy steps](qnx_policy/README.md#build-and-reproduce). Scripts require an installed QNX SDP, guest and local credentials. Check direct-QNX parity before IPC. Optional `--perception` requires the original licensed assets already deployed in the guest. For ncnn and allocator/lifetime pitfalls, use [CODELAB.md](docs/CODELAB.md).

**Version identity:** current 174.3-second video corresponds to the extension merged as `0c86f2f`, documented at `cc58520`. Tag [`submitted-20261213`](https://github.com/Alpha0070000/qnx-dms-ncnn/tree/submitted-20261213) freezes earlier snapshot `54f6cfe` and its [167.7-second archived video](https://www.youtube.com/watch?v=eScSngp7Yq8), not the newer native-policy video.
