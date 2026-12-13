# Updated submission demonstration

[Public English video](https://www.youtube.com/watch?v=eScSngp7Yq8), updated December 13, 2026, **167.7 seconds**, 1280x720 H.264/AAC. YouTube reports Public, playable, private=false and unlisted=false. Devpost embeds this video and its saved story matches `devpost-story.md`.

The video shows fresh QNX guest SSH output and measured overlays from the original 52-frame public calibration clip, current host EAR-trend and quality flags, the latest negative RGB/tracking calibration results, and a separately labeled synthetic profile/policy replay. Runtime output is typeset verbatim and condensed. Native guest graphical capture was unavailable. Source playback is slowed for readability.

The original 2.20-second preventive lead is historical. Every policy event, context, driver reply and tool effect in the separate 60-second fixture is synthetic or simulated. Reopening in a fixed replay does not establish intervention efficacy. Reliable blink counting, real-world fatigue prediction and physical-device performance remain unvalidated.

## Reproduce

Install Pillow and FFmpeg on Windows and enable Microsoft Zira Desktop for offline synthetic English narration. Obtain the original 52-frame 320x240 raw BGR calibration clip under its source license. Model weights and video files are not bundled.

```powershell
python demo/render_demo_v3.py --evidence-dir demo/evidence-v3 --output-dir out/video-v3 --raw-bgr /path/to/original-52-frame-320x240.bgr
```

[Video evidence, scope and reproduction details](VIDEO_V3.md) include the actual guest transcript, exact events, source hashes, narration and chapters. The renderer reads retained derived calibration results and the synthetic fixture. It does not fit parameters or access independent source images/labels. No algorithm, model, threshold or protocol was changed for this update.

Original footage: Andy Barbour / [Pexels 5336774](https://www.pexels.com/video/5336774/), [Pexels license](https://www.pexels.com/license/). MPEblink source images and eye crops do not appear in the video. Third-party asset terms remain separate from the project-code MIT license.

## Publication and submission

**Final hackathon submission succeeded on December 13, 2026.** The original confirmation was observed at 21:34:07 Beijing time (13:34:07 UTC). After the video/story update, finalization again showed SUBMITTED, 5/5 steps done and Project submitted! at 23:53:02 Beijing time (15:53:02 UTC). Submission 1335526 remains entered in QNX Global Hackathon, Automotive & Mobility.

[Submitted project](https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0) · [Submission record](../docs/SUBMISSION.md) · [Publication receipt](evidence-v3/publication.json) · [System overview](../docs/project-overview.png)

The [current submitted story source](devpost-story.md) was read back and compared in full after saving. The original submission receipt is retained as a historical record. The [archived December 11 video](https://www.youtube.com/watch?v=uHOWshWpifg) is 176.2 seconds and predates the RGB/tracking failure and current presentation. Its renderer remains in `render_demo.py` for historical reproduction.
