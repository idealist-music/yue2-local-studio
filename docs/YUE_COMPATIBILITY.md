# YuE2 compatibility check, 2026-12-24

[日本語](YUE_COMPATIBILITY.ja.md) · [Installation](INSTALL.md)

| Component | Observed on the development machine |
| --- | --- |
| YuE source checkout | `1116bea76032bee5668e5f097294d082fa0b84f0` |
| Configured Python and runtime | Python 3.10.12 imports `yue2/pipeline.py` from its venv's `site-packages`. All 14 Python package files matched tag `yue2-v0.1.6` at `9c6c4b349be978b06a9d0d958471a07a6cdeff4d`. |
| Package version | Both sources report `yue2-infer 0.1.6`. The configured venv reports a non-editable local installation. |
| Inference dependencies and host | PyTorch 2.10.0+cu128, Transformers 4.57.6, Hugging Face Hub 0.36.2. WSL2, RTX 4060 Ti 16 GB, driver 596.36, CUDA and BF16 available. |
| YuE2-3B | Offline cache resolved `14fc6c6f146441b1dd6363fcb2e01e82a6914cb7`. |
| YuE2-Vae | Offline cache resolved `9a94e1d0ea9f8087e98f77fa88df4a4068104d2a`. |
| ABC helper | Used `skills/yue2-music/scripts/abc_tools.py` from the checkout. The change since the tag concerns UTF-8 CLI I/O. The app's in-memory parsing and chord-removal API is compatible. |

The later checkout adds request preflight, progress callbacks, saved-result loading, and hardware options. The app uses the shared pipeline call, planning API, and native artifact layout. The worker records the imported module and code fingerprint in its diagnostics and new receipts. [YuE generation guide](https://github.com/multimodal-art-projection/YuE/blob/main/docs/generation.md) · [YuE Cover guide](https://github.com/multimodal-art-projection/YuE/blob/main/docs/covers.md) · [Upstream XPU update](https://github.com/multimodal-art-projection/YuE/pull/275)

## Reuse and configure an environment

1. Run `./setup.sh --doctor`. Compare the reported source fingerprint, module path, and checkout match. The check inspects the worker API without loading weights. The public installer continues to use the pinned tag for fresh installs. An existing runtime can be reused if its worker API passes the check.
2. If you want to switch to another already-prepared runtime, stop the app and save a copy of `config.local.json`. For a library backup, copy the entire configured `data_dir` while the app is stopped, including the database and job artifacts.
3. Set `python` to the new environment's absolute Python path. Set `abc_tools` to the intended official helper if the checkout cannot be found from that path. Keep the verified model and VAE paths and revisions unless you intend to change weights. Run the diagnosis again and restart the app. Restore your saved configuration to revert the selection.

The app update requires no configuration or library migration. A checkout update by itself leaves a non-editable installation in use until the configured environment is changed or the package is installed there separately.

## Verification

Before the changes, the development suite passed 29 tests. Its setup script treated `--doctor` as a normal setup invocation and reported that all app packages were already installed. The public suite passed 27 of 34 tests, with seven errors caused by the absent private configuration. Its doctor found the configured model snapshots and ABC helper, but it checked the package version alone and reported that the public tree had no app venv.

- Worker initialization and short normal generation succeeded on CUDA with both runtimes. The configured venv produced a 9.6-second FLAC. Checkout testing selected the source only in temporary process environments.
- Updated checkout on CUDA, using the upstream original example: normal generation and ABC Cover in both `full` and `melody` produced FLAC and native artifacts. A temporary 240-token semantic limit yielded about 9.6 seconds per job and the expected truncated state. The saved configuration, exact external ABC, job records, and history after restart were checked.
- Motif accepted JSON requests and saved a validated plan on CUDA. In a separate run with upstream ABC fixtures, Motif integrated the phrase, saved its validation report, accepted review, and rendered the exact edited score on CUDA. The resulting FLAC was about 9.6 seconds. The real SheetSage2 transcription path was not rerun.
- The configured ABC helper accepted native and compatible ACE-Music v1 Flash input. Native and ACE scores were tested through ABC→MIDI→ABC on selected measures.
- The development suite passed 31 tests and the public release suite passed 36 tests. The read-only diagnosis detected the installed/checkout difference in both trees.

The public release tree was checked using the development app venv. Its own venv is created during setup. The test library and all job outputs were temporary.
