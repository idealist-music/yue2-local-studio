"""GPU/network-free installer checks using only temporary directories."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import setup_assistant as setup


class RecordingInstaller(setup.Installer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.commands = []
        self.fail_once = False

    def confirm(self, *args):
        return True

    def execute(self, command, *, cwd=None):
        self.commands.append((command, cwd))
        if self.fail_once:
            self.fail_once = False
            raise subprocess.CalledProcessError(1, command)


class SetupAssistantTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="studio-setup-")
        self.root = Path(self.temp.name)
        self.app = self.root / "app"
        self.app.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def model(self, path, *, merged=False):
        path.mkdir(parents=True)
        (path / "config.json").write_text(json.dumps({"weights_format": "merged" if merged else "adapter"}))
        (path / "model.safetensors").write_bytes(b"test only")

    def test_doctor_does_not_create_or_change_files(self):
        config = self.app / "config.local.json"
        config.write_text('{"python":"/missing/venv/bin/python","model":"m-a-p/YuE2-3B"}')
        before = sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))
        with patch.object(setup, "ffmpeg_probe", return_value={"path": "/usr/bin/ffmpeg", "on_path": None,
                                                                "version": None, "libraries": None, "ok": False}):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                result = setup.report(self.app, config)
        after = sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))
        self.assertEqual(before, after)
        self.assertFalse(result["normal"])
        self.assertIn("MISSING", output.getvalue())

    def test_existing_yue_checkout_venv_and_models_are_reused(self):
        external = self.root / "external"
        yue = external / "YuE"
        helper = yue / "skills/yue2-music/scripts/abc_tools.py"
        helper.parent.mkdir(parents=True)
        helper.write_text("# test helper\n")
        (yue / "pyproject.toml").write_text('[project]\nname="yue2-infer"\n')
        python = setup.venv_executable(yue / "venv")
        python.parent.mkdir(parents=True)
        python.write_text("test")
        self.model(external / "YuE2-3B")
        self.model(external / "YuE2-Vae")
        config = self.app / "config.local.json"
        config.write_text(json.dumps({"python": str(python), "model": str(external / "YuE2-3B"),
                                      "vae": str(external / "YuE2-Vae")}))
        installer = RecordingInstaller(self.app, config, external)
        def no_confirmation(*args):
            raise AssertionError("existing environment must not be changed")
        installer.confirm = no_confirmation
        runtime = {"version": "0.1.6", "module": "/test/yue2/pipeline.py",
                   "runtime_sha256": "test", "checkout_matches": False}
        with patch.object(setup, "python_probe", return_value={"python": [3, 10, 12], "packages": {"yue2-infer": "0.1.6"}}), \
             patch.object(setup, "probe", return_value=(runtime, runtime["module"])):
            self.assertEqual(installer.yue_stage(), python)
        self.assertEqual(installer.commands, [])
        self.assertEqual(Path(installer.proposals["abc_tools"]), helper)
        self.assertEqual(installer.proposals["model"], str(external / "YuE2-3B"))
        with patch.object(setup, "python_probe", return_value={"python": [3, 10, 12], "packages": {"yue2-infer": "0.1.6"}}), \
             patch.object(setup, "probe", return_value=(None, "missing API")):
            with self.assertRaisesRegex(RuntimeError, "worker API check failed"):
                installer.yue_stage()
        self.assertEqual(installer.commands, [])

    def test_clone_uses_only_official_yue_source_and_external_destination(self):
        external = self.root / "external"
        installer = RecordingInstaller(self.app, external=external)
        def fake_clone(command, *, cwd=None):
            installer.commands.append((command, cwd))
            if command[1] != "clone":
                return
            candidate = Path(command[-1])
            (candidate / "skills/yue2-music/scripts").mkdir(parents=True)
            (candidate / "pyproject.toml").write_text("[project]\n")
            (candidate / "skills/yue2-music/scripts/abc_tools.py").write_text("# test\n")
        installer.execute = fake_clone
        # The test does not install packages or download models.
        def choose(source, target, size, action):
            return "git clone" in action
        installer.confirm = choose
        with patch.object(setup.shutil, "which", return_value="/usr/bin/git"):
            self.assertIsNone(installer.yue_stage())
        command, _ = installer.commands[0]
        self.assertEqual(command[:3], ["git", "clone", "--no-checkout" if setup.WINDOWS else "--depth"])
        self.assertEqual(command[-2], setup.YUE_URL)
        if setup.WINDOWS:
            self.assertEqual(installer.commands[1][0][-1], setup.YUE_WINDOWS_COMMIT)
        self.assertTrue((external / "YuE" / "skills/yue2-music/scripts/abc_tools.py").exists())

    def test_existing_sheet_model_and_separate_venv_are_reused(self):
        external = self.root / "external"
        model = external / "SheetSage2-standalone"
        self.model(model, merged=True)
        source = external / "SheetSage2"
        source.mkdir()
        (source / "__init__.py").write_text("")
        (source / "modeling_sheetsage2.py").write_text("# test\n")
        python = setup.venv_executable(external / "sheet-venv")
        python.parent.mkdir(parents=True)
        python.write_text("test")
        yue_python = external / "YuE/venv/bin/python"
        config = self.app / "config.local.json"
        config.write_text(json.dumps({"python": str(yue_python), "sheetsage_python": str(python),
                                      "sheetsage_model": str(model)}))
        installer = RecordingInstaller(self.app, config, external)
        installer.confirm = lambda *args: (_ for _ in ()).throw(AssertionError("unexpected installation"))
        with patch.object(setup, "python_probe", return_value={"python": [3, 10, 12], "packages": {}}), \
             patch.object(setup, "sheet_import_probe", return_value=(True, "OK")):
            self.assertEqual(installer.sheet_stage(), python)
        self.assertEqual(installer.commands, [])
        self.assertEqual(installer.proposals["sheetsage_model"], str(model))

    def test_interrupted_download_resumes_without_removing_partial_files(self):
        installer = RecordingInstaller(self.app, external=self.root / "external")
        target = installer.external / "SheetSage2"
        target.mkdir(parents=True)
        (target / "config.json").write_text("{}")
        hf = installer.external / "venv/bin/hf"
        installer.fail_once = True
        with self.assertRaises(RuntimeError):
            installer.download(hf, setup.SHEET_REPO, setup.SHEET_REV, target, "0.25 GiB")
        self.assertTrue((target / "config.json").exists())
        def finish_download(command, *, cwd=None):
            installer.commands.append((command, cwd))
            (target / "model.safetensors").write_bytes(b"test only")
        installer.execute = finish_download
        self.assertTrue(installer.download(hf, setup.SHEET_REPO, setup.SHEET_REV, target, "0.25 GiB"))
        self.assertEqual(len(installer.commands), 2)
        self.assertTrue((target / "config.json").exists())

    def test_incomplete_venv_can_resume_after_confirmation(self):
        installer = RecordingInstaller(self.app, external=self.root / "external")
        venv = installer.external / "yue-venv"
        venv.mkdir(parents=True)
        (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
        def complete_venv(command, *, cwd=None):
            installer.commands.append((command, cwd))
            exe = setup.venv_executable(venv)
            exe.parent.mkdir()
            exe.write_text("test")
        installer.execute = complete_venv
        with patch.object(setup.shutil, "which", return_value="/usr/bin/python3"):
            self.assertEqual(installer.venv(venv, "python3", "test"), setup.venv_executable(venv))
            self.assertEqual(installer.venv(venv, "python3", "test"), setup.venv_executable(venv))
        self.assertEqual(len(installer.commands), 1)

    def test_existing_config_is_preserved(self):
        config = self.app / "config.local.json"
        original = '{"python":"/my/existing/python","port":7860}\n'
        config.write_text(original)
        installer = RecordingInstaller(self.app, config, self.root / "external")
        installer.proposals["python"] = "/suggested/python"
        with contextlib.redirect_stdout(io.StringIO()):
            installer.config_stage()
        self.assertEqual(config.read_text(), original)

    def test_confirmed_config_update_backs_up_and_keeps_other_settings(self):
        config = self.app / "config.local.json"
        original = b'{"port": 7861, "data_dir": "library", "sheetsage_model": null}\n'
        config.write_bytes(original)
        installer = RecordingInstaller(self.app, config, self.root / "external", update_config=True)
        installer.proposals["sheetsage_model"] = str(self.root / "external" / "new model")
        installer.config_stage()
        self.assertEqual(next(self.app.glob("config.local.json.*.bak")).read_bytes(), original)
        saved = json.loads(config.read_text(encoding="utf-8"))
        self.assertEqual(saved["port"], 7861)
        self.assertEqual(saved["data_dir"], "library")
        self.assertEqual(saved["sheetsage_model"], installer.proposals["sheetsage_model"])

    def test_exact_revision_in_existing_hf_cache_is_reused(self):
        cache = self.root / "hf-cache"
        model = cache / "models--m-a-p--YuE2-3B" / "snapshots" / setup.YUE_MODEL[1]
        self.model(model)
        with patch.dict(os.environ, {"HUGGINGFACE_HUB_CACHE": str(cache)}):
            self.assertTrue(setup.yue_model_ready(setup.YUE_MODEL[0], *setup.YUE_MODEL))
            self.assertFalse(setup.yue_model_ready(setup.YUE_MODEL[0], setup.YUE_MODEL[0], "wrong-revision"))

    def test_out_of_range_anyio_is_not_reused(self):
        self.assertTrue(setup.version_below("4.9.0", (4, 10)))
        self.assertFalse(setup.version_below("4.10.0", (4, 10)))
        self.assertFalse(setup.version_below("unreadable", (4, 10)))

    def test_cuda_local_versions_match_official_package_pins(self):
        self.assertTrue(setup.matches_pin("2.8.0+cu126", "2.8.0"))
        self.assertTrue(setup.matches_pin("2.10.0+cu128", "2.10.0"))
        self.assertFalse(setup.matches_pin("2.7.0+cu126", "2.8.0"))

    def test_sheet_pins_report_seeded_setuptools_for_confirmed_reconciliation(self):
        changes = setup.pinned_package_changes(
            {"setuptools": "59.6.0", "torch": "2.8.0+cu126"},
            {"setuptools": "78.1.1", "torch": "2.8.0"},
        )
        self.assertEqual(changes, {"setuptools": ("59.6.0", "78.1.1")})
        self.assertEqual(setup.pinned_package_changes({}, {"torch": "2.8.0"}),
                         {"torch": (None, "2.8.0")})

    def test_sheet_stage_confirms_seeded_setuptools_reconciliation(self):
        external = self.root / "external"
        venv = external / "sheet-venv"
        python = setup.venv_executable(venv)
        hf = setup.venv_executable(venv, "hf")
        python.parent.mkdir(parents=True)
        python.write_text("test")
        hf.write_text("test")
        source = external / "SheetSage2"
        source.mkdir(parents=True)
        (source / "__init__.py").write_text("")
        (source / "modeling_sheetsage2.py").write_text("# test\n")
        (source / "requirements.txt").write_text(
            "torch==2.8.0\ntorchaudio==2.8.0\ntransformers==4.45.2\n"
            "huggingface-hub==0.36.0\nsafetensors==0.5.3\nnumpy==1.24.3\n"
            "scipy==1.13.1\nmir_eval==0.8.2\npretty_midi==0.2.10\n"
            "mido==1.3.3\nsetuptools==78.1.1\n")
        mert = external / "MERT-v2-FullSong"
        mert.mkdir()
        for snapshot in (source, mert):
            (snapshot / "config.json").write_text("{}")
            (snapshot / "model.safetensors").write_bytes(b"test only")
        config = self.app / "config.local.json"
        config.write_text(json.dumps({"python": str(external / "YuE/venv/bin/python"),
                                      "sheetsage_python": str(python)}))
        installer = RecordingInstaller(self.app, config, external)
        confirmations = []
        def confirm(source_text, target, size, action):
            confirmations.append(action)
            return not action.startswith("merge MERT parent")
        installer.confirm = confirm
        probe = {"python": [3, 10, 12], "packages": {"huggingface-hub": "0.36.0", "setuptools": "59.6.0"}}
        with patch.object(setup.shutil, "which", return_value="/usr/bin/python3.11"), \
             patch.object(setup, "python_probe", return_value=probe), \
             patch.object(setup, "sheet_import_probe", return_value=(True, "OK")):
            self.assertIsNone(installer.sheet_stage())
        self.assertTrue(any("replace setuptools 59.6.0 with pinned 78.1.1" in item for item in confirmations))
        pip_commands = [command for command, _ in installer.commands if command[1:3] == ["-m", "pip"]]
        self.assertEqual(len(pip_commands), 2)
        self.assertIn("requirements.txt", pip_commands[-1][-1])

    def test_system_destinations_are_refused(self):
        system = Path(os.environ["SystemRoot"]) if setup.WINDOWS else Path("/usr")
        with self.assertRaises(RuntimeError):
            setup.Installer(self.app, external=system / "yue-test")
        with self.assertRaises(RuntimeError):
            setup.protect_write_target(system / "yue-test.json")
        self.assertEqual(setup.protect_write_target(self.root / "external"), self.root / "external")


if __name__ == "__main__":
    unittest.main()
