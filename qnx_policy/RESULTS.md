# QNX policy migration results — December 14, 2026

Historical pre-merge experiment. The subsequent [full review](REVIEW.md) fixes input/runner issues and expands parity to 9 cases / 3,052 frames. The reviewed extension is now merged into main. The original evidence below is preserved.

**Outcome:** the frozen Python risk/state-machine behavior now also executes
in a QNX C++ process. Both direct target replay and native target IPC pass
the same 2,152-frame reference comparison. A fresh run of the unchanged
original perception executable feeds 52 records through a local FIFO adapter
to the policy service. Protocol/lifecycle fault checks and slog2 retrieval
run on the actual QNX guest. This is integration/parity evidence.

The submitted version remains at `submitted-20261213` (`54f6cfe`). The new
implementation is on `qnx-policy-ipc`; its code checkpoint is `f2d2a68`.
The [machine-readable audit](evidence/audit.json) includes source/binary/input
hashes, the exact protected-file count and all failure-check names.

## Environment and scope

- Target: QNX 8.0.0 x86_64, official Quick Start guest.
- Host: Windows, Windows-native QEMU 11.0.3 using TCG software emulation,
  eight virtual CPUs, 4 GiB guest RAM. Hardware acceleration is unavailable.
- New target module: C++17, QNX SDP 8.0 direct x86_64 GCC toolchain, standard
  C++ runtime and QNX libc/slog2. Builds use `-O2 -Wall -Wextra -Werror`.
- Existing perception: unchanged QNX binary and existing ncnn scalar/SSE2,
  single-thread build, original RFB-320/PFLD weights and public calibration clip.
- Reference: unchanged Python policy, original measured 52-row fixture and
  explicitly synthetic additional vectors. No fatigue truth or new independent
  media is used. Profile training is still Python; the profile is imported.

## Per-frame comparisons

| Case | Frames | Evidence type | Direct QNX and IPC states/actions |
|---|---:|---|---|
| measured52 | 52 | Retained QNX telemetry; simulated trip context | Exact match |
| synthetic300 | 300 | Current 60-second scripted policy fixture | Exact match |
| legacy300 | 300 | Same synthetic fixture, legacy 4-second window | Exact match |
| gaps_unknown | 900 | Seeded synthetic gaps, unknowns and motion variation | Exact match |
| day_city | 300 | Synthetic daytime/city/cool-cabin context | Exact match |
| unknown300 | 300 | Entirely unknown eye observations | Exact match |
| **Total per path** | **2,152** | Semantic regression, not accuracy evaluation | **Exact match** |

Eleven numeric values per frame are checked: learned onset, context, blink
rate/availability, baseline deviation, closure ratio, closure trend, motion
decline, precursor score, total score, continuous closed duration and open
duration. Maximum absolute difference is **7.105427357601002e-15**. Numeric
tolerance is 1e-9; timestamp tolerance is 1e-12 seconds. Null availability and
ordered actions must match. [Direct QNX summary](evidence/comparison.qnx.json)
and [IPC summary](evidence/comparison.ipc.json) retain each case's result.

The reference calls the original Python replay and captures full-precision
risk features, states and action order. Its source hashes remain unchanged.
The test generator initially attributed a simulated cooling log to the
previous frame because the original replay logs cooling before updating its
window. The capture was corrected to retain the actual source frame. No
Python policy or C++ cooling delay changed.

Target decimal parsing also exposed a genuine transport reproducibility
issue: a one-ULP timestamp difference crossed the strict `dt > 0.5` gap rule.
Binary64 tokens preserve the original Python values in exact parity vectors,
and native IPC carries those doubles directly. We retained all existing policy
comparisons and EPS. Decimal JSON input is validated separately below.

## Existing perception to local IPC

The new publisher accepts the unchanged JSONL schema. The retained original
52-frame JSON file passes [JSON-adapter comparison](evidence/comparison.json_adapter.json).
A fresh run of `submission-clean-20261210/dms_pipeline` also sends its output
to a newly created QNX FIFO. The publisher reads the FIFO and sends events to
the named QNX service, which owns the risk/state machine.

The original executable returns 0. It reports 52 valid-EAR frames, two sampled
blinks and six closed samples at its unchanged same-clip threshold 0.291.
The publisher receives 52 policy replies and returns 0. All policy states,
ordered actions and numeric features match the measured52 Python oracle:
[FIFO comparison](evidence/comparison.fifo.json), [raw guest run](evidence/guest-perception-fifo.txt).

The original program performs all inference before emitting its collected
events. FIFO integration therefore transports a batch after inference. It
does not demonstrate per-frame camera streaming, online throughput or a
real-world warning lead. All perception timing in the raw transcript is
**QEMU TCG software emulation with scalar/SSE2 ncnn and one inference thread**.
There is no physical-device performance claim.

The FIFO smoke run precedes final empty-input and canonical-token guards.
After those input-validation additions, final binaries reran all six direct
QNX and IPC cases, the decimal JSON adapter, input checks and lifecycle/restart
checks. Policy arithmetic and IPC-service logic were unchanged by those
input guards. The two run transcripts are retained separately.

## Faults, scheduling and diagnostics

The target [raw fault and IPC transcript](evidence/guest-ipc.txt) records
**25 passing protocol/lifecycle assertions**, including setup assertions:

- Wrong version, declared size and truncated request are rejected.
- Competing start, wrong session, another producer process and duplicate
  transport sequence are rejected.
- Nonmonotonic frame and nonfinite motion are rejected. A valid subsequent
  frame remains accepted.
- A stale delivery is rejected. Idle expiration invalidates the session.
- Producer disconnect permits reconnection with a newly initialized policy.
- SIGSTOP of the service exercises client SEND timeout. SIGKILL is detected
  as a broken connection; this guest returns EBADF (9).
- Restart under the same service name accepts a fresh session and resets
  blink-window warmup.
- An isolated received-but-unreplied request exercises REPLY timeout using
  the same no-UNBLOCK channel flags as the service.

The original prototype still lacks an autonomous supervisor. The tests
restart the service explicitly. The publisher exits on an uncertain/failed
transaction, rather than retrying a potentially applied state transition.
No exactly-once claim is made across a crash or lost reply.

Input checks additionally cover one valid JSON object with null motion, nine
malformed JSON records and rejection of a duplicate policy frame. Both the
native host input test and the QNX input test pass. These are separate from
the 25 protocol/lifecycle assertions.

The policy service successfully requests **SCHED_FIFO, assigned priority 11**.
`pidin` observes it blocked in RECEIVE between requests. Message-driven
priority inheritance remains enabled; a configured base priority does not
mean every request executes at that effective priority. The unchanged ncnn
inference process is not promoted. No WCET, deadline or priority-inversion
bound has been measured.

`slog2info -b dms_policy` successfully retrieves startup, session, fault and
action records. The [final service log](evidence/service.log) and raw transcript
show start, action delivery, finish and normal service shutdown. Only derived
action/lifecycle metadata is logged, not images or full profile contents.

## Simulated policy behavior and remaining limits

On synthetic300, frame150/30.0s triggers preventive actions; frame154/30.8s
injects the scripted driver reply; frame156/31.2s defers escalation;
frame157/31.4s resumes escalation as closure worsens. Later recoveries and
strong warnings also match Python exactly. These times use fixture source
time and are independent of how fast TCG replays it. Tools remain simulated.

The migration preserves existing blink-count weaknesses and policy assumptions.
It does not retune EAR, improve glasses/pose/lighting robustness, validate
fatigue labels or add quality-based decision gating absent from the reference.
The imported profile is synthetic and its training remains on the host.
Local target inference is verified; complete vehicle-resident personalization
and an unconditional "profile never leaves the vehicle" claim are premature.

All **182** protected files in `agent/`, `test/`, `evaluation/` and `toolchains/`
retain their pre-extension hashes. New work is confined to `qnx_policy/` and
the root README. No source images, independent annotations or new 32-clip
RGB holdout data were accessed. Devpost, YouTube and `main` are unchanged.

## Reproduction

Follow [README.md](README.md). The evidence folder contains the six exact input
vectors, complete Python expected output, complete direct-QNX/IPC output,
reference summaries, adapter/FIFO output, comparisons and raw guest logs.
The audit records SHA256 hashes. Target binaries remain build artifacts and
are not committed. No QNX image, proprietary SDK, model weights or source
video is redistributed.
