### Inspiration

Drivers have different blink baselines and driving histories. Guardian Agent explores how a personal profile and trip context can support earlier monitoring decisions while keeping safety-related logic explicit. The goal is personalized fatigue risk; this version establishes integration and policy mechanisms, not validated real-world fatigue prediction.

### What it does

**Measured perception on QNX 8.0 x86_64.** RFB-320 face detection, PFLD WFLW-98 landmarks and EAR run with ncnn in the QEMU guest and emit JSONL. The original 52-frame, 5-fps clip produced two sampled blinks after same-clip threshold calibration. Four QNX test programs exit cleanly (code 0) after fixing a qcc/g++ macro mismatch in ncnn's inline allocator. This is an offline recorded-sequence pipeline, not demonstrated online throughput.

**A reproducible personalized agent on the host.** Python learns a profile from 14 synthetic days and 28 trips, seed 487. Injected versus recovered effects are 150 vs 149.84 min daytime/cool/highway onset; 60 vs 59.64 min night advance; 12 vs 12.84 min hot-cabin advance; 55 vs 55.92 min city delay. The measured original EAR seed is 0.308301. Generator and learner share a linear structure, so this is mechanism validation. Profiles remain local to the host; vehicle-resident personalization is an architecture goal, not an implemented vehicle deployment.

**An explicit intervention policy.** Risk is R=100(0.55C+0.25B+0.15E+0.05M): context exposure C, personal blink-rate deviation B, closure-share trend E and head-motion decline M. The preventive gate uses C+B and threshold 65; the sustained-closure gate is 0.4s. A review found that the original 4s blink window could turn a normal no-blink interval into an alert. The default now requires 30s of valid observation. In 100 synthetic normal-blink phase trials, old/new nuisance-alert counts were 100/0; this is not a real-driver false-alarm rate. The original clip is shorter than the 30 s observation window, so it intentionally produces no preventive alert under the default. The old 2.20 s lead came from the legacy four-second-window replay and is historical only.

**A separately labeled synthetic closed-loop demonstration.** A new 60s scripted fixture supplies rapid 30/min blinks and a synthetic high-risk night/highway/27C/100-minute context. At 30.0s it calls voice_reminder, rest_stop_lookup (simulated 8.4km) and cabin_precool (simulated 25C). The driver reply at 30.8s defers escalation, worsening closure restores a strong warning at 31.4s, and later reopening produces downgrades. The first closure gate is at 31.2s. All these timings are synthetic policy checks, not measured fatigue prediction. Reopening in a fixed replay does not establish intervention efficacy. Reports use deterministic templates; no LLM is used.

### How we built it

- Adapted ncnn's existing aarch64 QNX toolchain to the QNX 8.0 x86_64 Quick Start image (scalar/SSE2, single-thread) with zero upstream source changes; we describe this as adaptation.
- C++ perception uses publicly sourced RFB-320 and PFLD weights, documented WFLW eye indices and upstream detector decoding/NMS. The host agent uses Python. QEMU/SSH exchanges recorded BGR input and JSONL output.
- The new EAR repair is a host-side postprocessor; QNX C++ perception remains unchanged. A fixed causal 80ms median filters EAR, then a label-free 10s prefix establishes a P90 baseline. Threshold is baseline x 0.890, frozen for the session. Warmup outputs unknown states and is excluded from every compared policy's score. It cannot provide eye-closure warnings during warmup and assumes mostly open eyes initially.
- We preregistered videos 2+3 for calibration and 4+8 for holdout, first 120s each. Already-inspected video 1 became development-only. Only calibration labels selected the ratio and absolute comparator 0.264. A filter amendment followed poor calibration-only results; initial artifacts remain. Selected parameters and scoring code were committed and pushed as ec15aff before any held-out decoding/inference. No test-label tuning followed.

### Independent results and challenges

The first frozen independent test on Eyeblink8 video 1 failed: 65 predicted complete blinks versus 4 annotated intervals, TP 3 / FP 62 / FN 1, precision 4.62%, recall 75%, F1 8.70%. We retained that failure and changed the evaluation design.

On the NEW held-out videos 4+8, with the same prefix excluded for all policies:

- Original raw-EAR threshold 0.291: TP 23, FP 335, FN 8; pooled precision 6.42%, recall 74.19%, F1 11.83%.
- Calibration-fitted absolute threshold + the same median filter: TP 19, FP 39, FN 12; pooled precision 32.76%, recall 61.29%, F1 42.70%.
- Calibration-fitted relative threshold + median filter: TP 11, FP 5, FN 20; pooled precision 68.75%, recall 35.48%, F1 46.81%.

These are pooled blink-event metrics using one-to-one temporal IoU >=0.1, not the publisher's per-eye benchmark or >0.2 standard. Capture gaps and incomplete events are handled explicitly. The split is video-disjoint; we have not established subject-disjointness. Native-rate capture timestamps replace the old program's hardcoded 5-fps output timestamps. Full new inference ran on native Windows ncnn scalar/SSE2, one thread, not in QNX. The earlier 16-frame QNX TCG spot-check had matching eye states and maximum EAR difference 0.000001; it is not a full new QNX evaluation. All per-video results and failures are public in the repository. The raw-to-relative comparison combines normalization and filtering; the fitted absolute comparator uses the same filter to make that distinction visible.

**RGB multi-person calibration, and a stopped experiment (2026-12-13).** The Eyeblink8 results above used a single-subject capture. On 38 clips of a public research eyeblink corpus (13,452 frames, 153 valid blinks, 7 with clear glasses), a CNN eye classifier reached only 21.33% precision / 31.37% recall / 25.40% F1 as a blink-event detector on multi-person movie footage; the 7 glasses clips had lower precision than the other clips combined (19.35% vs 22.09%), though their recall (50.00%) and F1 (27.91%) rest on only 24 of the 153 valid blinks. An IoU-continuity tracking experiment cut false positives but did not lift precision past the 50% stop gate (tracked CNN 22.75% precision, 25.15% F1), so we stopped optimizing blink counting and report the negative result rather than the best-looking number. We now show eye state as an EAR trend with an explicit quality/unknown flag instead of a blink count. These are calibration figures; the independent test set was never decoded. The corpus is used for research calibration only; original media/labels are not redistributed.

**The exit-stage abort.** Correct inference was followed by an exit abort. Two issues were isolated: Mat lifetime exceeding net.clear(), and application/library compile macros selecting incompatible inline allocator branches; the GDB stack reached ncnn::fastFree. Matching compiler, generated headers and flags fixed it. The _exit(0) workaround was removed, four QNX entry points return 0, and the original 52 JSON objects remain equivalent.

**Emulation limits.** All QNX runs use QEMU TCG software emulation and a scalar build. Their variable timing does not measure real-device performance or online warning lead time.

### What is next

Remaining errors, pose/light drift, warmup assumptions and 5-fps undersampling prevent a claim that threshold transfer is fully solved. We need more subject-disjoint data, reliable closure features, longer real profile histories and labeled fatigue validation. The demo does not establish a real-world warning lead or causal intervention benefit. Hardware performance remains unmeasured.

This is an individual personal project using personal equipment/accounts and public or synthetic data; no employer code, documents or data are used. Project code is MIT with upstream attributions. Eyeblink8 is published at https://www.blinkingmatters.com/research under GPL3 as stated there; original videos and labels stay outside the repository. Original Pexels source is https://www.pexels.com/video/5336774/ (Andy Barbour, Pexels license). Narration is offline Microsoft Zira synthetic speech.

The updated English demonstration, prepared on December 13, 2026, is 167.7 seconds. It includes a fresh QNX guest replay of the original 52-frame calibration clip, selected verbatim SSH output with measured overlays, current host EAR-trend and quality presentation, the latest RGB/tracking negative results, and a separately labeled synthetic policy fixture. The fresh guest program returns 0 and its 52 JSON objects match the original fixture exactly. Guest output is condensed for readability; QEMU TCG/scalar timing does not establish online throughput. The earlier December 11 video is retained as an archived version.
