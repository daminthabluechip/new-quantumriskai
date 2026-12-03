"""Code identity, dependencies and hardware for a manifest.

Nothing here records a user name, machine name, home folder or absolute path.
"""

import hashlib
import json
import os
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from quantumrisk import __version__
from quantumrisk.core import EngineValidationError

SOURCE_ROOT = Path(__file__).resolve().parents[2]  # engine/src
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
REQUIREMENT_FILES = ("backend/requirements.txt", "backend/requirements-dev.txt")
CPUINFO = Path("/proc/cpuinfo")  # Linux only
THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def sha256_json(value: object) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalised_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def source_fingerprint(source_root: Path = SOURCE_ROOT) -> str:
    """SHA-256 over every engine source file (relative name and content, line endings normalised)."""
    files = sorted((source_root / "quantumrisk").rglob("*.py"), key=lambda p: p.relative_to(source_root).as_posix())
    if not files:
        raise EngineValidationError("source", "no engine source files were found")
    digest = hashlib.sha256()
    for path in files:
        name = path.relative_to(source_root).as_posix().encode()
        content = _normalised_bytes(path)
        digest.update(len(name).to_bytes(8, "big") + name + len(content).to_bytes(8, "big") + content)
    return digest.hexdigest()


def _git(repository: Path, *arguments: str) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repository), *arguments], capture_output=True, text=True, check=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise EngineValidationError("git", f"the commit could not be read ({type(error).__name__})") from error
    return completed.stdout.strip()


def git_state(repository: Path = REPOSITORY_ROOT) -> dict:
    return {
        "commit": _git(repository, "rev-parse", "--verify", "HEAD"),
        "uncommitted_changes": bool(_git(repository, "status", "--porcelain")),
    }


def installed_packages() -> list[str]:
    return sorted({f"{d.metadata['Name'].lower()}=={d.version}" for d in metadata.distributions()})


def code_identity(repository: Path = REPOSITORY_ROOT) -> dict:
    requirements = {}
    for name in REQUIREMENT_FILES:
        path = repository / name
        requirements[name] = hashlib.sha256(_normalised_bytes(path)).hexdigest() if path.is_file() else "missing"
    packages = installed_packages()
    return {
        **git_state(repository),
        "source_fingerprint": source_fingerprint(),
        "package_version": __version__,
        "requirement_file_hashes": requirements,
        "installed_packages": packages,
        "installed_packages_hash": sha256_json(packages),
        "lock_file": None,
        "lock_note": "No lock file exists. The requirement files pin direct dependencies only.",
    }


def _cpu_name() -> str:
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
    for block in _cpuinfo_blocks():
        if block.get("model name"):
            return block["model name"]
    return platform.processor() or "unknown"


def _cpuinfo_blocks() -> list[dict[str, str]]:
    """One dictionary per processor listed by Linux; empty where the file cannot be read."""
    try:
        text = CPUINFO.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    blocks = []
    for part in text.split("\n\n"):
        pairs = (line.split(":", 1) for line in part.splitlines() if ":" in line)
        blocks.append({key.strip(): value.strip() for key, value in pairs})
    return blocks


def _linux_physical_cores() -> int | None:
    """Distinct (package, core) pairs, or None where Linux does not say."""
    cores = {(b["physical id"], b["core id"]) for b in _cpuinfo_blocks() if "physical id" in b and "core id" in b}
    return len(cores) or None


def _physical_cores() -> int | None:
    if sys.platform != "win32":
        return _linux_physical_cores()
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    function = kernel32.GetLogicalProcessorInformationEx
    function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    length = wintypes.DWORD(0)
    function(0, None, ctypes.byref(length))  # 0 = one record per physical core; first call gives the size
    buffer = ctypes.create_string_buffer(length.value)
    if not function(0, buffer, ctypes.byref(length)):
        return None
    cores, offset = 0, 0
    while offset < length.value:
        offset += int.from_bytes(buffer.raw[offset + 4 : offset + 8], "little")  # each record states its size
        cores += 1
    return cores


def _sysconf_memory_bytes() -> int | None:
    """Memory of the machine (inside a container: of the host, not the container limit)."""
    try:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        return None
    return total if total > 0 else None


def _total_memory_bytes() -> int | None:
    if sys.platform != "win32":
        return _sysconf_memory_bytes()
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in ("total", "free", "total_page", "free_page", "total_virtual",
                                                    "free_virtual", "free_extended")
        ]

    status = Status()
    status.length = ctypes.sizeof(status)
    return int(status.total) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None


def hardware() -> dict:
    return {
        "cpu": _cpu_name(),
        "physical_cores": _physical_cores(),
        "logical_processors": os.cpu_count(),
        "total_memory_bytes": _total_memory_bytes(),
        "gpu": "not used",
        "operating_system": platform.platform(),
        "machine_architecture": platform.machine(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
    }


def thread_settings(environment: dict | None = None) -> dict:
    source = os.environ if environment is None else environment
    return {name: source.get(name) for name in THREAD_VARIABLES}
