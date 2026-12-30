"""Workstation-only Swift Qwen. Own a private, short-lived Basalt worker."""
import atexit
import hashlib
import socket
import subprocess
import time
from pathlib import Path

if __package__:
    from scripts import laif_model_backend as mb
else:  # Standalone private Site companion.
    import laif_model_backend as mb

WEIGHTS = Path(r"B:\models\swift-qwen4-35b-a3b\basalt\Swift-Qwen4-35B-A3B-NVFP4.basalt")
ENGINE = Path(r"B:\basalt\basalt-v0.12.0-windows-x64\bin\basalt.exe")
ENGINE_PIN = "71fd53d5ac831b597d670aa6fe91fd0760f8335c639d7f27a5afc88a16fcd844"
CONTEXT = 16384


class SwiftBackend(mb.LocalServerBackend):
    process = None
    stamp = None

    def close(self):
        if self.process is None:
            return
        import psutil
        root = self.process
        self.process = None
        if root.is_running():
            processes = root.children(recursive=True) + [root]
            for process in reversed(processes):
                try:
                    process.kill()
                except psutil.NoSuchProcess:
                    pass
            _, alive = psutil.wait_procs(processes, timeout=6)
            if alive:
                raise mb.BackendError("Basalt child did not stop. Check the LAIF process tree.")

    def _verify(self):
        if self.model != mb.DEFAULT_MODEL or self.weights_sha256 != mb.SWIFT_PIN:
            raise mb.BackendError("Unexpected Swift model or weights pin.")
        stamp = mb._file_stamp(WEIGHTS.stat())
        if self.stamp is None:
            with WEIGHTS.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != mb.SWIFT_PIN:
                    raise mb.BackendError("Swift weights differ from the workstation pin.")
            self.stamp = stamp
        if self.stamp != mb._file_stamp(WEIGHTS.stat()):
            raise mb.BackendError("Swift weights changed during reading.")

    def _owned(self):
        if self.process and self.process.is_running():
            for child in [self.process] + self.process.children(recursive=True):
                try:
                    if any(c.status == "LISTEN" and c.laddr == (self.host, self.port)
                           for c in child.net_connections(kind="tcp")):
                        return True
                except self.psutil.NoSuchProcess:
                    continue
        return False

    def _start(self):
        import psutil
        self.psutil = psutil
        if self.process and self.process.poll() is not None:
            self.process = None
        if self.process:
            if not self._owned():
                raise mb.BackendError("Lost the managed Basalt listener.")
            return
        with ENGINE.open("rb") as exe:
            if hashlib.file_digest(exe, "sha256").hexdigest() != ENGINE_PIN:
                raise mb.BackendError("Basalt executable differs from the workstation pin.")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.host, self.port = sock.getsockname()
        cmd = [str(ENGINE), "serve", "--host", self.host, "--port", str(self.port),
               "--model", str(WEIGHTS), "--alias", self.model, "--max-running", "1",
               "--max-context", str(CONTEXT), "--idle-unload", "30",
               "--reasoning-budget-tokens", "1536"]
        self.process = psutil.Popen(cmd, cwd=ENGINE.parent.parent, creationflags=subprocess.CREATE_NO_WINDOW,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        atexit.unregister(self.close)
        atexit.register(self.close)
        for _ in range(180):
            if self.process.poll() is not None:
                raise mb.BackendError("Managed Basalt stopped during startup.")
            if self._owned():
                return
            time.sleep(.5)
        raise mb.BackendError("Managed Basalt did not start.")

    def identity(self):
        self._verify()
        if self.options.get("num_ctx", 0) > CONTEXT:
            raise mb.BackendError("Swift context requested exceeds the configured context.")
        try:
            self._start()
        except BaseException:
            self.close()
            raise
        models = self._call("GET", "/models").get("data", [])
        if [entry.get("id") for entry in models] != [self.model]:
            raise mb.BackendError("Managed Swift alias mismatch.")
        ident = dict(backend=self.kind, runtime="Basalt", version="Basalt 0.12.0", engine_sha256=ENGINE_PIN, model=self.model,
                     model_digest=self.weights_sha256, location="local", context_length=CONTEXT,
                     identity_basis="managed Basalt file SHA-256",
                     options=dict(self.options, local_thinking=self.effort, reasoning_budget=1536,
                                  direct_answer_allowed=True, minimum_generation_budget=4096 if self.effort != "off" else 0))
        if self._identity and self._identity != ident:
            raise mb.BackendError("Managed Swift settings changed.")
        self._identity = ident
        return ident
