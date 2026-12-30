"""15_ram_swap_doctor.py — RAM, zRAM, NANDSwap, CMA, Kernel Slab, VM thrash & LMK doctor."""
from __future__ import annotations

import argparse
import re
from adb_core import AdbDevice, fmt_mb, save_json


def run(serial: str | None = None, apply: bool = False, max_cached: int = 16) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    bdir = dev.backup_dir()
    oem = info["oem"]
    print(f"RAM & Swap Doctor ({'APPLY' if apply else 'READ-ONLY'}) | {info['brand']} {info['model']}")

    mem = dev.read_meminfo()
    swap_used = mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)
    print("\n[1] Memory & Slab Breakdown")
    print(f"  MemTotal:     {fmt_mb(mem.get('MemTotal', 0))}")
    print(f"  MemAvailable: {fmt_mb(mem.get('MemAvailable', 0))} | MemFree: {fmt_mb(mem.get('MemFree', 0))} | Cached: {fmt_mb(mem.get('Cached', 0))}")
    print(f"  SwapUsed:     {fmt_mb(swap_used)} / {fmt_mb(mem.get('SwapTotal', 0))}")
    print(f"  Slab:         {fmt_mb(mem.get('Slab', 0))} (SUnreclaim: {fmt_mb(mem.get('SUnreclaim', 0))})")
    print(f"  CmaFree:      {fmt_mb(mem.get('CmaFree', 0))} / {fmt_mb(mem.get('CmaTotal', 0))}")

    msum = dev.sh_out("dumpsys meminfo", timeout=45)
    print("\n[2] Top 15 Processes by PSS")
    pss_lines = []
    in_pss = False
    for l in msum.splitlines():
        if "Total PSS by process:" in l:
            in_pss = True
            continue
        if in_pss:
            if not l.strip() or len(pss_lines) >= 15:
                break
            pss_lines.append(l.strip())
            print(" ", l.strip())

    # ZRAM line
    zr = next((l.strip() for l in msum.splitlines() if l.strip().startswith("ZRAM:")), "")
    if zr:
        print("\n  " + zr)

    # Storage type + NANDSwap check
    hs = dev.sh_out("ps -A | grep hybridswap")
    ns_props = dev.sh_out("getprop | grep -iE 'nandswap|ramexpand|extram|swapsize'")
    storage_type = "eMMC (SLOW!)" if "emmc" in info.get("fstab", "").lower() or "mmcblk" in dev.sh_out("df /data") else "UFS/Other"
    print(f"\n[3] Storage & RAM Expansion: storage={storage_type}, hybridswapd={'RUNNING!' if hs else 'OFF'}")
    if ns_props:
        for l in ns_props.splitlines()[:8]:
            print(" ", l)

    # VM thrash
    vm_raw = dev.sh_out("cat /proc/vmstat")
    vm = {}
    for l in vm_raw.splitlines():
        p = l.split()
        if len(p) == 2 and p[0] in ("pgmajfault", "pswpin", "pswpout", "allocstall_normal", "allocstall_movable", "compact_stall", "compact_fail"):
            vm[p[0]] = int(p[1])
    stalls = vm.get("allocstall_normal", 0) + vm.get("allocstall_movable", 0)
    print(f"\n[4] VM Thrash Counters")
    print(f"  pswpin={vm.get('pswpin', 0)*4/(1024*1024):.2f} GiB | pswpout={vm.get('pswpout', 0)*4/(1024*1024):.2f} GiB | pgmajfault={vm.get('pgmajfault', 0)}")
    print(f"  direct_allocstalls={stalls} | compact_stall={vm.get('compact_stall', 0)} (fail={vm.get('compact_fail', 0)})")

    # Exit-info LMK kills
    ei = dev.sh_out("dumpsys activity exit-info", timeout=45)
    print(f"\n[5] Recent Process Kills: LOW_MEMORY={ei.count('LOW_MEMORY')}, o-kill={ei.count('o-kill')}, EMPTY_PROCS={ei.count('TOO MANY EMPTY PROCS')}, ANR={ei.count('reason=6 (ANR)')}")

    # UI recommendation
    if hs or "nandswap]: [true]" in ns_props:
        paths = {
            "oplus": "Settings -> About device -> RAM -> RAM Expansion -> OFF -> Restart",
            "vivo": "Settings -> RAM and storage space -> RAM -> Extended RAM -> OFF -> Restart",
            "xiaomi": "Settings -> Additional settings -> Memory extension -> OFF -> Reboot",
            "samsung": "Settings -> Device care -> Memory -> RAM Plus -> OFF -> Restart",
        }
        print(f"\n  [ACTION REQUIRED] Disable RAM Expansion in UI: {paths.get(oem, 'Settings -> RAM / Memory Expansion -> OFF -> Reboot')}")

    manifest = {"settings_prev": [], "dc_prev": []}
    if apply:
        print("\n--- APPLYING RAM / LMKD / FREEZER TUNING ---")
        for ns, k, v in [
            ("global", "cached_apps_freezer", "enabled"),
            ("global", "activity_manager_constants", f"max_cached_processes={max_cached},max_phantom_processes=16"),
        ]:
            prev, cur = dev.put_setting(ns, k, v)
            manifest["settings_prev"].append([ns, k, prev])
            print(f"  [{ns}] {k}: {prev} -> {cur}")
        for ns, k, v in [
            ("activity_manager", "max_cached_processes", str(max_cached)),
            ("activity_manager", "max_phantom_processes", "16"),
            ("activity_manager", "bg_current_drain_auto_restrict_abusive_apps_enabled", "true"),
            ("lmkd_native", "thrashing_limit_critical", "100"),
        ]:
            prev = dev.sh_out(f"cmd device_config get {ns} {k}")
            manifest["dc_prev"].append([ns, k, prev])
            _, _, err = dev.sh(f"cmd device_config put {ns} {k} {v}")
            cur = dev.sh_out(f"cmd device_config get {ns} {k}")
            print(f"  [dc {ns}] {k}: {prev} -> {cur} {err if 'Exception' in err else ''}")
        save_json(bdir / "ram_doctor_manifest.json", manifest)

    return {"mem_avail_kb": mem.get("MemAvailable", 0), "swap_used_kb": swap_used, "cma_free_kb": mem.get("CmaFree", 0), "sunreclaim_kb": mem.get("SUnreclaim", 0), "hybridswap": bool(hs), "vm": vm}


def main() -> None:
    ap = argparse.ArgumentParser(description="RAM, zRAM, NANDSwap, CMA & Kernel Slab doctor.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--max-cached", type=int, default=16)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, max_cached=args.max_cached)


if __name__ == "__main__":
    main()
