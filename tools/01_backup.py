"""01_backup.py — Full atomic backup of settings, packages, device_config & props."""
from __future__ import annotations

import argparse
from adb_core import AdbDevice, save_json

BACKUP_COMMANDS = {
    "settings_global.txt": "settings list global",
    "settings_system.txt": "settings list system",
    "settings_secure.txt": "settings list secure",
    "device_config.txt": "cmd device_config list",
    "packages_all.txt": "pm list packages -f",
    "packages_enabled.txt": "pm list packages -e",
    "packages_disabled.txt": "pm list packages -d",
    "packages_3rd.txt": "pm list packages -3",
    "packages_sys.txt": "pm list packages -s",
    "users.txt": "pm list users",
    "doze_whitelist.txt": "dumpsys deviceidle whitelist",
    "props.txt": "getprop",
}


def run(serial: str | None = None) -> str:
    dev = AdbDevice(serial=serial)
    info = dev.info()
    bdir = dev.new_backup_dir()
    print(f"Backing up {info['brand']} {info['model']} ({info['serial']}, OEM={info['oem']}) -> {bdir}")

    save_json(bdir / "device_info.json", info)
    for fname, cmd in BACKUP_COMMANDS.items():
        rc, out, err = dev.sh(cmd, timeout=60)
        text = out + (f"\nSTDERR:\n{err}" if err else "")
        (bdir / fname).write_text(text, encoding="utf-8")
        print(f"  [SAVED] {fname:24s} ({len(out.splitlines()):4d} lines, rc={rc})")

    print(f"\nDONE! Backup saved to: {bdir}")
    return str(bdir)


def main() -> None:
    ap = argparse.ArgumentParser(description="Create a full atomic ADB backup.")
    ap.add_argument("--serial", default=None, help="Target device serial")
    args = ap.parse_args()
    run(serial=args.serial)


if __name__ == "__main__":
    main()
