# Adapt ncnn's QNX support to x86_64 QNX 8.0

This codelab explains the existing verified toolchain adaptation and offline guest validation. It is an **adaptation**, not an original port: upstream ncnn already supports QNX and no upstream ncnn source is changed. This documentation update adds no code and executes no new experiment.

[Judge's guide](../JUDGE.md) · [Native-policy architecture](../qnx_policy/README.md) · [Full review](../qnx_policy/REVIEW.md)

## 1. Identify the target mismatch

At pinned ncnn revision [`f8cd618ea92cf9247196b7383687491ac6e84b81`](https://github.com/Tencent/ncnn/tree/f8cd618ea92cf9247196b7383687491ac6e84b81), the provided QNX toolchain is [`aarch64-qnx.toolchain.cmake`](https://github.com/Tencent/ncnn/blob/f8cd618ea92cf9247196b7383687491ac6e84b81/toolchains/aarch64-qnx.toolchain.cmake). Our official Quick Start guest is x86_64. An aarch64 compiler cannot produce its runnable x86_64 binary.

The project adds [`toolchains/x86_64-qnx.toolchain.cmake`](../toolchains/x86_64-qnx.toolchain.cmake) in this repository while keeping upstream source unchanged. The upstream-file statement is scoped to that pin, not every future release.

**Expected checkpoint:** QNX guest reports x86_64, SDK provides matching compiler/binutils, and a project-local toolchain describes that target. This establishes compatibility, not improved detection accuracy.

## 2. Prepare the environment

- Windows host, installed/licensed QNX SDP 8.0, official x86_64 Quick Start guest image. This project used the non-commercial SDK license; obtain your own SDK and follow its terms.
- CMake >=3.13, Ninja, Git. Recorded target compiler: direct `x86_64-pc-nto-qnx8.0.0-g++`, GNU 12.2.0.
- Windows-native QEMU. This project used version 11.0.3 with **TCG software emulation**, without hardware acceleration.
- SSH/SCP for deployment/evidence. FFmpeg only for preparing original public-video frames. Python 3.10+ for retained policy comparisons; Paramiko for the existing deployment scripts.

Use sibling checkouts:

```text
workspace/
  qnx-dms-ncnn/     # this repository
  ncnn/            # pinned upstream, unchanged source
```

From repository root in **cmd.exe**, replace the SDK example path as needed:

```bat
call C:\Users\Alpha\qnx800\qnxsdp-env.bat
where cmake
where ninja
"%QNX_HOST%\usr\bin\x86_64-pc-nto-qnx8.0.0-g++.exe" --version
git clone https://github.com/Tencent/ncnn.git ../ncnn
git -C ../ncnn checkout f8cd618ea92cf9247196b7383687491ac6e84b81
```

If ncnn already exists, inspect its revision rather than cloning over it. Keep source and generated headers paired with the archive below.

**Expected checkpoint:** `QNX_HOST` identifies host SDK tools, `QNX_TARGET` the target SDK; CMake/Ninja are on PATH, the compiler reports the QNX toolchain, and ncnn HEAD matches the pin. Host MinGW GCC is not the target compiler.

## 3. Explain the toolchain in four parts

**Target identity.** `CMAKE_SYSTEM_NAME=QNX` and `CMAKE_SYSTEM_PROCESSOR=x86_64` distinguish the target from both Windows and the aarch64 upstream example.

**SDK environment.** The file requires `QNX_HOST` and `QNX_TARGET` and fails with setup instructions if missing. Use both from the same SDK installation. The compiler driver supplies its SDK search behavior; the project adds no custom sysroot.

**Explicit compiler/binutils.** `find_program(... NO_DEFAULT_PATH)` selects `x86_64-pc-nto-qnx8.0.0-gcc`, `g++`, `ar`, `strip` and `ranlib` under `${QNX_HOST}/usr/bin`. This avoids selecting a host compiler accidentally. Applications below use the same direct C++ entry point as the archive.

**Find-root modes.** Programs use `NEVER`, libraries/includes/packages use `ONLY`, when their modes were not already set. Host build tools and target libraries serve different roles. These modes do not make an old ncnn include installation compatible with a new archive.

**Expected checkpoint:** CMake's cache resolves the QNX x86_64 compiler/binutils paths. Stop if it selects host or aarch64 tools.

## 4. Build the static scalar/SSE2 archive

Continue in the SDK-initialized **cmd.exe**, from repository root:

```bat
cmake -S ../ncnn -B ../ncnn/build-qnx-scalar -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_TOOLCHAIN_FILE=%CD%\toolchains\x86_64-qnx.toolchain.cmake ^
  -DNCNN_BUILD_TOOLS=OFF -DNCNN_BUILD_EXAMPLES=OFF ^
  -DNCNN_BUILD_BENCHMARK=OFF -DNCNN_BUILD_TESTS=OFF ^
  -DNCNN_VULKAN=OFF -DNCNN_OPENMP=OFF -DNCNN_SHARED_LIB=OFF ^
  -DNCNN_AVX=OFF -DNCNN_AVX2=OFF -DNCNN_AVX512=OFF -DNCNN_FMA=OFF ^
  -DNCNN_FMA4=OFF -DNCNN_XOP=OFF -DNCNN_F16C=OFF
cmake --build ../ncnn/build-qnx-scalar -j 8
```

Vulkan/OpenMP, shared linking and the listed advanced x86 instructions are disabled. The x86-64 SSE2 baseline remains enabled. Do not call this a no-SIMD architecture or compare its TCG timing to physical hardware.

**Expected checkpoint:** `../ncnn/build-qnx-scalar/src/libncnn.a` exists: an `ar` archive containing QNX x86_64 ELF objects, not a Windows DLL or aarch64 archive. CMake reports the QNX GNU compilers. Original build/fresh-source reproduction are documented in [the retained build record](../README.md#build--run) and [QEMU validation](../README.md#qemu-validation).

## 5. Build applications with matching headers

Start PowerShell **from the initialized cmd.exe** to inherit SDK variables. From repository root:

```powershell
$ncnn = (Resolve-Path ../ncnn).Path
$build = "$ncnn/build-qnx-scalar"
foreach ($name in 'test_face_detect', 'test_landmark', 'test_squeezenet', 'dms_pipeline') {
    & "$env:QNX_HOST/usr/bin/x86_64-pc-nto-qnx8.0.0-g++.exe" -std=gnu++11 -O2 "-I$ncnn/src" "-I$build/src" -o $name "test/$name.cpp" "$build/src/libncnn.a"
    if ($LASTEXITCODE) { throw "QNX build failed for $name" }
}
```

Source headers (`ncnn/src`) and generated configuration headers (`build-qnx-scalar/src`) must belong to that archive. Avoid an older installed include tree. Perception C++ remains in [`test/`](../test); native policy C++ is separately in [`qnx_policy/`](../qnx_policy).

**Expected checkpoint:** four successful compiler invocations and target executables. A successful link is not proof of allocator compatibility or normal exit; validate in QNX.

## 6. Pitfall: correct inference followed by exit abort

**Symptom:** predictions print, then ordinary cleanup aborts. The historical GDB stack reached `ncnn::fastFree` through `Mat::release` / `Mat::~Mat`. `_exit(0)` once concealed teardown; it is not the final fix.

**Supported mechanism:** ncnn allocators are partly inline in headers. At this SDK/build boundary, the `qcc` wrapper defined `__unix__`, while the direct C++ compiler used for the static archive omitted it. Pinned [`allocator.h`](https://github.com/Tencent/ncnn/blob/f8cd618ea92cf9247196b7383687491ac6e84b81/src/allocator.h) selects POSIX allocation/free under its Unix condition and manual alignment otherwise. The manual branch retains the original allocation pointer before the aligned address. Different allocation/free branches can pass the wrong base address to `free`. Previously installed/generated headers also differed from the scalar build.

**Diagnosis and repair:**

1. Preserve the failing command and GDB backtrace. Separate inference-time failures from teardown-time failures.
2. Compare exact archive/application compiler invocations, linked archive, build cache and generated headers.
3. Inspect preprocessor definitions under both entry points, especially `__unix__`, and compare their allocator conditions. Direct GCC can dump definitions in cmd.exe with `-dM -E -x c++ - < NUL`; use the wrapper's documented preprocessor-forwarding options for the other entry point. A wrapper name alone does not establish identical definitions.
4. Rebuild applications with the archive's direct QNX C++ compiler and both matching include directories. If rebuilding the archive, retain the same source/configuration/compiler pairing.
5. Remove cleanup-bypassing `_exit` from a proposed repair and test normal destruction. This repository has already done so; do not reintroduce it.

**Expected checkpoint, already observed:** `test_face_detect`, `test_landmark`, `test_squeezenet`, and `dms_pipeline` return 0 normally; original 52 JSON objects remain unchanged. The supported conclusion is an application/library allocator-configuration mismatch, not that QNX generally cannot destroy ncnn Mats. Evidence: [Challenges](../README.md#challenges), [raw guest output](../demo/evidence-v3/qnx-fresh-transcript.txt), [reviewed original perception run](../qnx_policy/review-evidence/guest-perception-fifo.txt).

## 7. Pitfall: output Mat lifetime crossing `net.clear()`

This is a separate teardown-order hazard. An extractor/output may retain storage associated with inference or its allocator. Do not clear a net or destroy an allocator while objects still depend on that storage. Ownership matters: not every Mat is invalidated by every `net.clear()` call.

Current tests use lexical lifetime: nets are declared before extracted Mats, so dependent Mats/extractors are destroyed first. [`test_squeezenet.cpp`](../test/test_squeezenet.cpp) has an inner inference scope; [`dms_pipeline.cpp`](../test/dms_pipeline.cpp) declares reusable Mats after both nets. Neither needs an early manual `net.clear()`.

Illustrative ownership order only, not a source change:

```cpp
ncnn::Net net;
// Load the model using the matched build configuration.
{
    ncnn::Mat output;
    {
        ncnn::Extractor ex = net.create_extractor();
        // Supply input and extract into output.
    } // extractor destroyed
    // Consume output while its storage/allocator is alive.
} // output destroyed
// Explicit net.clear(), if needed, belongs after dependent objects.
```

An explicitly supplied pool allocator must also outlive its Mats. Fix build compatibility and ownership together; do not bypass destruction with unconditional `_exit`.

**Expected checkpoint:** output is consumed while valid and cleanup returns 0. Existing tests/logs are the evidence; this codelab does not claim a newly executed experiment.

## 8. Boot QNX and validate the original perception

From the official Quick Start image directory, the recorded Windows setup uses the existing raw disk extent:

```bat
qemu-system-x86_64.exe -smp 8 --cpu max -m 4G ^
  -drive file=output/disk-qemu,format=raw,if=ide -kernel output/ifs.bin -nographic ^
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 ^
  -device virtio-net-pci,netdev=net0
```

The older README also shows the supplied VMDK descriptor. A later local descriptor had an invalid extent line, so review used its same raw `disk-qemu` extent directly, without conversion/rebuilding. Do not start another VM against a disk already in use.

**Expected checkpoint:** guest `uname -a` reports QNX 8.0 / x86_64 and host SSH port 2222 connects. A working GUI is not required for command-line inference.

Obtain the publicly documented [RFB-320/PFLD weights and Pexels source](../README.md#3-prepare-the-sequence-and-run-inside-qemu), respecting their separate licenses. README's FFmpeg command prepares 320x240 raw BGR at 5 fps. The recorded exact asset contains 52 frames; another rendition/length may differ. Do not alter evaluation inputs to force counts to match.

From the host directory containing built executables and prepared assets:

```sh
ssh -p 2222 -o MACs=hmac-sha2-512 qnxuser@127.0.0.1 "mkdir -p dms-sequence-validation"
scp -P 2222 -o MACs=hmac-sha2-512 test_face_detect test_landmark dms_pipeline RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin front.bgr frames.bgr qnxuser@127.0.0.1:dms-sequence-validation/
ssh -p 2222 -o MACs=hmac-sha2-512 qnxuser@127.0.0.1
```

Supply your guest credentials locally. In QNX:

```sh
cd ~/dms-sequence-validation
chmod +x test_face_detect test_landmark dms_pipeline
./test_face_detect RFB-320.bin RFB-320.param front.bgr
./test_landmark pfld-sim.param pfld-sim.bin front.bgr 98.67 35.70 216.29 201.34
./dms_pipeline RFB-320.param RFB-320.bin pfld-sim.param pfld-sim.bin frames.bgr events.jsonl 0.291
echo $?
wc -l events.jsonl
```

Coordinates/0.291 are the **existing original-clip calibration**, not universal parameters. Expected for that exact input: 98 landmark points, 52 JSONL rows, 52 valid EAR frames, status 0. Two sampled blinks / six closed samples / 11.54% closed share establish same-clip integration, not independent accuracy. Do not retune on independent material.

## 9. Verify the native policy separately

The toolchain adaptation and native policy are separate deliverables. Follow the existing [`qnx_policy/README.md`](../qnx_policy/README.md#build-and-reproduce) commands, checking direct QNX parity before IPC. The shortest evidence-inspection path is in [JUDGE.md](../JUDGE.md#how-to-verify--shortest-path).

Expected recorded results: nine retained/synthetic cases / 3,052 frames per path, exact states/actions, 25 protocol/lifecycle assertions including setup checks, and retrieved slog2 records. These demonstrate integration/behavior, not improved perception. Training remains host-side; parameters are imported; tools/reply are simulated; perception emits a batch after inference.

## 10. Limits and attribution

No original ncnn port, upstream source changes, new detection accuracy, real fatigue prediction, intervention benefit, live throughput or hardware performance is claimed. Target latency in linked transcripts is **QNX 8.0 x86_64 / QEMU 11.0.3 TCG software emulation / scalar-SSE2, single-thread ncnn perception**. Native IPC/FIFO scheduling does not establish WCET or a deadline guarantee. See all retained [honest limits](../JUDGE.md#honest-limits).
