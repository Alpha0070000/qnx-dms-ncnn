# Reviewed QNX-local policy demonstration

[Public English video](https://www.youtube.com/watch?v=jfrmxxP6Zj0), December 14, 2026, **174.3 seconds**, 1280x720 H.264/AAC. Offline Microsoft Zira Desktop synthetic narration is disclosed. The player reports private=false, unlisted=false and playability=OK. Devpost saves and embeds the new video and remains SUBMITTED, 5/5. [Publication receipt](evidence-v4/publication.json).

The reviewed extension is merged into main as `0c86f2f`. Review fixes cover output/input aliasing, malformed EOF, Python arithmetic order, profile overflow and stale readiness logs. The [full review](../qnx_policy/REVIEW.md) retains 95 host regression tests, 9 parity cases / 3,052 frames per execution path, 25 target protocol/lifecycle assertions and raw guest evidence. Protected perception and Python reference files remain unchanged. No new independent data was accessed.

## Evidence boundaries

- Actual QNX 8.0 x86_64 execution under QEMU 11.0.3 TCG: original 52-frame perception executable → target-local FIFO adapter → native message passing → C++ policy service, normal exit 0. The original perception emits events after batch inference. No online-throughput or camera-to-warning latency is demonstrated.
- Guest evidence uses condensed verbatim SSH excerpts, not a GUI screen recording. Recorded-source playback is slowed for readability. Raw target timing is software emulation with the existing scalar/SSE2 single-thread ncnn build, not physical-device performance or a real-time guarantee.
- EAR visualization uses retained measured QNX rows. Quality examples are retained host calibration outputs with source clip/frame IDs. Signal availability does not establish classification accuracy, and no new quality-based policy gating was added.
- Synthetic profile training remains host Python: 14 days / 28 trips, seed 487, measured EAR seed. Frozen parameters are imported into QNX. Local profile learning/persistence and an unconditional vehicle-privacy claim are not implemented.
- The actual QNX service executes the separate 300-frame / 60-second fully synthetic policy fixture. All observations, context, driver reply and tool effects in that section are scripted or simulated. Replay recovery does not establish causal intervention benefit or real-driver warning lead.
- RGB/tracking calibration failure is unchanged: tracked CNN precision 22.75%, recall 28.10%, F1 25.15%. Counting optimization stopped; the new 32-clip independent RGB holdout remains unused. Reliable fatigue prediction is unvalidated. No LLM is used.

## Reproduce

Install Pillow/FFmpeg and enable Microsoft Zira Desktop on Windows. Obtain the original public calibration BGR under its source license:

```powershell
python demo/render_demo_v4.py --output-dir out/video-v4 --raw-bgr /path/to/original-52-frame-320x240.bgr
```

The renderer checks the original input hash and reads retained measured telemetry, reviewed target traces and derived calibration summaries. It performs no model inference or fitting and reads no independent source images/labels. It verifies quoted guest text and stops above the 180-second budget.

[Narration](evidence-v4/narration.txt) · [Chapters](evidence-v4/chapters.txt) · [Duration and SHA256](evidence-v4/video_metadata.json) · [Reviewed guest evidence](../qnx_policy/review-evidence).

Footage: Andy Barbour / [Pexels 5336774](https://www.pexels.com/video/5336774/), [Pexels license](https://www.pexels.com/license/). No MPEblink source images/crops or music appear. MIT covers project code; third-party assets retain their own terms. Personal project, personal equipment/accounts, public or synthetic inputs, no employer materials.

Archived videos remain available: [December 13](https://www.youtube.com/watch?v=eScSngp7Yq8) and [December 11](https://www.youtube.com/watch?v=uHOWshWpifg). Their publication receipts remain historical records.
