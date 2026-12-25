# Install on Windows, Linux, or WSL2 Ubuntu

[日本語](INSTALL.ja.md) · [External versions and terms](EXTERNAL_DEPENDENCIES.md)

## Windows native

Install 64-bit Python 3.11, and Git for Windows if setup needs to clone YuE. A prepared YuE checkout can be supplied with `--yue-dir`. For CUDA, install a supported NVIDIA driver and Microsoft Visual C++ v14 Redistributable (x64). Windows setup installs the CUDA 12.8 PyTorch 2.10.0 wheel for a new YuE environment. SheetSage2 uses Python 3.10 or 3.11 and a separate PyTorch/TorchAudio 2.8.0 CUDA 12.6 environment. [Python on Windows](https://docs.python.org/3.11/using/windows.html) · [PyTorch wheels](https://pytorch.org/get-started/previous-versions/) · [Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) · [NVIDIA Windows guide](https://docs.nvidia.com/cuda/cuda-installation-guide-microsoft-windows/)

If `py -0p` lists only a newer Python, install 3.11 alongside it or set `STUDIO_SETUP_PYTHON` to the full path of a prepared 64-bit Python executable. For a separate base Python for SheetSage2, pass `--sheet-python "D:/Python311/python.exe"`.

```powershell
.\setup.bat --stage app
.\setup.bat --stage yue --external-dir "D:/Music Tools" --update-config
.\setup.bat --stage cover --external-dir "D:/Music Tools" --ffmpeg "D:/FFmpeg/bin/ffmpeg.exe" --update-config
.\setup.bat --doctor
.\run.bat
```

Choose the stages you need. The app venv, YuE venv, and SheetSage2 venv use `Scripts/python.exe`. Setup reuses existing environments and local weights. For a new Windows YuE checkout it selects `1116bea76032bee5668e5f097294d082fa0b84f0`, which contains the CUDA attention fallback missing from the original v0.1.6 tag. An existing checkout is reused as supplied. [YuE Windows validation](https://github.com/multimodal-art-projection/YuE/blob/main/docs/hardware.md) · [YuE upstream Windows issue](https://github.com/multimodal-art-projection/YuE/issues/221)

For audio transcription, use a shared FFmpeg 6.1.x build with the matching DLLs alongside `ffmpeg.exe`. Configure its absolute path with `--ffmpeg` or in the JSON configuration. Setup verifies the executable and expected DLL files. Run `setup.bat --load-check sheet` to check the installed SheetSage2 model separately. [FFmpeg downloads](https://ffmpeg.org/download.html) · [SheetSage2](https://huggingface.co/m-a-p/SheetSage2)

The Windows app setup, Edge upload, and model-free API workflows were checked on Windows x64 with Python 3.11.9. In the test host, PyTorch 2.10.0+cu128 installed but `import torch` failed with `WinError 1114` while loading `c10.dll`. Check the listed Visual C++ runtime and Windows driver, then run `setup.bat --doctor` and `setup.bat --load-check yue`. If the load succeeds, submit a short official sample and check the current settings and FLAC in Track Details. Windows GPU generation and real SheetSage2 audio transcription still need end-to-end verification. [PyTorch Windows FAQ](https://docs.pytorch.org/docs/stable/notes/windows.html)

Stop `run.bat` with Ctrl+C. Windows Command Prompt may ask for batch termination confirmation. Queued jobs can be cancelled in the UI. Stopping the app interrupts an active worker and preserves the recorded job state. To transfer a library between systems, close both instances, save a backup, copy the whole `data_dir`, and point the receiving installation at the copy. Set the local dependency paths for that system. Retained queued jobs still require the runtime configuration recorded at submission.

## Linux and WSL2

For a model-free integration check, install `requirements-dev.txt` in the app venv and run `python -B tests/native_workflows.py <YuE-checkout> [ACE-file]` with that Python. The same check runs on Windows. It uses a temporary library and tests Cover, ABC/MIDI, and Motif review.

The WSL2 check also rendered a short official YuE example on CUDA, verified its FLAC, and clipped that audio through Motif's FFmpeg stage. The test used a temporary library.

Run `./setup.sh` to choose app only, YuE2 generation, or Cover/Motif transcription. Setup shows the source, destination, approximate size, and action before asking for confirmation. The read-only `./setup.sh --doctor` checks each stage. Keep the external directory outside the repository. Setup preserves the existing config by default and supports confirming a backed-up update with `--update-config`.

```bash
./setup.sh --stage app
./setup.sh --stage yue --external-dir /absolute/path/to/yue2-external
./setup.sh --stage cover --external-dir /absolute/path/to/yue2-external
./setup.sh --doctor
```

`--stage yue` includes the app stage; `--stage cover` includes app and YuE2. Omit `--stage` for the menu. Use `--yue-dir /absolute/path/to/YuE` to reuse an existing official checkout. A configured YuE Python path is also detected. Existing packages and files are inspected; version mismatches or incomplete directories require manual review. The installer only runs `git clone` for a missing YuE checkout; it performs no Git update or checkout of existing trees.

## 1. App and normal generation

When reusing YuE, run `./setup.sh --doctor`. It checks the worker interface using the configured Python and reports the imported module, its source hash, and whether it matches the nearby checkout. A checkout update can leave an older runtime in the venv under the same version number. See the [compatibility record](YUE_COMPATIBILITY.md) for the checked revisions and how to select another existing environment.

The app uses its own `.venv` and `requirements.txt`. Install Python 3.10 or later with `venv` and `pip` first. On Ubuntu, an administrator can install `python3`, `python3-venv`, `python3-pip`, and `git` using the distribution package manager. The installer itself makes no system changes.

For YuE2, the installer clones the [official YuE repository](https://github.com/multimodal-art-projection/YuE) at the `yue2-v0.1.6` release tag into the external directory, creates a dedicated venv, and runs the official `python -m pip install .` from that checkout. The [YuE generation guide](https://github.com/multimodal-art-projection/YuE/blob/main/docs/generation.md) uses Python 3.12; its package metadata accepts Python 3.10+. The installer prefers `python3.12` if available and otherwise uses `python3`; the recorded working environment used Python 3.10, `yue2-infer` 0.1.6, PyTorch 2.10.0 with a CUDA 12.8 wheel, and Transformers 4.57.6. Check the installed PyTorch build against the [official PyTorch selector](https://pytorch.org/get-started/locally/) and your driver; `pip install .` alone does not prove CUDA works.

The supported YuE2 starting point is Linux, a BF16-capable NVIDIA GPU with 24 GB VRAM, approximately 24 GB available host RAM, and one generation at a time. Lower-memory settings may work but are not established by this installer. Verify the driver with `nvidia-smi` (inside Ubuntu for WSL2), and inspect the YuE venv with `.../venv/bin/python -c 'import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.is_bf16_supported())'`. WSL2 also needs a compatible Windows NVIDIA driver and GPU passthrough. The installer does not install drivers or a system CUDA toolkit.

Normal generation needs the [YuE2-3B](https://huggingface.co/m-a-p/YuE2-3B) and [YuE2-Vae](https://huggingface.co/m-a-p/YuE2-Vae) snapshots because the app worker loads them offline. The installer offers downloads pinned to the revisions in `config.example.json` into the external directory (roughly 8–10 GiB and 0.6 GiB, plus cache and Python packages). It then suggests local `model`, `vae`, `python`, and `abc_tools` paths. The required helper is `YuE/skills/yue2-music/scripts/abc_tools.py`; it is checked without copying it into the app.
An existing Hugging Face cache is reused only when it contains the configured exact revision and complete weights; the app can retain the corresponding model ID in that case.

## 2. Cover and Motif audio transcription

Run `./setup.sh --stage cover` only if you need audio transcription. ABC-only Cover still needs YuE2 and its ABC helper, but not SheetSage2. The installer creates a separate Python 3.10/3.11 venv for [SheetSage2](https://huggingface.co/m-a-p/SheetSage2), downloads its reviewed revision `488abe28ef4db3dbb056da19cb49d80f4b14bc61` (about 0.25 GiB), and downloads its specified [MERT-v2-FullSong](https://huggingface.co/m-a-p/MERT-v2-FullSong) parent at `d8ba1c745e733b3908ce6ad16ebeb17ac7600a42` (about 2.6 GiB). It follows the [official SheetSage2 requirements](https://huggingface.co/m-a-p/SheetSage2/blob/main/README.md): PyTorch/TorchAudio 2.8.0 from the CUDA 12.6 wheel index and the snapshot's pinned `requirements.txt`. If the venv's seeded `setuptools` differs from the pinned version, the installer shows the change and asks before reconciling it. The merged standalone snapshot needs roughly another 3 GiB of disk space and substantial free RAM during creation.

If Hugging Face reports denied access, visit both model pages, accept any required terms, and run `<sheetsage-venv>/bin/hf auth login` interactively. Then rerun the stage. Do not put a token in shell commands, logs, this repository, or `config.local.json`. You must assess the terms for each exact artifact and obtain any necessary permission for your use; the recorded revisions document runtime compatibility, not license clearance.

This app's worker directly imports `SheetSage2.modeling_sheetsage2.SheetSage2Model`, calls `from_pretrained(standalone_path, local_files_only=True)`, and requires `transcribe(..., melody_only=True)`. The installer keeps the official source at `<external>/SheetSage2/`, saves the merged offline model beside it at `<external>/SheetSage2-standalone/`, verifies the direct class import and `melody_only` parameter, and proposes `sheetsage_python` and `sheetsage_model`. A successful generic `AutoModel` example is not used as the app's readiness check. Model files remain outside the published app tree.

## 3. FFmpeg and system checks

**Audio transcription requires FFmpeg 6.1.x with shared libraries.** Motif uses FFmpeg for clipping and SheetSage2 for transcription. The configured `ffmpeg` executable takes priority. Without it, Linux clipping tries `/usr/bin/ffmpeg` first, and transcription uses `PATH`. Check the executable and shared libraries with:

```bash
command -v ffmpeg
/usr/bin/ffmpeg -version
ldd /usr/bin/ffmpeg | grep 'not found'
command -v ffprobe && ffprobe -version
```

Ubuntu 22.04's standard package provides FFmpeg 4.4.2. Obtain a trusted shared-library 6.1.x build for the OS and set its absolute path as needed. [Jammy package details](https://packages.ubuntu.com/jammy/ffmpeg) · [FFmpeg downloads](https://ffmpeg.org/download.html)

## Finish and optional model load checks

Setup prints suggested paths at the end of each stage. If you already have a configuration, copy the matching values manually or use `--update-config` to confirm and back up the file before applying them. This example shows the paths for a Linux installation:

```json
{
  "python": "/absolute/path/to/YuE/venv/bin/python",
  "model": "/absolute/path/to/YuE2-3B",
  "vae": "/absolute/path/to/YuE2-Vae",
  "abc_tools": "/absolute/path/to/YuE/skills/yue2-music/scripts/abc_tools.py",
  "sheetsage_python": "/absolute/path/to/sheetsage-venv/bin/python",
  "sheetsage_model": "/absolute/path/to/SheetSage2-standalone"
}
```

Merge these keys into your existing JSON object; do not replace the whole file. In particular, keep your existing `host`, `port`, `allowed_hosts`, `data_dir`, and pipeline settings. The three SheetSage2/ABC paths are required for transcription workflows; copy the actual values from the setup output rather than using the example paths. Keep this private file and downloaded models out of Git.

```bash
./setup.sh --doctor
./setup.sh --load-check yue    # Loads the app's YuE worker; no generation
./setup.sh --load-check sheet  # Loads the exact offline SheetSage2 class on CPU; no transcription
./run.sh
```

Load checks are optional, explicit, and can take minutes and much memory. The SheetSage2 CPU load confirms the package and standalone weights but does not prove GPU transcription or musical accuracy. Diagnostics report file/package readiness separately from these load checks. The app is on port 7860 by default. See [README.md](../README.md) for use, [CONFIG.md](CONFIG.md) for all configuration keys and network settings, [README-COVERS.md](README-COVERS.md) for the Cover workflow, and [EXTERNAL_DEPENDENCIES.md](EXTERNAL_DEPENDENCIES.md) for versions and terms links.
