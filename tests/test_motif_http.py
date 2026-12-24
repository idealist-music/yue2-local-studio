"""Exercise JSON binding for Motif routes with an isolated test app."""
from fractions import Fraction
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from studio.app import create_app
from studio.config import Config
from studio.motif_abc import validate


class MotifHTTPTests(unittest.TestCase):
    def test_validation_preserves_exact_rational_times_in_json(self):
        voice = SimpleNamespace(notes=[True])
        score = SimpleNamespace(voices={"Vocal": voice})
        tools = SimpleNamespace(parse_abc=lambda abc: score,
                                report=lambda score: {"keys": [(Fraction(1, 3), "C")]},
                                json_value=str)
        result = validate("fixture", SimpleNamespace(tools=lambda: tools))
        self.assertEqual(json.loads(json.dumps(result))["report"]["keys"], [["1/3", "C"]])

    def test_plan_and_prepare_receive_json_payloads(self):
        with tempfile.TemporaryDirectory(prefix="studio-motif-http-") as tmp:
            config = Config("/unused/python", "test", "test", "cpu", {}, Path(tmp),
                            engine="test", allowed_hosts=("testserver",))
            app = create_app(config)
            with TestClient(app) as client:
                queue = app.state.queue
                self.assertTrue(queue.ready.wait(5))
                queue.pause()
                motif_id = "a" * 32
                queue.store.save_motif({
                    "id": motif_id, "revision": 0, "source": {"filename": "source.wav"},
                    "conditions": {"title": "Test", "style": "Test", "lyrics": "Test"},
                    "stage": {"transcribe": {"status": "awaiting_review"},
                              "plan": {"status": "awaiting_review"}},
                })
                url = f"/api/motifs/{motif_id}"
                response = client.post(f"{url}/plan", json={
                    "expected_revision": 0, "submission_key": "b" * 32})
                self.assertEqual(response.status_code, 202, response.text)
                self.assertEqual(response.json()["job"]["task"], "motif_plan")
                with patch.object(queue.motifs, "prepare", side_effect=ValueError("invalid grid")):
                    response = client.post(f"{url}/prepare", json={
                        "expected_revision": 0, "section": "chorus", "voice": "Vocal"})
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()["detail"], "invalid grid")
