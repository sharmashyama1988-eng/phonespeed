"""17_app_manager.py — Interactive package manager: search, enable/disable, bucket, usage & compile."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
from adb_core import AdbDevice

# Reuse NEVER_TOUCH guardlist from 03_debloat.py
_spec = importlib.util.spec_from_file_location("debloat", Path(__file__).parent / "03_debloat.py")
_mod = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(_mod)
NEVER_TOUCH = _mod.NEVER_TOUCH

HEAVY_BG_CANDIDATES = [
    "com.netflix.mediaclient", "in.startv.hotstar", "com.amazon.avod.thirdpartyclient",
    "in.amazon.mShop.android.shopping", "com.flipkart.android", "com.zeptoconsumerapp",
    "com.grofers.customerapp", "com.bigbasket.mobileapp", "in.swiggy.android",
    "in.swiggy.android.toing", "com.application.zomato", "com.application.zomato.district",
    "in.burgerking.android", "com.Dominos", "com.licious", "com.olacabs.customer",
    "com.rapido.passenger", "com.nobroker.app", "com.reglobe.cashify", "com.myairtelapp",
]


def main() -> None:
    ap = argparse.ArgumentParser(description="Safe Android package, bucket, usage & dexopt manager.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--list-disabled", action="store_true")
    ap.add_argument("--list-3rd", action="store_true")
    ap.add_argument("--search", default=None)
    ap.add_argument("--usage", default=None)
    ap.add_argument("--enable", default=None)
    ap.add_argument("--disable", default=None)
    ap.add_argument("--unsuspend", default=None)
    ap.add_argument("--bucket", nargs=2, metavar=("PKG", "BUCKET"))
    ap.add_argument("--compile", nargs=2, metavar=("PKG", "MODE"))
    ap.add_argument("--restrict-heavy", action="store_true", help="Put heavy shopping/food/OTT apps into restricted bucket")
    args = ap.parse_args()

    dev = AdbDevice(serial=args.serial)
    if args.list_disabled:
        pkgs = sorted(dev.list_packages("-d"))
        print(f"Disabled packages ({len(pkgs)}):")
        for p in pkgs:
            print(" ", p)
    elif args.list_3rd:
        pkgs = sorted(dev.list_packages("-3"))
        print(f"3rd-party packages ({len(pkgs)}):")
        for p in pkgs:
            print(" ", p)
    elif args.search:
        hits = sorted(p for p in dev.list_packages() if args.search.lower() in p.lower())
        dis = dev.list_packages("-d")
        print(f"Matches for '{args.search}' ({len(hits)}):")
        for p in hits:
            print(f"  [{'DIS' if p in dis else 'EN '}] {p}")
    elif args.usage:
        print(dev.parse_usage_stats([args.usage]).get(args.usage) or "No recent usage recorded.")
    elif args.enable:
        print(dev.sh_out(f"pm enable --user 0 {args.enable}"))
        print(dev.sh_out(f"pm unsuspend --user 0 {args.enable}"))
        dev.sh(f"am set-standby-bucket {args.enable} active")
    elif args.disable:
        if args.disable in NEVER_TOUCH:
            print(f"BLOCKED: {args.disable} is in NEVER_TOUCH safety guardlist!")
            return
        print(dev.sh_out(f"pm disable-user --user 0 {args.disable}"))
    elif args.unsuspend:
        print(dev.sh_out(f"pm unsuspend --user 0 {args.unsuspend}"))
    elif args.bucket:
        pkg, bkt = args.bucket
        dev.sh(f"am set-standby-bucket {pkg} {bkt}")
        print(f"{pkg} standby bucket -> {dev.sh_out(f'am get-standby-bucket {pkg}')}")
    elif args.compile:
        pkg, mode = args.compile
        print(dev.sh_out(f"cmd package compile -m {mode} -f {pkg}", timeout=300))
    elif args.restrict_heavy:
        inst = dev.list_packages()
        cnt = 0
        for p in HEAVY_BG_CANDIDATES:
            if p in inst:
                dev.sh(f"am set-standby-bucket {p} restricted")
                print(f"  [RESTRICTED] {p}")
                cnt += 1
        print(f"Restricted {cnt} heavy non-essential apps (WhatsApp/Calls/UPI/Maps/Spotify/Snapchat untouched).")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
