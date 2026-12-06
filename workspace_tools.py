"""Project files, reviewed replacements and bounded child processes on macOS."""

import asyncio
import difflib
import os
from pathlib import Path
import signal
import stat
import tempfile

LIMIT = 128 * 1024


def project_path(root, name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or ".git" in [p.casefold() for p in path.parts]:
        raise ValueError("Use a project-relative path outside Git metadata.")
    candidate = root
    for part in path.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError("Choose a path without symbolic links.")
    return candidate


def read_bytes(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Choose a regular UTF-8 file up to 128 KiB.")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT or b"\0" in data:
        raise ValueError("Choose a text file up to 128 KiB.")
    data.decode("utf-8")
    return data


def listing(path):
    if not path.is_dir():
        raise ValueError("Choose a directory.")
    from heapq import nsmallest
    entries = nsmallest(101, (p for p in path.iterdir() if p.name.casefold() != ".git"))
    names = [p.name + ("@" if p.is_symlink() else "/" if p.is_dir() else "") for p in entries[:100]]
    return "\n".join(names + (["[first 100 entries]"] if len(entries) > 100 else [])) or "(empty directory)"


def preview(path, content):
    encoded = content.encode("utf-8")
    if len(encoded) > LIMIT or any(not c.isprintable() and c not in "\n\t\r" for c in content):
        raise ValueError("Proposed text is too large or contains invisible control characters.")
    prior = read_bytes(path) if path.exists() else None
    old_text = prior.decode("utf-8") if prior is not None else ""
    if prior == encoded:
        raise ValueError("The file already has this content.")
    diff = list(difflib.unified_diff(old_text.splitlines(keepends=True), content.splitlines(keepends=True),
                                     fromfile="current", tofile="proposed"))
    return prior, "\n".join(line.rstrip("\n") for line in diff) or "(new empty file)"


def save(root, name, content, prior):
    path = project_path(root, name)
    current = read_bytes(path) if path.exists() else None
    if current != prior:
        raise ValueError("File changed since the preview. Request a new edit.")
    backup = None
    if prior is not None:
        store = Path.home() / "Library" / "Application Support" / "DeepSeek Ollama TUI" / "Backups"
        store.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=store, prefix="previous-", delete=False) as old:
            old.write(prior)
            old.flush()
            os.fsync(old.fileno())
            backup = Path(old.name)
        if backup.read_bytes() != prior:
            raise OSError("Could not verify the backup.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".builder-", delete=False) as new:
        temp = Path(new.name)
    try:
        temp.write_bytes(content.encode("utf-8"))
        if prior is None:
            os.link(temp, path)  # Fails if a file appeared after approval.
        else:
            os.chmod(temp, stat.S_IMODE(path.stat().st_mode) & 0o777)
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return f"Saved {name}" + (f"\nPrevious content saved at {backup}" if backup else "")


async def capture(argv, cwd, limit=16000, timeout=600, tail=True, include_stderr=True):
    # Child commands run with the user's filesystem permissions. Avoid passing API key variables.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "USER", "LOGNAME") if k in os.environ}
    proc = await asyncio.create_subprocess_exec(*argv, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT if include_stderr else asyncio.subprocess.DEVNULL, start_new_session=True)
    async def collect():
        buf = bytearray()
        total = 0
        while chunk := await proc.stdout.read(16384):
            total += len(chunk)
            if tail:
                buf.extend(chunk)
                if len(buf) > limit:
                    del buf[:-limit]
            elif total <= limit:
                buf.extend(chunk)
            else:
                raise ValueError("Rendered page exceeds the size limit.")
        return await proc.wait(), buf.decode("utf-8", "replace"), total > limit
    try:
        return await asyncio.wait_for(collect(), timeout)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await proc.communicate()
