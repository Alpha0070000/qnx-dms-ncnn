# Updated submission demonstration

The narrated video separates three kinds of evidence:

- Original, measured 52-frame QNX perception on public Pexels footage.
- Calibration/test-separated blink results from native host inference.
- A **fully synthetic** 60-second policy fixture with simulated tools and reply.

The original 2.20-second preventive lead is historical and is not presented
as a current measured result. The synthetic fixture's timing demonstrates
state-machine behavior only. Reopening in a fixed replay is not evidence
of an intervention's causal effect.

## Reproduce

On Windows, install Pillow and FFmpeg and enable Microsoft Zira Desktop.
The original BGR frames are optional and are not distributed here.

```sh
python -m pip install pillow
python agent/make_policy_demo.py --output-dir out/policy_demo
python demo/render_demo.py --output-dir out/video --raw-bgr /path/to/original-52-frame-320x240.bgr
# Omit --raw-bgr to render telemetry without source image frames.
```

The renderer reads the retained summaries and synthetic fixture in
`evaluation/results/calibrated`. It does not fit parameters or read test
labels. Microsoft Zira supplies offline synthetic English narration.
Output includes the MP4, narration text, scene previews and actual segment
durations. Rendering stops if the video would exceed 180 seconds.

Original video attribution: Andy Barbour / [Pexels 5336774](https://www.pexels.com/video/5336774/),
[Pexels license](https://www.pexels.com/license/).
Held-out metrics use [Eyeblink8](https://www.blinkingmatters.com/research),
GPL3 as stated by its publisher; source videos/tags are not bundled and
their source image frames are not used in this presentation.

The source for the updated Devpost narrative is `devpost-story.md`.
Publication URL and saved-draft status are recorded after upload.

## Publication

[Public narrated video](https://www.youtube.com/watch?v=uHOWshWpifg), 176.2 seconds, 1280x720 H.264/AAC. YouTube completed checks without reporting issues. The Devpost story and public video URL were saved successfully after resolving a stale draft version and manual browser verification. The draft shows **4/5 steps done**, with no error banner. Final hackathon submission has not been performed.
