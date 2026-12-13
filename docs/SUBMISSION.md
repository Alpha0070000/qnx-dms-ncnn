# Final submission record

**Status — submitted.** Devpost displayed **Project submitted!** and listed QNX
Global Hackathon under **SUBMITTED TO**. The confirmation was observed on
December 13, 2026 at 21:34:07 Beijing time (13:34:07 UTC). This is the observation
time of the confirmation; no separate server processing timestamp was supplied.

| Item | Recorded value |
|---|---|
| Project | [Guardian Agent](https://devpost.com/software/guardian-agent-personalized-fatigue-prediction-on-qnx-8-0) |
| Hackathon | QNX Global Hackathon |
| Category | Automotive & Mobility |
| Submission ID | 1335526 |
| Submitted code baseline | [d92fea6](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/d92fea6) |
| Merged review | [PR #1](https://github.com/Alpha0070000/qnx-dms-ncnn/pull/1), head 29c66dd |
| Repository | Public, MIT project-code license, verified during final submission |
| Current video | [December 14 Public demonstration](https://www.youtube.com/watch?v=jfrmxxP6Zj0), 174.3 seconds |
| Current reviewed extension | Merge [0c86f2f](https://github.com/Alpha0070000/qnx-dms-ncnn/commit/0c86f2f) |
| Archived December 13 video | [Public demonstration](https://www.youtube.com/watch?v=eScSngp7Yq8), 167.7 seconds |
| Original submitted video | [Archived December 11 demonstration](https://www.youtube.com/watch?v=uHOWshWpifg), approximately 176.2 seconds |

![Devpost confirmation banner and QNX Global Hackathon submitted-to section](submission-confirmation.png)

The [machine-readable receipt](submission-receipt.json) records the observed
confirmation and verified baseline. Later documentation commits update the
repository beyond this submission baseline without changing the algorithms.

## Material alignment

The repository was found to be Private during the final check and was changed
to Public under the owner's existing authorization. GitHub API verification
then returned private=false and MIT. PR #1 was confirmed merged and the main
SHA matched the baseline above.

At the original submission, the saved Devpost story initially lacked the December 13 negative results.
The final story was synchronized with the reviewed repository text, followed
by a note dating the retained video. The [submitted story source](../demo/devpost-story.md)
has since been updated to match the new December 13 video. The technology explanation in Additional info also
distinguishes measured QNX telemetry, current host EAR-trend presentation and
the separate synthetic policy fixture.

The original submitted video was recorded on December 11. It shows measured QNX integration,
that earlier held-out blink evaluation, and a fully synthetic policy replay.
The December 13 RGB/tracking calibration failures and later presentation
changes are documented in the story and repository, and are absent from that
earlier recording. The video was checked using its visual content, published
player metadata and narration script; no new video or full audio transcription
was produced during the final check.

The first submission attempt encountered a connection error. A server read
still showed DRAFT, so a second attempt was made after the automatic security
check completed. It returned the explicit success banner preserved above.

## Scope retained at submission

QNX integration is measured in a QEMU TCG environment. Driver histories,
policy fixtures, driver replies and intervention tools include synthetic or
simulated components. Reliable generalized blink counting, real-world fatigue
prediction, intervention efficacy and physical-device performance remain
unvalidated. The new RGB independent test material remains unused.

This documentation update does not alter algorithm code, models, thresholds,
calibration results or independent test material. The [system overview](project-overview.png)
shows the execution and evidence boundaries.

## December 13 video update

The new [Public English video](https://www.youtube.com/watch?v=eScSngp7Yq8) is 167.7 seconds. Its player reports private=false, unlisted=false, playability=OK and rounded duration 168 seconds. It includes a fresh QNX guest rerun, EAR trends with quality/unknown flags, the retained RGB/tracking negative result and a separate synthetic policy demonstration. Actual runtime evidence is condensed verbatim SSH output with measured source overlays. Native graphical capture was unavailable.

The saved story was read back and matched in full. The public project embeds the new video. Finalization still displayed SUBMITTED, 5/5 steps done and Project submitted! at 23:53:02 Beijing time (15:53:02 UTC). This updates the existing entry without withdrawing it. Eligibility declarations were preserved. The original receipt above remains a historical record of the earlier submission.

[Publication receipt](../demo/evidence-v3/publication.json) · [Complete evidence and source details](../demo/VIDEO_V3.md). No algorithm, model, threshold or evaluation protocol changed. All 182 protected agent/test/toolchain/evaluation files retain their pre-task hashes. The new 32-clip independent RGB holdout remains unused.

## December 14 reviewed extension and video update

The QNX policy/IPC branch was reviewed, fixed and merged to main as `0c86f2f`. [Full review](../qnx_policy/REVIEW.md) records 95 passing host tests, nine parity cases / 3,052 frames per target path, 25 protocol/lifecycle assertions and a fresh unchanged 52-frame perception/FIFO run. Original perception/reference files and independent media remain untouched.

The new [Public English video](https://www.youtube.com/watch?v=jfrmxxP6Zj0) is 174.3 seconds. Player metadata reports public, playable and 174 rounded seconds; Studio displays 2:55. It includes condensed verbatim guest SSH output and retained measured EAR visualization. Synthetic history, imported profile parameters, scripted response and simulated tools are explicit. Batch behavior, host training, and the absence of fatigue/hardware/privacy validation are stated.

Devpost's complete story readback matches the repository source. Its tagline, video and additional technology/build information are updated. The public project embeds the new video and still lists SUBMITTED TO QNX Global Hackathon. Finalization was observed at 2026-12-14 02:55:05 Beijing time (2026-12-13 18:55:05 UTC) with SUBMITTED, 5/5 and Project submitted! Eligibility declarations were preserved. [Current publication receipt](../demo/evidence-v4/publication.json). Earlier receipts and videos remain historical records.
