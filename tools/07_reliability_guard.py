"""07_reliability_guard.py — Workday reliability, Doze, stopped=true & camera health checker/fixer."""
from __future__ import annotations

import argparse
import time
from adb_core import AdbDevice, save_json

CRITICAL_CANDIDATES = [
    "com.whatsapp", "com.whatsapp.w4b", "com.truecaller",
    "com.google.android.dialer", "com.google.android.apps.messaging",
    "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user",
    "com.kotak811mobilebankingapp.instantsavingsupiscanandpayrecharge",
    "com.snapchat.android", "com.instagram.android",
    "com.coloros.alarmclock", "com.android.deskclock",
    "com.oplus.camera", "com.android.camera",
]

DOZE_ENSURE = [
    "net.one97.paytm", "com.google.android.dialer",
    "com.google.android.apps.messaging",
    "com.kotak811mobilebankingapp.instantsavingsupiscanandpayrecharge",
]


def run(serial: str | None = None, fix: bool = False) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not fix)
    installed = dev.list_packages()
    disabled = dev.list_packages("-d")
    wl = dev.sh_out("dumpsys deviceidle whitelist")
    bdir = dev.backup_dir()

    print(f"Reliability Guard ({'CHECK+FIX' if fix else 'READ-ONLY'})")
    rows = []
    woke = []
    added_doze = []

    for pkg in CRITICAL_CANDIDATES:
        if pkg not in installed:
            continue
        if pkg in disabled:
            print(f"  [WARN-DISABLED] {pkg}")
            rows.append({"pkg": pkg, "status": "DISABLED"})
            continue
        u0 = dev.sh_out(f"dumpsys package {pkg} | grep -m 1 'User 0:'")
        stopped = "stopped=true" in u0
        suspended = "suspended=true" in u0
        bucket = dev.sh_out(f"am get-standby-bucket {pkg}")
        in_wl = f",{pkg}," in wl
        tag = "FAIL-STOPPED" if stopped else ("WARN-SUSPENDED" if suspended else "OK")
        print(f"  [{tag:14s}] {pkg:45s} bucket={bucket:3s} doze_wl={in_wl}")
        rows.append({"pkg": pkg, "stopped": stopped, "suspended": suspended, "bucket": bucket, "doze_wl": in_wl})

        if fix and stopped and pkg not in ("com.oplus.camera", "com.android.camera", "com.coloros.alarmclock", "com.android.deskclock"):
            dev.sh(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
            time.sleep(2)
            woke.append(pkg)
            print(f"    -> WOKE {pkg}")

        if fix and pkg in DOZE_ENSURE and not in_wl:
            dev.sh(f"dumpsys deviceidle whitelist +{pkg}")
            added_doze.append(pkg)
            print(f"    -> ADDED to Doze whitelist: {pkg}")

    if woke:
        dev.sh("input keyevent KEYCODE_HOME")

    print("\n--- Alarm, Camera & Crash Check ---")
    print("NEXT ALARM:", dev.sh_out("dumpsys alarm | grep -m 2 -E 'alarmclock|deskclock'") or "None found")
    print("CAMERA:", dev.sh_out("dumpsys media.camera | grep -A 2 'Active Camera Clients:'"))
    crashes = dev.sh_out("logcat -d -b crash | grep -vE 'mtk-brm-|beginning of crash' | tail -n 15")
    print("CRASHES:", crashes or "NONE!")

    if fix and added_doze:
        save_json(bdir / "reliability_manifest.json", {"doze_added": added_doze, "woke": woke})
    return {"apps": rows, "woke": woke, "doze_added": added_doze}


def main() -> None:
    ap = argparse.ArgumentParser(description="Check/fix critical call, alarm, UPI, messaging & camera health.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--fix", action="store_true", help="Wake stopped=true critical apps & add key apps to Doze whitelist")
    args = ap.parse_args()
    run(serial=args.serial, fix=args.fix)


if __name__ == "__main__":
    main()
