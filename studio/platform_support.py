"""Filesystem and subprocess details shared by the server and installer."""
import os
from pathlib import Path
import shutil
import signal
import subprocess

WINDOWS = os.name == "nt"


def venv_executable(root, name="python"):
    return Path(root) / ("Scripts" if WINDOWS else "bin") / (name + (".exe" if WINDOWS else ""))


def lock_library(stream):
    if WINDOWS:
        import msvcrt

        # Windows can lock a byte beyond EOF. Keep the open handle until shutdown.
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def worker_group_options():
    return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}


def signal_worker(process, *, force=False):
    if process.poll() is not None:
        return
    if WINDOWS:
        # The Windows venv executable can spawn the real interpreter. Killing
        # just the launcher would leave the CUDA process and pipe handles alive.
        # Send the tree operation before a console event can exit the venv
        # launcher and orphan the interpreter. Idle workers use stdin EOF.
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
        try:
            result = subprocess.run([str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                                    capture_output=True, timeout=4)
            if result.returncode == 0 or process.poll() is not None:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
        except ProcessLookupError:
            pass


def ffmpeg_executable(configured=None, *, motif=False):
    if configured:
        return str(configured) if Path(configured).is_file() else None
    if motif and not WINDOWS and Path("/usr/bin/ffmpeg").is_file():
        return "/usr/bin/ffmpeg"
    return shutil.which("ffmpeg")


def ffmpeg_environment(env, executable):
    """Give the SheetSage2 CLI fallback and shared DLLs the selected PATH."""
    if not executable:
        return env
    directory = str(Path(executable).parent)
    return {**env, "PATH": directory + os.pathsep + env.get("PATH", os.defpath),
            "STUDIO_FFMPEG_BIN": directory}
