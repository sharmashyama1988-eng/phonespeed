"""16_storage_forensics.py — Deep storage forensics (trash, APKs, WA Sent, disabled leftovers, F2FS)."""
from __future__ import annotations

import argparse
from adb_core import AdbDevice, fmt_gb

SAFE_DISABLED_EXT = [
    "com.realmestore.app", "com.oppo.quicksearchbox", "com.heytap.browser",
    "com.heytap.mcs", "com.nearme.gamecenter", "com.heytap.music",
]


def run(serial: str | None = None, clean: bool = False) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not clean)
    before = dev.read_df_data()
    print(f"Storage Forensics ({'CLEAN SAFE JUNK' if clean else 'READ-ONLY'}) | Free: {fmt_gb(before['free_kb'])} ({before['use_pct']} used)")

    print("\n[1] F2FS / Disk Health")
    print("  f2fsFragScore:", dev.sh_out("getprop persist.sys.oplus.f2fsFragScore") or "N/A")
    print(" ", dev.sh_out("dumpsys diskstats | grep -E 'Latency:|Recent Disk Write|Data-Free:'"))

    print("\n[2] Top /sdcard Folders (read-only)")
    print(dev.sh_out("du -sh /sdcard/DCIM /sdcard/Pictures /sdcard/Movies /sdcard/Download /sdcard/Documents /sdcard/Music /sdcard/Recordings /sdcard/Android/media/com.whatsapp /sdcard/Android/media/com.whatsapp.w4b 2>/dev/null") or "  N/A")

    print("\n[3] Recycle Bins / Thumbnails / Trash (manual review recommended)")
    print("  .thumbnails:", dev.sh_out("du -sh /sdcard/Pictures/.thumbnails /sdcard/Movies/.thumbnails 2>/dev/null") or "none")
    print("  SoundRecordRecycler:", dev.sh_out("du -sh /sdcard/.SoundRecordRecycler 2>/dev/null") or "none")
    trashed = dev.sh_out("find /sdcard/DCIM /sdcard/Download /sdcard/Pictures /sdcard/Movies -name '.trashed-*' 2>/dev/null | head -n 30")
    print(f"  .trashed-* count (first 30): {len(trashed.splitlines()) if trashed else 0}")

    print("\n[4] WhatsApp Sent / Private Breakdown (read-only)")
    wa = dev.sh_out("du -sh /sdcard/Android/media/com.whatsapp/WhatsApp/Media/* /sdcard/Android/media/com.whatsapp/accounts/*/Media/* 2>/dev/null | sort -hr | head -n 12")
    print(wa or "  N/A")

    print("\n[5] Orphaned APKs (Downloads & App Market cache)")
    print("  Downloads APKs:", dev.sh_out("find /sdcard/Download -maxdepth 2 -iname '*.apk' -o -iname '*.xapk' 2>/dev/null") or "none")
    mkt_apks = dev.sh_out("ls -lh /sdcard/Android/data/com.heytap.market/files/pkg/*.apk 2>/dev/null")
    print("  App Market cached APKs:", mkt_apks or "none")

    print("\n[6] Leftover External Android/data of Disabled Apps")
    disabled = dev.list_packages("-d")
    leftovers = []
    for p in SAFE_DISABLED_EXT:
        if p in disabled:
            sz = dev.sh_out(f"du -sh /storage/emulated/0/Android/data/{p} 2>/dev/null")
            if sz:
                leftovers.append(p)
                print(" ", sz)
    if not leftovers:
        print("  None found.")

    if clean:
        print("\n--- CLEANING 100% SAFE JUNK ONLY (NO USER MEDIA/CHATS/DOWNLOADS) ---")
        dev.sh("pm trim-caches 999999999999", timeout=180)
        dev.sh("rm -rf /sdcard/Pictures/.thumbnails/* /sdcard/Movies/.thumbnails/* 2>/dev/null || true")
        if mkt_apks:
            dev.sh("rm -f /sdcard/Android/data/com.heytap.market/files/pkg/*.apk")
        for p in leftovers:
            dev.sh(f"rm -rf /storage/emulated/0/Android/data/{p} 2>/dev/null || true")
        dev.sh("sm fstrim", timeout=120)
        after = dev.read_df_data()
        rec = (after["free_kb"] - before["free_kb"]) / 1024.0
        print(f"DONE! Free now: {fmt_gb(after['free_kb'])} ({after['use_pct']} used) | Reclaimed: {rec:.1f} MB")
        return {"before": before, "after": after, "reclaimed_mb": round(rec, 1)}

    return {"before": before, "leftovers": leftovers}


def main() -> None:
    ap = argparse.ArgumentParser(description="Deep storage forensics & safe junk hunter.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--clean", action="store_true", help="Clean caches, thumbnails, App Market APKs & disabled leftovers")
    args = ap.parse_args()
    run(serial=args.serial, clean=args.clean)


if __name__ == "__main__":
    main()
