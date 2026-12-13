# QNX-local deterministic policy and native IPC

This branch extends the submitted prototype with a QNX C++ policy service.
The submitted snapshot is frozen at tag [`submitted-20261213`](https://github.com/Alpha0070000/qnx-dms-ncnn/tree/submitted-20261213), commit `54f6cfe`.
The reviewed extension from `qnx-policy-ipc` is merged into `main` as `0c86f2f`.
See [REVIEW.md](REVIEW.md) for fixed findings, 95 host tests and the expanded
9-case / 3,052-frame direct-QNX and native-IPC comparison. The original
December 13 video remains archived; current publication details are in the demo documentation.

## Execution boundary

```mermaid
flowchart LR
  A[Existing QNX C++ perception] -->|JSONL / local FIFO| B[QNX publisher adapter]
  B -->|MsgSend / MsgReceive / MsgReply| C[QNX C++ policy service]
  D[Imported synthetic profile parameters] --> C
  C --> E[Risk / states / simulated tool requests]
  C --> F[slog2 lifecycle and action metadata]
```

The risk calculation, observation windows, simulated cooling and driver reply,
and intervention state machine execute in the QNX service. Runtime decisions
do not require a Windows Python process. SSH/SFTP deploy assets and collect
test evidence. They do not carry the publisher-to-policy event channel.

Profile **training remains in Python**. Its frozen parameters are imported
into the target input header. This is local policy inference with an imported
synthetic profile. Vehicle-resident profile learning, physical deployment,
privacy certification, real actuators and real-driver fatigue prediction are
not established. No network service is called by the policy.

The existing perception executable accumulates the recorded sequence and
writes JSONL after inference. The FIFO adapter connects that unchanged output
to native IPC. This remains a batch/offline pipeline. Changing transport does
not remove the batch stage or establish camera-to-warning latency.

## Frozen Python semantics

`policy.hpp` translates `agent/dms_agent.py` without changing its weights or
thresholds. Features are context C, baseline-relative blink deviation B,
closure-share trend E and head-motion decline M:

`R = 100 * (0.55*C + 0.25*B + 0.15*E + 0.05*M)`

The precursor excludes E and M and uses threshold 65. The default valid
observation window is 30 seconds, closure gate 0.4 seconds, open recovery
0.8 seconds, trend windows 1.2 seconds, gap reset above 0.5 seconds, reply
grace 1 second and simulated cooling delay 2 seconds. The legacy 4-second
window is a labeled regression case only. Timestamp comparisons retain the
Python EPS=1e-9 semantics. We do not tune parameters in this migration.

The original six parity cases contain 2,152 frames (historical results below). The current review adds night/city/hot, daytime/hot and precursor-threshold-edge cases for nine cases / 3,052 frames, with evidence in [review-evidence](review-evidence). The original cases are: retained measured52, synthetic300,
legacy300, synthetic gaps/unknown observations (900), day/city context (300),
and all-unknown observations (300). The oracle executes the original Python
`replay` and `PerceptionWindow.update`, records full-precision features, and
extracts ordered actions from original log calls without editing that source.
It checks all states/actions exactly, timestamps within 1e-12 seconds and
eleven numeric features within 1e-9. These are semantic regression vectors,
not independent accuracy or fatigue labels.

QNX's decimal conversion initially rounded some 17-digit timestamps
differently from Python. One ULP changed a strict `dt > 0.5` decision.
The parity input therefore encodes IEEE754 doubles as `d` plus 16 hexadecimal
bits. IPC also carries binary64 values. No threshold/epsilon was changed to
hide the discrepancy. The existing JSON adapter parses the original decimal
telemetry and is checked separately on the retained clip.

## Protocol and failure behavior

- Local QNX x86_64 wire ABI, version and size checks, fixed-size pointer-free
  packets. Both peers must use the same header/build. This is not a portable
  network serialization protocol.
- One producer session per service, same effective UID, process connection
  ownership, explicit session ID, contiguous transport sequence and increasing
  frame index/time with nondecreasing cumulative blink count.
- Synchronous one-event request/reply. There is no application backlog or
  automatic retry. A failed/uncertain reply terminates the publisher with
  monitoring unavailable. An operator or supervisor starts a fresh session.
- Delivery age maximum 2 seconds, client SEND/REPLY timeout 2 seconds,
  service idle expiration 30 seconds by default. These are prototype transport
  settings, independent of source-time fatigue thresholds. Tests use a 200 ms
  idle expiration and 100 ms send timeout to exercise failures.
- An idle expiration or producer disconnect resets the policy and its warmup.
  Missing traffic is logged as `data_unavailable`, not recovery/open eyes.
  A policy source-time gap above 0.5 seconds retains the existing Python reset
  behavior. Real data timestamps and wall-clock liveness are separate clocks.
- Observation retention is capped at 10,000 entries. JSON input lines are
  bounded to 64 KiB with maximum nesting 16. The parser accepts the ASCII JSON
  emitted by the existing executable, rejects duplicate keys/malformed values,
  and is not a general Unicode JSON library.
- The channel is explicitly created without `_NTO_CHF_UNBLOCK`, so a client
  REPLY timeout does not require a suspended service to process an unblock
  pulse. A late failed reply clears the session. No stale request is retried.
- Service metadata/actions go to slog2 and stdout. Logs omit full profile
  records, eye images and raw per-frame EAR. They still contain derived action
  metadata and require deployment-specific access/retention policy.

`--fifo 11` requests SCHED_FIFO on the policy service thread and errors if
denied. It does not raise the unchanged ncnn inference process priority.
QNX message-driven priority inheritance may alter effective priority after
receiving requests. Startup policy/assigned priority and thread state are
recorded. A successful setting proves configuration only. QEMU TCG timings
do not establish real-time deadlines, worst-case latency or production safety.

## Build and reproduce

On Windows, from repository root with QNX SDP 8.0 installed:

```powershell
./qnx_policy/build.ps1 -Sdk C:/Users/Alpha/qnx800 -OutputDir out/qnx-policy
python qnx_policy/verify.py --out out/qnx-policy
# Set DMS_QNX_USER and DMS_QNX_PASSWORD locally for the existing guest.
python qnx_policy/run_guest.py --work out/qnx-policy
python qnx_policy/verify.py --out out/qnx-policy --compare --suffix .qnx
# Only proceed to IPC after the preceding comparison passes.
python qnx_policy/run_ipc_guest.py --work out/qnx-policy --perception
python qnx_policy/verify.py --out out/qnx-policy --compare --suffix .ipc
```

The host verification scripts use Paramiko for deployment and require the
existing guest on localhost:2222 with `hmac-sha2-512`. They upload only built
programs and retained/synthetic vectors. `--perception` uses the original
public 52-frame BGR clip and existing executable/models already on the guest.
No independent source media, annotations or new holdout images are read.
The runner requires a dedicated test service name `dms-policy-integration`.

Manual target use after copying the programs, header/vector and input JSONL:

```sh
./policy_service --name dms-policy-demo --fifo 11
# In another target shell:
./policy_publish --json measured52.tsv events.jsonl policy.jsonl dms-policy-demo
# Or use the exact parity vector:
./policy_publish synthetic300.tsv policy.jsonl dms-policy-demo
./policy_fault_test ./policy_service
slog2info -b dms_policy
```

The config header contains imported onset, blink baseline, context effects,
temperature cutoff, simulated trip context, reply timing and observation
window. It is generated by `verify.py` from the checked-in profile. No learned
profile weights are recalibrated on test vectors.

## Evidence and sources

See [RESULTS.md](RESULTS.md) and [retained evidence](evidence) for actual
guest output, complete frame comparisons, actions, hashes and failure tests.

Official API references:

- [MsgSend and blocking](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)
- [TimerTimeout and UNBLOCK behavior](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html)
- [Channel creation](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html)
- [dispatch_create_channel](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/d/dispatch_create_channel.html)
- [Priority inheritance](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Priority_inheritance_messages.html)
- [slog2f](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2f.html)

Resource-manager `/dev/dms`, live per-frame perception publication, autonomous
restart supervision, local profile training/persistence and hardware latency
measurement remain future work. Blink-count reliability limitations from
the frozen submission are unchanged.
