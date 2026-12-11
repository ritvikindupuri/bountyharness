"""Optional external security tools with graceful fallback."""

from __future__ import annotations

import shutil
import subprocess
from typing import Iterable


def which(cmd: str) -> str | None:
    return shutil.which(cmd)


def run_lines(cmd: list[str], timeout: int = 300) -> list[str]:
    if not cmd or not which(cmd[0]):
        return []
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        return [ln.strip() for ln in out.splitlines() if ln.strip()]
    except (subprocess.TimeoutExpired, OSError):
        return []


def subfinder(domain: str) -> list[str]:
    return run_lines(["subfinder", "-d", domain, "-silent"])


def httpx_probe(urls: Iterable[str]) -> list[str]:
    if not which("httpx"):
        return list(urls)
    cmd = ["httpx", "-silent", "-status-code"]
    proc = subprocess.run(
        cmd,
        input="\n".join(urls),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    live = []
    for line in (proc.stdout or "").splitlines():
        parts = line.split()
        if parts:
            live.append(parts[0])
    return live


def nuclei_scan(url: str) -> list[str]:
    return run_lines(["nuclei", "-u", url, "-silent", "-severity", "low,medium,high,critical"])


def ffuf_dir(url: str) -> list[str]:
    if not which("ffuf"):
        return []
    return run_lines(
        [
            "ffuf",
            "-u",
            f"{url.rstrip('/')}/FUZZ",
            "-w",
            "/usr/share/seclists/Discovery/Web-Content/common.txt",
            "-mc",
            "200,301,302",
            "-s",
        ],
        timeout=120,
    )