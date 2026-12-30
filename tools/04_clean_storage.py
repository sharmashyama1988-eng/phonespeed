"""04_clean_storage.py — Zero-data-loss cache purge, disabled-app leftover cleanup & fstrim."""
from __future__ import annotations

import argparse
from adb_core import AdbDevice, fmt_gb

HEAVY_CACHE_PKGS = [
    "com.android.chrome", "com.google.android.youtube", "com.instagram.android",
    "com.vivo.browser", "com.yozo.vivo.office", "com.heytap.market",
    "com.heytap.browser", "com.android.vending", "com.application.zomato",
]

SAFE_DISABLED_CLEAN = [
    "com.oppo.quicksearchbox", "com.heytap.browser", "com.android.traceur",
    "com.oplus.postmanservice", "com.coloros.weather2", "com.realmestore.app",
    "com.heytap.mcs", "com.taboola.scoop", "com.heytap.accessory",
    "com.heytap.mydevices", "com.nearme.gamecenter", "com.google.android.apps.wellbeing",
    "com.oplus.statistics.rom", "com.heytap.music", "com.facebook.system",
    "com.coloros.operationManual",
]


def run(serial: str | None = None, apply: bool = False, clean_disabled: bool = False, remove_stale_apks: bool = False) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    before = dev.read_df_data()
    print(f"Storage Clean ({'APPLY' if apply else 'DRY-RUN'}) | BEFORE free: {fmt_gb(before['free_kb'])} ({before['use_pct']} used)")

    # 1. Trim all reclaimable app caches
    print("\n[1] App cache trim (pm trim-caches)")
    dev.sh_mut("pm trim-caches 999999999999", timeout=180)

    # 2. Clear external cache directories of heavy apps (never deletes user data/logins!)
    print("\n[2] Heavy external cache directories")
    for pkg in HEAVY_CACHE_PKGS:
        dev.sh_mut(f"rm -rf /sdcard/Android/data/{pkg}/cache/* 2>/dev/null || true")

    # 3. Optional: leftover data of verified already-disabled non-sensitive bloatware
    if clean_disabled:
        print("\n[3] Disabled-app leftovers (skipping GPay/Cloud/Setup/Restore)")
        disabled = dev.list_packages("-d")
        for pkg in SAFE_DISABLED_CLEAN:
            if pkg in disabled:
                rc, out, err = dev.sh_mut(f"pm clear --user 0 {pkg}")
                if apply and "SecurityException" in (out + err):
                    print(f"  [SKIPPED by Android] {pkg}: CLEAR_APP_USER_DATA denied")
                dev.sh_mut(f"rm -rf /storage/emulated/0/Android/data/{pkg} 2>/dev/null || true")

    # 4. Inspect stale App Market APK installers
    print("\n[4] Stale App Market APK installers")
    apks = dev.sh_out("ls -lh /storage/emulated/0/Android/data/com.heytap.market/files/pkg/*.apk 2>/dev/null")
    if apks:
        print(apks)
        if remove_stale_apks:
            dev.sh_mut("rm -f /storage/emulated/0/Android/data/com.heytap.market/files/pkg/*.apk")
    else:
        print("  None found.")

    # 5. Read-only overview of largest /sdcard folders (NEVER auto-deleted!)
    print("\n[5] Largest /sdcard folders (read-only audit)")
    print(dev.sh_out("du -sh /sdcard/DCIM /sdcard/Pictures /sdcard/Movies /sdcard/Download /sdcard/Android/media/com.whatsapp 2>/dev/null") or "  N/A")

    # 6. Run NAND TRIM
    print("\n[6] FSTRIM")
    rc, out, err = dev.sh_mut("sm fstrim", timeout=120)
    print(f"  sm fstrim rc={rc} {out or err}")

    after = dev.read_df_data()
    reclaimed_mb = (after["free_kb"] - before["free_kb"]) / 1024.0
    print(f"\nAFTER free: {fmt_gb(after['free_kb'])} ({after['use_pct']} used) | NET RECLAIMED: {reclaimed_mb:.1f} MB ({reclaimed_mb/1024:.2f} GB)")
    return {"before": before, "after": after, "reclaimed_mb": round(reclaimed_mb, 1)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Safe Android cache purge, disabled-app cleanup & fstrim.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--clean-disabled", action="store_true", help="Clean leftovers of verified disabled bloatware")
    ap.add_argument("--remove-stale-apks", action="store_true", help="Delete cached APKs inside App Market pkg folder")
    ap.add_argument("--apply", action="store_true", help="Execute changes (default is dry-run)")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, clean_disabled=args.clean_disabled, remove_stale_apks=args.remove_stale_apks)


if __name__ == "__main__":
    main()
