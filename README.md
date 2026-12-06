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
Start image, ncnn, CMake >= 3.13, Ninja.

### 1. Cross-compile ncnn for QNX x86_64

The upstream ncnn tree ships a QNX toolchain file for aarch64 only. This repo
adds `toolchains/x86_64-qnx.toolchain.cmake` (same file, adapted to x86_64) so
it matches the official QEMU Quick Start image, which is x86_64.

```bat
:: run from a cmd.exe shell, from this repo's root
call C:\Users\Alpha\qnx800\qnxsdp-env.bat
set "PATH=D:\anaconda\Scripts;D:\msys64\ucrt64\bin;%PATH%"

git clone --depth 1 https://github.com/Tencent/ncnn.git
cmake -S ncnn -B ncnn/build-qnx-x86_64 -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_TOOLCHAIN_FILE=%CD%\toolchains\x86_64-qnx.toolchain.cmake ^
  -DNCNN_BUILD_TOOLS=OFF -DNCNN_BUILD_EXAMPLES=OFF ^
  -DNCNN_BUILD_BENCHMARK=OFF -DNCNN_BUILD_TESTS=OFF ^
  -DNCNN_VULKAN=OFF -DNCNN_OPENMP=OFF -DNCNN_SHARED_LIB=OFF
cmake --build ncnn/build-qnx-x86_64 -j 8
:: result: ncnn/build-qnx-x86_64/src/libncnn.a
```

The build above was verified on 2026-12-07: it produces an ELF64 x86-64
`libncnn.a` with QNX SDP 8.0's `x86_64-pc-nto-qnx8.0.0-g++` (GNU 12.2.0).

### 2. Run inside the QEMU image

```text
[待填：从 QEMU 里启动程序、加载模型、看到推理输出的具体步骤 — 12-10 端到端跑通后补]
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
