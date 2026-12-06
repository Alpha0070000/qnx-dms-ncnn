# Real-Time Driver Monitoring on QNX 8.0

A compact edge-AI demo for the QNX Global Hackathon 2026, Automotive &
Mobility track. It runs a lightweight driver-monitoring pipeline (face and
eye state -> fatigue/distraction events) in real time on QNX 8.0 under QEMU,
using ncnn for on-device inference.

## What it does

- Host side: public face-image sequences plus a synthetic driving-context
  stream (time, temperature, illumination, road type) and a synthetic 14-day
  trip history for the driver-profiling layer.
- On QNX 8.0 (QEMU): a real-time process runs a lightweight face/eye model
  through ncnn, extracts blink rate, eye-closure duration, and head-motion
  magnitude, and emits JSON events.
- Layered design: perception -> driver profiling & risk prediction ->
  closed-loop intervention (reminder -> warning + rest-area lookup -> stronger
  intervention). The LLM only writes explanations and trip reports.
- Measures inference latency on the real-time thread, because on a real-time
  OS "it runs" is not enough -- it has to run on time.

## Why QNX

The perception and decision loop runs as real-time QNX processes: separate
acquisition and inference threads, QNX message passing where it genuinely
helps, and priority scheduling on the real-time path. The point of the demo
is not the model alone; it is a quantized model running deterministically on
a real-time OS, with measured latency and jitter.

## Scope (deliberately small)

- One camera stream, one lightweight model, one event/alert path. No extra
  features.
- QEMU only -- no hardware required.
- ncnn already has upstream QNX support (aarch64); this project adapts and
  applies it to x86_64 QNX SDP 8.0 on the official QEMU Quick Start image.

## Build & run

Prerequisites: QNX SDP 8.0 (non-commercial licence), the official QEMU Quick
Start image, ncnn, CMake, Ninja.

```text
[待填：QNX x86_64 toolchain file + cmake build commands — filled in after the
        ncnn cross-build passes on QNX/QEMU]
```

## Results (fill in only after measuring)

- Inference latency on QNX/QEMU: [待实测] ms (mean), [待实测] ms (jitter)
- DMS events (blink rate / eye closure / head motion): [待实测]
- Model & quantization: [待填：model name, format, precision delta]

## Demo

- Video (<= 3 min, public YouTube): [待填链接]
- Devpost submission: [待填链接]

## Licence

MIT
