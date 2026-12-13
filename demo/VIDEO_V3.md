# Archived December 13 English demonstration

Superseded by the [December 14 reviewed native-policy update](VIDEO_V4.md). The video and receipt below remain historical records.

The December 13 update is **167.7 seconds**, 1280x720 H.264/AAC, with offline
Microsoft Zira Desktop English synthetic narration. The [updated video](https://www.youtube.com/watch?v=eScSngp7Yq8) is Public and playable.
The existing Devpost submission now embeds it and contains the matching story.
The finalization page still confirms SUBMITTED, 5/5 steps done and Project submitted!
The [publication receipt](evidence-v3/publication.json) records readback checks.
The earlier [December 11 video](https://www.youtube.com/watch?v=uHOWshWpifg) remains archived.

## What this version shows

1. QNX guest perception and the Python host policy, with measured and synthetic inputs labeled.
2. A fresh run of the existing QNX executable on the original 52-frame public calibration clip.
3. The unchanged host EAR-trend/quality presentation, plus retained calibration examples of ok, low and unknown signals.
4. A profile learned from 14 synthetic days / 28 trips, with a measured EAR seed.
5. The latest negative RGB tracking result, including the failed precision stop gate.
6. A separately labeled synthetic policy replay with simulated tools and driver reply.
7. Working integration, remaining limits and reproduction links.

The [chapter timings](evidence-v3/chapters.txt), [narration](evidence-v3/narration.txt)
and [file metadata/hash](evidence-v3/video_metadata.json) describe the published
file. The narration and visual content were shortened before final encoding
to stay below the submission's three-minute limit.

## Actual QNX execution evidence

The existing `submission-clean-20261210/dms_pipeline` executable was rerun in
QNX 8.0 x86_64 with the existing RFB-320/PFLD weights and original public clip.
The previously calibrated 0.291 threshold was passed unchanged. It returned 0
and produced 52 JSONL rows. The JSON objects match `agent/demo_events.jsonl`
exactly. The same-clip two sampled blinks remain an integration result;
this replay supplies no new independent accuracy result.

- [Verbatim SSH transcript](evidence-v3/qnx-fresh-transcript.txt)
- [Fresh QNX events](evidence-v3/qnx-fresh-events.jsonl)
- [Execution metadata and asset hashes](evidence-v3/qnx-fresh-metadata.json)

The video typesets selected verbatim output and shows source footage with
measured overlays. Native graphical capture did not provide a usable surface.
The runtime evidence is presented as a condensed guest SSH transcript.
The complete command and raw output are retained above. Source-time playback is
slowed for readability. There is no online-throughput claim.

All target timing in the raw log is **QEMU TCG software emulation with the
existing scalar/SSE2 ncnn build, one thread**. These values do not measure
physical-device performance. No performance improvement is claimed.

## Host presentation and negative results

EAR trends use the existing `eye_presentation.present` function. For this
legacy QNX clip, the trend falls back to raw EAR. Quality reflects signal
availability; it does not certify that an eye-state estimate is correct.
The [quality examples](evidence-v3/quality-examples.json) are derived from
already-published host calibration outputs and include source clip/frame IDs.
No new model inference is used to select or display them.

The negative-result scene reads the existing tracking analysis. CNN precision
changes from 21.33% to 22.75%, recall from 31.37% to 28.10%, and F1 from 25.40%
to 25.15%. Both tracked CNN and relative EAR fail the declared 50% precision
gate. Target-face coverage falls from 76.05% to 65.62%. These are calibration
results; the new independent 32-clip RGB holdout remains unused.

The [policy fixture and transcript](evidence-v3/policy) were regenerated using
the existing `agent/make_policy_demo.py`, without changing its logic. Every
perception event, context, reply and tool effect in that section is synthetic
or simulated. Reopening in this replay does not establish intervention efficacy.

## Reproduce the video

Install Pillow and FFmpeg on Windows and enable Microsoft Zira Desktop. Supply
the original 52-frame 320x240 raw BGR calibration clip obtained under its source
license. Model weights and video files are not distributed here.

```powershell
python demo/render_demo_v3.py --evidence-dir demo/evidence-v3 --output-dir out/video-v3 --raw-bgr /path/to/original-52-frame-320x240.bgr
```

The renderer validates the BGR file hash against the fresh guest run, checks
normal guest exit, and stops if narration/encoded video exceeds the duration
budget. It reads retained derived results and the explicit synthetic fixture.
It never reads independent source images or annotation files.

Video frames are from Andy Barbour / [Pexels 5336774](https://www.pexels.com/video/5336774/)
under the [Pexels license](https://www.pexels.com/license/). No MPEblink source
images or eye crops appear. MPEblink figures are derived calibration metrics
from the existing research experiment. Project code is MIT; third-party asset
terms remain separate. No algorithm, threshold, model or evaluation protocol
was changed to make this video.
