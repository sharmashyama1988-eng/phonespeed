"""08_user999_audit.py — Safely inspect & optionally remove empty MultiApp/App Cloner User 999."""
from __future__ import annotations

import argparse
from adb_core import AdbDevice


def run(serial: str | None = None, remove: bool = False) -> None:
    dev = AdbDevice(serial=serial, dry_run=not remove)
    users = dev.sh_out("pm list users")
    print("USERS:\n" + users)
    if "UserInfo{999:" not in users:
        print("User 999 is not present. Nothing to do.")
        return

    u999_3rd = dev.sh_out("pm list packages --user 999 -3")
    u999_du = dev.sh_out("du -sh /storage/emulated/999/* 2>/dev/null")
    u999_procs = dev.sh_out("ps -A | grep u999")

    print("\nUser 999 3rd-party cloned apps:", repr(u999_3rd))
    print("User 999 storage:\n" + (u999_du or "  (empty)"))
    print("User 999 active processes:\n" + (u999_procs or "  (none)"))

    if u999_3rd.strip():
        print("\nABORT: Cloned 3rd-party apps exist in User 999! Do NOT remove automatically.")
        return

    if not remove:
        print("\nUser 999 appears EMPTY of cloned apps. Re-run with --remove to delete it (irreversible).")
        return

    print("\nStopping & removing empty User 999...")
    dev.sh("am stop-user -f 999")
    rc, out, err = dev.sh("pm remove-user 999")
    print(f"rc={rc} out={out} err={err}")
    print("USERS NOW:\n" + dev.sh_out("pm list users"))
    print("Note: reboot once to clear any remaining u999 system processes.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Inspect and safely remove empty MultiApp User 999.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--remove", action="store_true", help="Actually remove User 999 if 100% empty")
    args = ap.parse_args()
    run(serial=args.serial, remove=args.remove)


if __name__ == "__main__":
    main()
