#!/usr/bin/env python
"""Report the local environment relevant to running MedAtlas AI.

This script never installs anything.  Missing tooling is reported as a warning.
"""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def command_version(command: list[str]) -> str:
    if not shutil.which(command[0]):
        return "not found"
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        output = (result.stdout or result.stderr).strip().splitlines()
        return output[0] if output else f"exit code {result.returncode}"
    except Exception as exc:
        return f"error: {exc}"


def memory_gb() -> float | None:
    try:
        if os.name == "nt":

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return round(status.ullTotalPhys / (1024**3), 1)
        else:
            return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024**3), 1)
    except Exception:
        return None
    return None


def nvidia_info() -> list[str]:
    if not shutil.which("nvidia-smi"):
        return ["nvidia-smi: not found (CPU mode only unless an NVIDIA driver is installed)"]
    result = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    lines = [f"NVIDIA GPU: {line.strip()}" for line in result.stdout.splitlines() if line.strip()]
    return lines or ["nvidia-smi: present but no GPU reported"]


def main() -> int:
    print("MedAtlas AI environment report")
    print("=" * 40)
    print(f"OS:            {platform.platform()}")
    print(f"Architecture:  {platform.machine()}")
    print(f"Python:        {sys.version.split()[0]} ({sys.executable})")
    print(f"Repository:    {REPO_ROOT}")
    print(f"CPU count:     {os.cpu_count()}")
    print(f"Memory:        {memory_gb()} GB")
    usage = shutil.disk_usage(REPO_ROOT)
    print(f"Disk free:     {usage.free / (1024**3):.1f} GB of {usage.total / (1024**3):.1f} GB")
    print(f"Docker:        {command_version(['docker', '--version'])}")
    print(f"Docker compose:{command_version(['docker', 'compose', 'version'])}")
    print(f"Node:          {command_version(['node', '--version'])}")
    print(f"npm:           {command_version(['npm', '--version'])}")
    print(f"Git:           {command_version(['git', '--version'])}")
    for line in nvidia_info():
        print(line)

    try:
        import onnxruntime as ort

        print(f"onnxruntime:   {ort.__version__} providers={ort.get_available_providers()}")
    except ImportError:
        print("onnxruntime:   not installed in this Python environment")

    try:
        import torch

        print(f"torch:         {torch.__version__} cuda_available={torch.cuda.is_available()}")
    except ImportError:
        print("torch:         not installed (expected outside the torch-worker image)")

    warnings = []
    if not shutil.which("docker"):
        warnings.append("Docker is not installed; use the local development workflow.")
    if usage.free < 5 * 1024**3:
        warnings.append("Less than 5 GB disk space is free.")
    if warnings:
        print("\nWarnings:")
        for warning in warnings:
            print(f" - {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
