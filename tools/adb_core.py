"""Shared zero-dependency ADB & safety utilities for PhoneSpeed."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
BACKUPS_ROOT = ROOT / "backups"

COMMON_ADB_PATHS = [
    str(ROOT / "platform-tools" / "adb.exe"),
    str(ROOT / "platform-tools" / "adb"),
    os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    os.path.expandvars(r"%ANDROID_HOME%\platform-tools\adb.exe"),
    os.path.expandvars(r"%ANDROID_SDK_ROOT%\platform-tools\adb.exe"),
    r"C:\platform-tools\adb.exe",
    r"C:\adb\adb.exe",
    "/usr/bin/adb",
    "/opt/homebrew/bin/adb",
]


def find_adb() -> str:
    which = shutil.which("adb")
    if which:
        return which
    for p in COMMON_ADB_PATHS:
        if p and Path(p).exists():
            return str(Path(p))
    raise FileNotFoundError(
        "adb not found in PATH or common SDK locations. Install Android platform-tools."
    )


class AdbDevice:
    def __init__(self, serial: str | None = None, dry_run: bool = False):
        self.adb_path = find_adb()
        self.serial = serial or self._pick_device()
        self.dry_run = dry_run
        self._info_cache: dict[str, str] | None = None

    def _run_raw(self, args: list[str], timeout: int = 60) -> tuple[int, str, str]:
        res = subprocess.run(
            [self.adb_path, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()

    @staticmethod
    def list_devices() -> list[dict[str, str]]:
        adb_path = find_adb()
        res = subprocess.run(
            [adb_path, "devices", "-l"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        devices: list[dict[str, str]] = []
        for line in res.stdout.splitlines()[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            serial, state = parts[0], parts[1] if len(parts) > 1 else "unknown"
            meta = {"serial": serial, "state": state}
            for token in parts[2:]:
                if ":" in token:
                    k, v = token.split(":", 1)
                    meta[k] = v
            devices.append(meta)
        return devices

    def _pick_device(self) -> str:
        devs = self.list_devices()
        ready = [d for d in devs if d["state"] == "device"]
        if len(ready) == 1:
            return ready[0]["serial"]
        if not devs:
            raise RuntimeError("No Android device detected. Check USB cable & USB Debugging.")
        if not ready:
            states = ", ".join(f"{d['serial']} ({d['state']})" for d in devs)
            raise RuntimeError(f"Device not authorized/ready: {states}. Accept prompt on phone.")
        names = ", ".join(f"{d['serial']} ({d.get('model', '?')})" for d in ready)
        raise RuntimeError(f"Multiple devices connected: {names}. Pass --serial <SERIAL>.")

    def adb(self, *args: str, timeout: int = 60) -> tuple[int, str, str]:
        return self._run_raw(["-s", self.serial, *args], timeout=timeout)

    def sh(self, cmd: str, timeout: int = 60) -> tuple[int, str, str]:
        return self.adb("shell", cmd, timeout=timeout)

    def sh_out(self, cmd: str, timeout: int = 60) -> str:
        return self.sh(cmd, timeout=timeout)[1]

    def sh_mut(self, cmd: str, timeout: int = 60) -> tuple[int, str, str]:
        if self.dry_run:
            print(f"  [DRY-RUN] {cmd}")
            return 0, "DRY_RUN", ""
        return self.sh(cmd, timeout=timeout)

    def info(self) -> dict[str, str]:
        if self._info_cache is not None:
            return self._info_cache
        keys = {
            "brand": "ro.product.brand",
            "manufacturer": "ro.product.manufacturer",
            "model": "ro.product.model",
            "device": "ro.product.device",
            "android": "ro.build.version.release",
            "sdk": "ro.build.version.sdk",
            "display_id": "ro.build.display.id",
            "soc": "ro.soc.model",
            "platform": "ro.board.platform",
            "realme_ui": "ro.build.version.realmeui",
            "oplus_rom": "ro.build.version.oplusrom",
            "vivo_os": "ro.vivo.os.build.display.id",
            "miui": "ro.mi.os.version.name",
            "oneui": "ro.build.version.oneui",
            "fstab": "ro.boot.fstab_suffix",
            "os_type": "ro.oplus.os_type",
        }
        data = {k: self.sh_out(f"getprop {prop}") for k, prop in keys.items()}
        data["serial"] = self.serial
        data["oem"] = self.detect_oem(data)
        self._info_cache = data
        return data

    @staticmethod
    def detect_oem(info: dict[str, str]) -> str:
        b = (info.get("brand", "") + " " + info.get("manufacturer", "")).lower()
        if any(x in b for x in ("realme", "oppo", "oneplus")) or info.get("oplus_rom"):
            return "oplus"
        if any(x in b for x in ("vivo", "iqoo")) or info.get("vivo_os"):
            return "vivo"
        if any(x in b for x in ("xiaomi", "redmi", "poco")) or info.get("miui"):
            return "xiaomi"
        if "samsung" in b or info.get("oneui"):
            return "samsung"
        return "stock"

    def backup_dir(self, tag: str | None = None, create: bool = True) -> Path:
        info = self.info()
        model = re.sub(r"[^A-Za-z0-9_-]", "_", info.get("model") or "device")
        base_name = f"{model}_{self.serial}"
        if tag:
            d = BACKUPS_ROOT / f"{base_name}_{tag}"
        else:
            # Reuse latest directory for this device if present, else create timestamped
            existing = sorted(BACKUPS_ROOT.glob(f"{base_name}_*")) if BACKUPS_ROOT.exists() else []
            if existing:
                return existing[-1]
            d = BACKUPS_ROOT / f"{base_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        if create:
            d.mkdir(parents=True, exist_ok=True)
        return d

    def new_backup_dir(self) -> Path:
        return self.backup_dir(tag=datetime.now().strftime("%Y%m%d_%H%M%S"), create=True)

    def read_meminfo(self) -> dict[str, int]:
        raw = self.sh_out("cat /proc/meminfo")
        out: dict[str, int] = {}
        for line in raw.splitlines():
            m = re.match(r"^([A-Za-z0-9_()]+):\s+(\d+)", line)
            if m:
                out[m.group(1)] = int(m.group(2))
        return out

    def read_df_data(self) -> dict[str, object]:
        line = self.sh_out("df -k /data | tail -n 1")
        parts = line.split()
        if len(parts) >= 5:
            return {
                "fs": parts[0],
                "total_kb": int(parts[1]),
                "used_kb": int(parts[2]),
                "free_kb": int(parts[3]),
                "use_pct": parts[4],
                "raw": line,
            }
        return {"raw": line, "free_kb": 0, "total_kb": 0, "used_kb": 0, "use_pct": "?"}

    def list_packages(self, flag: str = "") -> set[str]:
        cmd = f"pm list packages {flag}".strip()
        out = self.sh_out(cmd, timeout=45)
        return {l.replace("package:", "").strip() for l in out.splitlines() if l.startswith("package:")}

    def get_setting(self, ns: str, key: str) -> str:
        return self.sh_out(f"settings get {ns} {key}")

    def put_setting(self, ns: str, key: str, value: str) -> tuple[str, str]:
        prev = self.get_setting(ns, key)
        if self.dry_run:
            print(f"  [DRY-RUN] settings put {ns} {key} {value!r}  (was {prev!r})")
            return prev, value
        safe_val = str(value).replace("'", "'\"'\"'")
        self.sh(f"settings put {ns} {key} '{safe_val}'")
        return prev, self.get_setting(ns, key)

    def has_usb_tethering(self) -> bool:
        out = self.sh_out("ip addr | grep -E 'rndis0|ncm0'")
        return bool(out.strip())

    def parse_usage_stats(self, packages: Iterable[str]) -> dict[str, str]:
        us = self.sh_out("dumpsys usagestats", timeout=60)
        res: dict[str, str] = {}
        for p in packages:
            used_info = ""
            for line in us.splitlines():
                if f"package={p} " in line or f"package={p}," in line:
                    mt = re.search(r'totalTimeUsed="([^"]+)"', line)
                    ml = re.search(r'lastTimeUsed="([^"]+)"', line)
                    if mt and mt.group(1) not in ("00:00", "0"):
                        used_info = f"used={mt.group(1)} last={ml.group(1) if ml else '?'}"
            res[p] = used_info
        return res


def save_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fmt_mb(kb: int) -> str:
    return f"{kb / 1024:.1f} MB"


def fmt_gb(kb: int) -> str:
    return f"{kb / (1024 * 1024):.2f} GB"


def wait_for_boot(dev: AdbDevice, timeout: int = 180) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            devs = AdbDevice.list_devices()
            if any(d["serial"] == dev.serial and d["state"] == "device" for d in devs):
                if dev.sh_out("getprop sys.boot_completed", timeout=10).strip() == "1":
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False
