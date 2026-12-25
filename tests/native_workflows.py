"""Optional model-free integration check with the official YuE ABC examples."""
import hashlib
from pathlib import Path
import sys
import tempfile
import time
import uuid

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio.app import create_app
from studio.config import Config, PIPELINE_DEFAULTS


def smoke(yue, ace=None):
    native = (yue / "examples/score.abc").read_bytes()
    inputs = [("公式の譜面.abc", native)]
    if ace:
        inputs.append((ace.name, ace.read_bytes()))
    with tempfile.TemporaryDirectory(prefix="音楽 Studio ") as temp:
        config = Config(sys.executable, "test", "test", "cpu", PIPELINE_DEFAULTS, Path(temp),
                        engine="test", allowed_hosts=("testserver",),
                        abc_tools=str(yue / "skills/yue2-music/scripts/abc_tools.py"))
        app = create_app(config)
        with TestClient(app) as client:
            queue = app.state.queue
            assert queue.ready.wait(15), list(queue.logs)
            for name, original in inputs:
                result = client.post("/api/covers/upload", params={"filename": name}, content=original,
                                     headers={"Content-Type": "application/octet-stream"})
                assert result.status_code == 201, result.text
                cover = result.json()
                assert client.get(cover["files"]["original"]).content == original
                for mode in ("full", "melody"):
                    preview = client.post(f"/api/covers/{cover['id']}/prepare",
                                          json={"abc": cover["abc"], "cot": mode})
                    assert preview.status_code == 200, preview.text
                    assert preview.json()["validation"]["match"]
                    if mode == "melody":
                        assert preview.json()["validation"]["used_chords"] == 0
            result = client.post(f"/api/covers/{cover['id']}/generate", json={
                "abc": cover["abc"], "cot": "full", "revision": 0, "reviewed": True,
                "style": "Test", "lyrics": "Test", "submission_key": uuid.uuid4().hex})
            assert result.status_code == 202, result.text
            song = result.json()["jobs"][0]["id"]
            for _ in range(100):
                detail = client.get(f"/api/jobs/{song}").json()
                if detail["status"] not in ("queued", "running"):
                    break
                time.sleep(.05)
            assert detail["status"] == "completed", detail
            bar = 26 if ace else 1
            export = client.post("/api/midi/exports", json={"job_id": song, "start_bar": bar, "end_bar": bar})
            assert export.status_code == 202, export.text
            metadata = export.json()["metadata"]
            version = metadata["version_id"]
            midi = client.get(f"/api/midi/exports/{export.json()['export_id']}/files/mid")
            assert midi.is_success
            uploaded = client.post("/api/midi/imports", params={"filename": "譜面 編集.mid"}, content=midi.content,
                                   headers={"Content-Type": "application/octet-stream"})
            assert uploaded.status_code == 202, uploaded.text
            url = f"/api/midi/imports/{uploaded.json()['import_id']}"
            preview = client.post(url + "/preview", json={"target_song_id": song, "target_version_id": version,
                                  "voice_map": {"Vocal": 1, "Ins": 2}, "start_bar": bar, "end_bar": bar})
            assert preview.is_success, preview.text
            saved = client.post(url + "/save", json={"preview_token": preview.json()["preview_token"],
                                "expected_version_id": version, "confirmed": True})
            assert saved.is_success, saved.text

            motif_id = uuid.uuid4().hex
            rev = config.data_dir / "motifs" / motif_id / "revisions/0"
            (rev / "base_plan").mkdir(parents=True)
            (rev / "base_plan/score.abc").write_bytes(native)
            (rev / "motif_score.abc").write_bytes((yue / "examples/melody.abc").read_bytes())
            queue.store.save_motif({"id": motif_id, "revision": 0, "source": {"filename": "fixture.wav"},
                                   "conditions": {"title": "Test", "style": "Test", "lyrics": "Test"},
                                   "stage": {"plan": {"status": "awaiting_review"}}})
            url = f"/api/motifs/{motif_id}"
            prepared = client.post(url + "/prepare", json={"expected_revision": 0, "section": "chorus"})
            assert prepared.is_success, prepared.text
            edited = client.get(prepared.json()["files"]["edited"])
            assert edited.is_success
            review = client.post(url + "/review", json={"expected_revision": 0, "confirmation": True,
                                 "edited_sha256": hashlib.sha256(edited.content).hexdigest()})
            assert review.is_success, review.text


if __name__ == "__main__":
    smoke(Path(sys.argv[1]).resolve(), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print("OK: native/optional ACE ABC, Cover test job and history, MIDI export/import/save, Motif prepare/review")
