"""10_rollback.py — Universal 1-command rollback from all manifests in a backup folder."""
from __future__ import annotations

import argparse
from pathlib import Path
from adb_core import AdbDevice, load_json


def run(serial: str | None = None, backup_dir: str | None = None, apply: bool = False) -> None:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    bdir = Path(backup_dir) if backup_dir else dev.backup_dir(create=False)
    if not bdir.exists():
        raise FileNotFoundError(f"Backup directory not found: {bdir}")

    print(f"Rollback ({'APPLY' if apply else 'DRY-RUN'}) from: {bdir}")
    manifests = sorted(bdir.glob("*_manifest.json"))
    if not manifests:
        print("No *_manifest.json files found in backup dir.")
        return

    for mp in manifests:
        print(f"\n--- Processing {mp.name} ---")
        m = load_json(mp)
        for p in m.get("disabled", []) + m.get("disabled_packages", []):
            dev.sh_mut(f"pm enable --user 0 {p}")
        for p in m.get("uninstalled_u0", []) + m.get("uninstalled_user0", []):
            dev.sh_mut(f"cmd package install-existing {p}")
        for p in m.get("suspended", []):
            dev.sh_mut(f"pm unsuspend --user 0 {p}")
            dev.sh_mut(f"am set-standby-bucket {p} active")
        for ns, k, old in m.get("settings_prev", []):
            if old in ("null", "", None):
                dev.sh_mut(f"settings delete {ns} {k}")
            else:
                safe = str(old).replace("'", "'\"'\"'")
                dev.sh_mut(f"settings put {ns} {k} '{safe}'")
        if m.get("enabled_ime_prev"):
            safe = m["enabled_ime_prev"].replace("'", "'\"'\"'")
            dev.sh_mut(f"settings put secure enabled_input_methods '{safe}'")
        for ns, k, old in m.get("dc_prev", []) + m.get("device_config_prev", []):
            if old in ("null", "", None):
                dev.sh_mut(f"cmd device_config delete {ns} {k}")
            else:
                dev.sh_mut(f"cmd device_config put {ns} {k} {old}")
        for p in m.get("bg_restricted", []) + m.get("soft_restricted", []):
            dev.sh_mut(f"am set-standby-bucket {p} active")
        for p in m.get("doze_removed", []):
            dev.sh_mut(f"dumpsys deviceidle whitelist +{p}")
        for p in m.get("doze_added", []):
            dev.sh_mut(f"dumpsys deviceidle whitelist -{p}")

    print("\nRollback finished. Reboot the phone once to settle all services.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Restore settings & packages from PhoneSpeed backup manifests.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--backup-dir", default=None, help="Specific backup folder (defaults to latest for device)")
    ap.add_argument("--apply", action="store_true", help="Execute rollback (default is dry-run)")
    args = ap.parse_args()
    run(serial=args.serial, backup_dir=args.backup_dir, apply=args.apply)


if __name__ == "__main__":
    main()
