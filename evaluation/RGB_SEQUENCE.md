# Full-frame RGB blink sequence study — 2026-12-13

## Review checkpoint and current results

**CALIBRATION ONLY. Paused for external review at the user's request. Final selection and final parameter freeze are pending. No new independent test video, annotation, preview or inference has been acquired or inspected.** Only archive directory metadata was read for preregistration. This publication makes the current code and negative results reviewable; it does not advance the experiment.

Calibration comprises 38 official-train clips, 13,452 frames, 556.15625 source seconds and 153 valid complete target blinks. Seven clips have visually audited clear glasses, with 24 target blinks. Eyewear flags are Agent visual judgments without independent human verification. One malformed publisher interval is excluded uniformly under the documented calibration QA rule.

All 288 initial candidates fail the declared pooled and clear-glasses precision floors of 50%. The preregistered fallback selects highest pooled F1. Results below use temporal IoU >=0.1 and the target-face matching condition described later.

| Calibration policy | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Initial fallback, aligned CNN, raw corners | 48 | 177 | 105 | 21.33% | 31.37% | 25.40% |
| Same policy, no crop alignment | 42 | 192 | 111 | 17.95% | 27.45% | 21.71% |
| Same policy, HOG | 53 | 447 | 100 | 10.60% | 34.64% | 16.23% |
| Same policy, pixels | 47 | 568 | 106 | 7.64% | 30.72% | 12.24% |
| Previous temporal EAR, with its 10s warmup | 14 | 212 | 139 | 6.19% | 9.15% | 7.39% |
| Fixed EAR 0.291 | 42 | 537 | 111 | 7.25% | 27.45% | 11.48% |
| Controlled CNN corner EMA, tau 0.08s | 46 | 190 | 107 | 19.49% | 30.07% | 23.65% |
| Controlled CNN corner EMA, tau 0.16s | 44 | 190 | 109 | 18.80% | 28.76% | 22.74% |

The last two rows are the already-completed targeted calibration comparisons, retaining the initial fallback classifier, fusion and event thresholds. Both worsen results. They do not support this smoothing method as a remedy. The combined 290-candidate final selection has **not** been run. The machine-readable initial candidate grid, summary and per-frame events still describe the initial 288-candidate run; they do not incorporate these two targeted comparisons.

The initial fallback's clear-glasses subset has TP12/FP50/FN12, precision 19.35%, recall 50%. Of its 105 total misses, 35 have no matching target face, one has no geometry-valid eye pair despite a matching face, and 69 have a geometry-valid target eye pair. Of 13,255 target-visible frames, only 10,081 have selected-face IoU >=0.5 with that target. Largest-face selection without tracking can switch people in these multi-person movie clips. Geometry validity alone does not establish anatomically correct crops or isolate a classifier failure.

### Artifact interpretation and unfinished work

- `results/rgb_sequence/initial_failed_*` preserve the failed initial calibration selection.
- `calibration_candidates.json`, `calibration_summary.json` and `calibration_events/*.jsonl` are the corresponding initial-run artifacts.
- `frozen.json` is an **obsolete initial snapshot**, retained byte-for-byte for provenance. Current protocol/source hashes differ, so the existing `require_frozen` check rejects it. Do not interpret this filename or this publication as a completed final freeze.
- No new RGB classifier has been trained. The study evaluates the prior local pixel/HOG weights and the published Intel CNN.
- Existing 66 automated checks passed before this publication. A standalone 259-frame calibration-video CLI run completed, but full streaming/batch equivalence after the latest changes is still pending.
- Final combined selection, final freeze and fresh independent testing are pending. No test metrics exist for this study.
- New pipeline deployment on QNX, updated demo/Devpost, and final submission are pending. The current study runs on Windows CPU only.
- Raw media, original annotations, crops, executable/model binaries and learned weights remain local. Published JSONL contains derived predictions. The MIT code license does not change third-party asset restrictions.

The reproduction commands below describe the proposed full workflow. **Stop after calibration while this review pause is in effect.** The test commands are future steps requiring a new, valid final freeze and the user's instruction to resume.

Review should examine largest-face selection versus the evaluation target, camera cuts and tracking, crop quality under pose/reflections, the difference between static eye closure and blink intervals, and suitability of movie footage for a fixed-camera driver use case. The source provides no fatigue labels or globally verified actor identities. Neither reliable in-vehicle blink detection nor real-world fatigue prediction is established.

This experiment connects RFB-320 face detection, PFLD-98 predicted landmarks,
full-resolution eye crops, appearance classification and causal blink events.
It evaluates a **single-driver proxy**, selecting the largest detected face,
on a registered subset of continuous movie clips. It is host-only research;
QNX C++ perception, the existing Agent and the public dated demo are unchanged.
No new QNX latency or online fatigue-prediction claim is made.

## Source and independent-material boundary

[MPEblink v1](https://zenodo.org/records/7754768), by Zeng et al., accompanies
[Real-time Multi-person Eyeblink Detection in the Wild for Untrimmed Video,
CVPR 2023](https://openaccess.thecvf.com/content/CVPR2023/papers/Zeng_Real-Time_Multi-Person_Eyeblink_Detection_in_the_Wild_for_Untrimmed_Video_CVPR_2023_paper.pdf).
The official record permits **non-commercial research only**. Original clips,
annotations, preview sheets, crops and learned appearance weights stay local;
repository MIT does not relabel third-party data or weights. MPEblink2 is not used.

The paper describes RGB movie clips, semi-automated boxes/68 landmarks with
human box/track checks, and human-defined blink start/end frames. Section 5 says
movies do not cross official train/validation/test partitions. We use official
**train for calibration, test for new evaluation**, so movie-disjointness follows
the publisher's split. No globally unique actor identity mapping is verified;
this is not a claim of subject-disjointness or zero pretraining overlap. It is
not an in-vehicle or fatigue-labeled dataset.

Initial preregistration **b93c417**, metadata-inventory amendment **2a1adc8**,
full pipeline/coverage code **cc964dc**. The fixed base holdout is the first 32
numeric official-test IDs with compressed video member <=20 MiB. They were
registered before any calibration source image was decoded. All base clips,
including missing-face, opaque-glasses, no-glasses and hard-pose cases, remain
in results. This is a selected subset, not the official full MPEblink benchmark.

The original 31 calibration clips (first available numeric train IDs <=12 MiB)
contained no confirmed clear glasses and one opaque-sunglasses case. Training-
source first-frame eligibility previews expanded coverage; selected additions
are **6,166,170,175,180,196,199**, chosen for transparent lenses, frame styles,
view and lighting, without model scores. All original 31 stay in calibration.
Eyewear tags are **Agent visual source-only annotations**, not publisher tags or
independent human adjudication. Opaque sunglasses are separate from clear lenses.
Preview-only partial MP4s never enter inference; complete selected members must
pass ZIP CRC before evaluation.

Before any test acquisition or source-image inspection, commit/push the final
code, weights hashes, selected parameters and scoring manifest. After freezing,
inspect remaining official-test clips in numeric order, source first frame only,
and choose the first three clear-glasses dominant-face clips as a **supplementary
visibility-conditioned cohort**. All eligibility previews/exclusions are recorded;
no predicted outputs or blink performance may influence selection. Report base
and supplement separately. If the full eligible pool contains fewer than three,
report the shortfall. The resolver rejects skipped candidates. Eyewear/eligibility
flags are hashed before inference and cannot change at scoring.

## Acquisition and inference

The official ZIP is 21,636,349,225 bytes. Sparse HTTP ranges acquire its directory
and selected members. Each full member is checked against ZIP CRC32; local
SHA256 values and directory SHA256 are recorded. **The whole-archive publisher
MD5 is not verified** when only ranges are downloaded. TLS verification stays on.
Raw data never enters GitHub. The 200 calibration-only eligibility previews are
a coverage audit, not 200 evaluated videos.

The new `test/eye_localizer_host.cpp` reuses official anchor/decode/NMS and PFLD
preprocessing from existing headers, with original-frame coordinate output.
RFB inference input stays 320x240; landmark inference sees the original-resolution
face crop (longest box side x1.1, zero padding, BGR/255, 112x112). Face threshold
0.7 and NMS0.3 are unchanged. The largest predicted face is selected without any
publisher annotation. Windows stdin is binary; Mat/extractor lifetimes remain
scoped, and the process returns normally, without `_exit`.

WFLW zero-based eye corners **60/64 and 68/72** follow existing documented
[test/pfld_wflw98.h](../test/pfld_wflw98.h). The crop is centered at the two-corner
midpoint. Compare rotation-aligned versus image-horizontal crops, width 1.5 or
2.0 times corner span, height/width0.6 or1.0, mapped to32x32 BGR. Geometry requires
finite landmarks, eye span>=4 original pixels, center inside predicted face and
all crop corners within the frame. Invalid crops are unknown, never assumed
open; both eyes must be valid. Geometry validity is not proof of anatomical
localization accuracy. Reference68 eye-center consistency is diagnostic only
(standard iBUG inner/outer corner indices documented by
[OpenFace AlignDlib](https://github.com/cmusatyalab/openface/blob/master/openface/align_dlib.py));
the reference landmarks are semi-automated, not manual anatomical ground truth.

Fixed appearance weights: previous local grayscale-pixel and HOG logistic models
from [APPEARANCE.md](APPEARANCE.md), plus Apache-2.0 Intel OMZ eye CNN, correctly
using output0=closed. No new RGB closed-eye weights are trained: blink interval
membership includes closing/reopening and is **not** a fully-closed frame label.
This experiment selects crop/model/event policy on RGB calibration, not a new
fully-closed RGB classifier. All model sources and prior training overlap caveats
remain applicable.

## Calibration-only selection and causal events

288 candidates:8 crop settings x3 fixed classifiers x2 eye fusions(mean/min) x3
closed-probability thresholds(0.35/0.5/0.65) x2 minimum closure durations(0.04/0.08s).
Reopen cutoff=close cutoff-0.1; maximum complete blink1s. Require a known open
sample before a candidate and a known reopen to count it. Unknown localization,
invalid crops or capture gaps interrupt a candidate without fabricating a blink;
long closures are not counted as repeated short blinks. No EAR threshold sweep.

Select maximum per-video mean event F2 subject to pooled calibration precision
>=0.5 and clear-glasses calibration precision>=0.5. Ties: pooled recall, pooledF1,
fewerFP, enumeration order. If no candidate qualifies, use declared pooledF1
fallback and report failed constraints. Model/crop/threshold/state machine may
not change after new test inspection.

Frozen comparators: selected; selected without alignment; each appearance family
under the selected geometry/fusion/cutoff/duration; a naive unaligned square CNN
(width1.5, mean fusion, cutoff0.5,min0.04s); the prior frozen temporal-EAR method;
and historical raw-EAR0.291 with no warmup and the same complete-blink duration
gate. Duplicate configurations are disclosed. Both appearance and EAR share the
**same full-resolution localization**. The old temporal EAR needs10s startup;
report whole clips and the common post10s region so startup is not mistaken for
better recognition.

## End-to-end scoring

Native container frame rate, every frame, whole registered clips; timestamp=frame/fps,
not inference wall time. Frame counts and source geometry must match publisher
annotation length/dimensions. No ground-truth box, landmark, identity or blink
label enters production inference. JSONL records frame, source timestamp, EAR,
eye probabilities, eye_state, cumulative blink_count, blink_event, predicted
face_box and adjacent-center head_move in **original-frame pixels**.

For this single-driver proxy, the evaluation target is the publisher track with
maximum summed visible box area. GT is used only by the scorer. Every complete
target blink stays in the denominator, even if no face/eye is localized. Publisher
blink bounds are zero-based inclusive per the official converter; score as
[start/fps,(end+1)/fps). Boundary-truncated events are reported separately. Calibration QA found one reversed/out-of-range publisher interval in train180. No correction is guessed: negative starts, end<start or end>=decoded frame count are counted as invalid publisher intervals and uniformly excluded for every policy, with separate published counts. This rule is frozen before any test acquisition.
A hit requires temporal IoU>=0.1 (also report>=0.5) and median selected-face/target
box IoU>=0.5 during the predicted interval. Wrong-person predictions remainFP.
Maximum-cardinality one-to-one matching avoids duplicate true positives.

Report localization coverage, other-reference-person selections, geometry-valid
paired crops and missed-event buckets. A miss despite a geometry-valid crop is
**not proof that only the classifier failed**: eye alignment/pose and temporal
boundaries can still be wrong. These are event P/R/F1/F2, not fully-closed frame
accuracy, not official multi-person Blink-AP, and not directly comparable with
previous different-dataset or static-patch scores.

## Reproduce

Use host Python3.11 and `evaluation/requirements-appearance.txt`. Obtain the prior
local appearance assets by the calibration-only recipe in APPEARANCE.md. Use the
same ncnn source/build headers and compiler as its static archive, as in
[evaluation/README.md](README.md); no upstream source changes.

```powershell
# Variables name task-local source/build/asset directories; originals stay outside repo.
$rgbWork = 'C:/local-mpeblink'
$appearanceWork = 'C:/local-eye-study'
$ncnnSource = 'C:/local-ncnn-source'
$ncnnBuild = 'C:/local-ncnn-host-build'
g++ -std=c++11 -O2 -static -I "$ncnnBuild/src" -I "$ncnnSource/src" test/eye_localizer_host.cpp "$ncnnBuild/src/libncnn.a" -lpthread -o "$rgbWork/eye_localizer_host.exe"
python evaluation/fetch_mpeblink.py --work-dir $rgbWork --split calibration
python evaluation/audit_rgb_contacts.py --work-dir $rgbWork --split calibration
# Write calibration_eyewear_audit.json from source-only inspection; keep sheets local.
python evaluation/run_rgb_sequence.py --work-dir $rgbWork --appearance-dir $appearanceWork --localizer "$rgbWork/eye_localizer_host.exe" --models RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin --split calibration
python evaluation/run_rgb_sequence.py --work-dir $rgbWork --appearance-dir $appearanceWork --localizer "$rgbWork/eye_localizer_host.exe" --models RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin --split calibration --refine-corners-only
python -m unittest discover -s evaluation -p 'test_*.py'
python evaluation/score_rgb_sequence.py --work-dir $rgbWork --stage calibration
# Verify standalone CLI on a CALIBRATION video, then commit/push the final freeze.
python agent/run_eye_video.py --video "$rgbWork/source/train/6/video.mp4" --parameters evaluation/results/rgb_sequence/frozen.json --localizer "$rgbWork/eye_localizer_host.exe" --models RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin --appearance-dir $appearanceWork --output "$rgbWork/streaming-calibration.jsonl"
# ONLY after freeze: acquire fixed base; source-only supplementary eligibility audit.
python evaluation/fetch_mpeblink.py --work-dir $rgbWork --split test --base-only
python evaluation/preview_mpeblink_calibration.py --work-dir $rgbWork --split test --count 48
# Record an unbroken ordered eligibility prefix in test_supplement_eyewear_eligibility.json.
# Extend previews if needed until3 clear-glasses clips or full pool exhaustion.
python evaluation/fetch_mpeblink.py --work-dir $rgbWork --split test
python evaluation/audit_rgb_contacts.py --work-dir $rgbWork --split test
# Write test_eyewear_audit.json BEFORE model inference; flags then become immutable.
python evaluation/run_rgb_sequence.py --work-dir $rgbWork --appearance-dir $appearanceWork --localizer "$rgbWork/eye_localizer_host.exe" --models RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin --split test
python evaluation/score_rgb_sequence.py --work-dir $rgbWork --stage test
```

Eyewear audit JSON maps every video ID string to an object with `glasses` in
yes/no/opaque/unclear, source frame IDs, and visual-audit notes. Test is scored
once; no overwritten test bank/summary, no post-test model promotion. Recorded
hashes describe this exact run; independent rebuilds may have different executable
bits and require their own calibration/freeze manifest in a separate experiment.


## Calibration-only controlled crop-stability refinement

The first288 candidates failed both precision floors. Its declared F1 fallback
was CNN, aligned width1.5/aspect0.6, mean fusion, close cutoff0.5, minimum0.08s:
TP48/FP177/FN105 over153 valid complete reference blinks (P21.33%,R31.37%,F125.40%).
These are calibration figures, not new holdout results. Of its105 misses,35 had
no matching target face,1 had a face but no geometry-valid eye pair,69 had a
geometry-valid target eye pair. None of these buckets proves which component
alone caused the error. The initial failed grid/summary/manifest are preserved
as `initial_failed_*`.

Before any test image/source acquisition, add exactly two candidate refinements:
keep the selected CNN, mean fusion, probability cutoff0.5 and minimum0.08s fixed;
only smooth the four crop-corner coordinates with face-relative causal EMA
(time constant0.08 or0.16s). Alpha=1-exp(-dt/tau). Restore using the current
predicted box; reset on missing localization, >0.5s gaps or predicted-box
IoU<0.2. Raw EAR and other landmarks are unchanged. This tests a crop-jitter
hypothesis; it does not establish that jitter is the cause.

Unaligned variants and all three appearance families are cached only for
controlled comparisons. The final selector compares initial288 plus these2
aligned CNN candidates under the unchanged precision constraints/F1 fallback.
Raw-corner and both EMA alternatives under the final policy are all declared
before independent evaluation; a test-favored alternative is never promoted.
Original raw-array values and initial bank hashes are checked after appending
new feature banks. The held-out material remains unacquired during refinement.

To reproduce this step, run `run_rgb_sequence.py` with the same calibration
arguments plus `--refine-corners-only`, before the final calibration scoring.
This reuses predicted localization, not publisher landmarks, and preserves the
initial native logs/raw feature banks. The source-only eligibility audit and
all prior raw/model weights remain fixed.
