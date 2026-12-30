"""05_dexopt_tuner.py — Smart ART/Dexopt optimizer (keep core at speed, reclaim bloat)."""
from __future__ import annotations

import argparse
import re
import time
from adb_core import AdbDevice, fmt_gb

CORE_SPEED_COMMON = {
    "android", "com.android.systemui", "com.android.launcher", "com.android.launcher3",
    "com.android.settings", "com.android.phone", "com.google.android.dialer",
    "com.google.android.inputmethod.latin", "com.google.android.providers.media.module",
    "com.snapchat.android", "com.whatsapp", "com.whatsapp.w4b",
    "com.instagram.android", "com.android.chrome",
}

CORE_SPEED_OEM = {
    "oplus": {"com.oplus.camera", "com.coloros.gallery3d", "com.oplus.games"},
    "vivo": {"com.android.camera", "com.vivo.alphacamera", "com.vivo.vivo3rdalgoservice", "com.vivo.gallery"},
    "xiaomi": {"com.android.camera", "com.miui.gallery", "com.miui.home"},
    "samsung": {"com.sec.android.app.camera", "com.sec.android.gallery3d", "com.sec.android.app.launcher"},
    "stock": {"com.google.android.GoogleCamera"},
}


def run(serial: str | None = None, mode: str = "smart", apply: bool = False) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    installed = dev.list_packages()
    disabled = dev.list_packages("-d")
    keep_speed = (CORE_SPEED_COMMON | CORE_SPEED_OEM.get(info["oem"], set())) & installed
    before = dev.read_df_data()
    print(f"Dexopt ({mode}, {'APPLY' if apply else 'DRY-RUN'}) | BEFORE free: {fmt_gb(before['free_kb'])} ({before['use_pct']} used)")

    t0 = time.time()
    compiled_core = 0
    trimmed_verify = 0
    trimmed_prof = 0

    if mode in ("smart", "keep-core"):
        print(f"\n[1] Ensuring {len(keep_speed)} core smoothness apps are at full 'speed'")
        for p in sorted(keep_speed):
            if p == "android":
                continue
            cur = dev.sh_out(f"dumpsys package {p} | grep -m 1 'arm64: \\[status='")
            if "status=speed]" in cur:
                print(f"  [OK speed] {p}")
                continue
            rc, out, err = dev.sh_mut(f"cmd package compile -m speed -f {p}", timeout=300)
            print(f"  [COMPILE speed] {p}: rc={rc} {out or err}")
            compiled_core += 1

    if mode in ("smart", "trim"):
        print("\n[2] Scanning for bloated non-essential [status=speed] [reason=cmdline] apps")
        dump = dev.sh_out("dumpsys package dexopt", timeout=90)
        if "Dexopt state:" not in dump:
            dump = dev.sh_out("dumpsys package", timeout=120)

        targets, cur_pkg = [], None
        for line in dump.splitlines():
            m = re.match(r"^\s*\[([a-zA-Z0-9_.]+)\]\s*$", line)
            if m:
                cur_pkg = m.group(1)
                continue
            if cur_pkg and "[status=speed]" in line and "[reason=cmdline]" in line:
                if cur_pkg not in keep_speed and cur_pkg not in targets:
                    targets.append(cur_pkg)

        print(f"  Found {len(targets)} non-essential apps at full speed.")
        cmds = []
        for p in targets:
            m = "verify" if p in disabled else "speed-profile"
            cmds.append(f"cmd package compile -m {m} -f {p}")
            if m == "verify":
                trimmed_verify += 1
            else:
                trimmed_prof += 1

        if apply and cmds:
            for i in range(0, len(cmds), 40):
                dev.sh("; ".join(cmds[i:i + 40]), timeout=300)
                print(f"  Batch {i // 40 + 1}/{(len(cmds) + 39) // 40} done")
            dev.sh("sm fstrim", timeout=120)
        elif not apply:
            print(f"  [DRY-RUN] Would compile {trimmed_verify} disabled->verify and {trimmed_prof} enabled->speed-profile")

    after = dev.read_df_data()
    reclaimed_mb = (after["free_kb"] - before["free_kb"]) / 1024.0
    print(f"\nDone in {time.time() - t0:.1f}s | core_compiled={compiled_core}, verify={trimmed_verify}, speed_profile={trimmed_prof}")
    print(f"AFTER free: {fmt_gb(after['free_kb'])} ({after['use_pct']} used) | NET RECLAIMED: {reclaimed_mb:.1f} MB ({reclaimed_mb/1024:.2f} GB)")
    return {"compiled_core": compiled_core, "verify": trimmed_verify, "speed_profile": trimmed_prof, "reclaimed_mb": round(reclaimed_mb, 1)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Smart ART/Dexopt optimizer.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--mode", default="smart", choices=["smart", "keep-core", "trim"])
    ap.add_argument("--apply", action="store_true", help="Execute changes (default is dry-run)")
    args = ap.parse_args()
    run(serial=args.serial, mode=args.mode, apply=args.apply)


if __name__ == "__main__":
    main()
