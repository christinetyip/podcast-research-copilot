"""Register the native messaging host for this unpacked extension on macOS."""

import base64
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from copilot import llama_cpp

ROOT = Path(__file__).resolve().parent
HOST = "local.podcast.research"


def extension_id():
    key = json.loads((ROOT / "extension/manifest.json").read_text())["key"]
    prefix = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return "".join(chr(97 + int(digit, 16)) for digit in prefix)


def command(*, offline):
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("Install uv before registering the native bridge.")
    return [
        uv,
        "run",
        *(["--offline"] if offline else []),
        "--script",
        str(ROOT / "host.py"),
    ]


def prepare(*, offline=False):
    """Populate uv's cache from the host's pinned script dependencies."""
    with tempfile.TemporaryDirectory(prefix="continuous-setup-") as temp:
        env = dict(os.environ, PODCAST_HOME=temp)
        env.pop("FLINT_LAUNCHER", None)
        subprocess.run(
            command(offline=offline), stdin=subprocess.DEVNULL, env=env, check=True
        )


def register(directory, profile):
    directory, profile = Path(directory).resolve(), Path(profile).resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = directory / (HOST + ".json")
    wrapper = profile / "chrome-bridge"
    if manifest.exists() and json.loads(manifest.read_text()).get("path") != str(
        wrapper
    ):
        raise SystemExit("Another bridge already uses this name")
    lines = [
        "#!/bin/sh",
        "umask 077",
        "export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
        "export PODCAST_HOME=" + shlex.quote(str(profile)),
    ]
    launcher = os.environ.get("FLINT_LAUNCHER")
    config = {}
    if launcher == "llama.cpp":
        try:
            config.update(llama_cpp.settings())
        except ValueError as error:
            raise SystemExit(str(error)) from None
    elif launcher and not (Path(launcher).is_absolute() and Path(launcher).is_file()):
        raise SystemExit(
            "Set FLINT_LAUNCHER to llama.cpp or an absolute launcher file path."
        )
    if launcher:
        config["FLINT_LAUNCHER"] = launcher
    for name in ("FLINT_LAUNCHER", llama_cpp.PORT, llama_cpp.KEY_FILE):
        lines.append(
            f"export {name}={shlex.quote(config[name])}"
            if name in config
            else f"unset {name}"
        )
    lines.append("exec " + shlex.join(command(offline=True)) + ' "$@"')
    wrapper.write_text("\n".join(lines) + "\n")
    wrapper.chmod(0o700)
    manifest.write_text(
        json.dumps(
            {
                "name": HOST,
                "description": "Podcast Research Copilot",
                "path": str(wrapper),
                "type": "stdio",
                "allowed_origins": [f"chrome-extension://{extension_id()}/"],
            },
            indent=2,
        )
        + "\n"
    )
    manifest.chmod(0o600)
    return manifest


if __name__ == "__main__":
    os.umask(0o077)
    prepare()
    support = Path.home() / "Library/Application Support"
    path = register(
        support / "Google/Chrome/NativeMessagingHosts",
        support / "Podcast Research Copilot",
    )
    print(f"Registered {extension_id()} in {path}")
