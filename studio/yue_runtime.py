"""Read-only checks for the YuE2 worker interface and runtime identity."""
from __future__ import annotations

import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
from importlib.metadata import version


def source_hash(directory):
    files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(directory.glob("*.py"))}
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_api(pipeline, song_result, symbolic_plan):
    """Check the methods and keywords used by the app without loading weights."""
    from yue2.protocol import GenerationConfig, SongRequest, resolve_sampling, token_prefixes

    request = dict(style="", lyrics="", cot="full", seed=0)
    inspect.signature(pipeline.from_pretrained).bind(
        "model", vae="vae", device="cpu", local_files_only=True, revision=None,
        vae_revision=None, cache_dir=None, progress=True)
    inspect.signature(pipeline.__call__).bind(
        None, **request, abc="score", cfg_scale=1.0, cancelled=None,
        abc_sampling={"max_tokens": 100}, semantic_sampling={"max_tokens": 200})
    inspect.signature(pipeline.plan).bind(None, **request, id="plan", cancelled=None)
    inspect.signature(pipeline.close).bind(None)
    inspect.signature(symbolic_plan.save).bind(None, "plan-directory")
    inspect.signature(song_result.save_artifacts).bind(None, "artifact-directory")
    config = GenerationConfig()
    for mode, abc in (("full", None), ("full", "score"), ("melody", "score"), ("off", None)):
        song_request = SongRequest(**{**request, "cot": mode, "abc": abc, "cfg_scale": 1.0})
        token_prefixes(song_request, _ProbeTokenizer())
    for defaults in (config.abc, config.semantic):
        resolve_sampling({"max_tokens": defaults.max_tokens}, defaults)


class _ProbeTokenizer:
    def encode(self, text):
        return [1] if text else []


def installed_runtime():
    from yue2 import SongResult, SymbolicPlan, YuE2Pipeline

    check_api(YuE2Pipeline, SongResult, SymbolicPlan)
    module = Path(inspect.getfile(YuE2Pipeline)).resolve()
    return {"version": version("yue2-infer"), "module": str(module),
            "runtime_sha256": source_hash(module.parent)}


def probe(python, checkout=None):
    if not python or not Path(python).is_file():
        return None, "YuE Python not found"
    try:
        root = Path(__file__).resolve().parent.parent
        result = subprocess.run([str(python), "-B", "-m", "studio.yue_runtime", "--probe"],
                                cwd=root, capture_output=True, encoding="utf-8", errors="replace",
                                text=True, timeout=30, env={**os.environ, "HF_HUB_OFFLINE": "1",
                                                           "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"})
        if result.returncode:
            return None, result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "API probe failed"
        info = json.loads(result.stdout)
        if checkout:
            source = Path(checkout) / "src/yue2"
            if (source / "pipeline.py").is_file():
                info["checkout_matches"] = info["runtime_sha256"] == source_hash(source)
        return info, info["module"]
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)


def describe(info, detail):
    if not info:
        hint = ("\nCheck the x64 Microsoft Visual C++ Redistributable and PyTorch Windows FAQ in the installation guide."
                if "WinError" in detail and ".dll" in detail.lower() else "")
        return f"MISSING YuE2 worker API: {detail}{hint}"
    status = ("" if "checkout_matches" not in info else
              "\nCheckout source: " + ("matches runtime" if info["checkout_matches"]
                                       else "DIFFERS from the imported runtime"))
    return f"OK YuE2 worker API: {info['version']} · {info['module']}\nRuntime SHA-256: {info['runtime_sha256']}{status}"


if __name__ == "__main__" and sys.argv[1:] == ["--probe"]:
    print(json.dumps(installed_runtime()))
