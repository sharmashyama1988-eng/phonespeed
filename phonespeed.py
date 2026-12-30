"""phonespeed.py — PhoneSpeed v2.0 Enterprise Android Extreme Optimization Console."""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

from adb_core import AdbDevice, fmt_gb, fmt_mb  # noqa: E402


def _enable_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        k32 = ctypes.windll.kernel32
        h = k32.GetStdHandle(-11)
        m = ctypes.c_uint()
        if k32.GetConsoleMode(h, ctypes.byref(m)):
            k32.SetConsoleMode(h, m.value | 0x0004)
            return True
    except Exception:
        pass
    return False


ANSI = _enable_ansi()
C = {
    "rst": "\033[0m" if ANSI else "",
    "b": "\033[1m" if ANSI else "",
    "dim": "\033[2m" if ANSI else "",
    "cyan": "\033[96m" if ANSI else "",
    "green": "\033[92m" if ANSI else "",
    "yellow": "\033[93m" if ANSI else "",
    "red": "\033[91m" if ANSI else "",
    "mag": "\033[95m" if ANSI else "",
    "white": "\033[97m" if ANSI else "",
}


def clr() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _load(filename: str):
    path = TOOLS / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def list_devices() -> list[dict[str, str]]:
    devs = AdbDevice.list_devices()
    if not devs:
        print(f"  {C['red']}No Android devices attached.{C['rst']} Enable USB Debugging & File Transfer mode.")
        return []
    for i, d in enumerate(devs, 1):
        col = C["green"] if d["state"] == "device" else C["yellow"]
        print(f"  [{i}] {C['b']}{d['serial']:18s}{C['rst']} {col}{d['state']:12s}{C['rst']} model={d.get('model', '?')} ({d.get('product', '?')})")
    return devs


def fetch_status(serial: str | None) -> tuple[str | None, dict]:
    try:
        devs = AdbDevice.list_devices()
    except Exception as e:
        return serial, {"error": str(e)}
    ready = [d for d in devs if d["state"] == "device"]
    if not ready:
        if devs:
            return serial, {"error": f"Device {devs[0]['serial']} is '{devs[0]['state']}' (accept USB prompt / toggle USB debugging)"}
        return serial, {"error": "No ADB device connected"}
    if not serial or not any(d["serial"] == serial for d in ready):
        serial = ready[0]["serial"]
    try:
        dev = AdbDevice(serial=serial)
        info = dev.info()
        mem = dev.read_meminfo()
        df = dev.read_df_data()
        bat_raw = dev.sh_out("dumpsys battery | grep -E 'level:|temperature:'")
        m_lvl = re.search(r"level:\s*(\d+)", bat_raw)
        m_tmp = re.search(r"temperature:\s*(\d+)", bat_raw)
        return serial, {
            "info": info,
            "mem_avail": fmt_mb(mem.get("MemAvailable", 0)),
            "swap_used": fmt_mb(mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)),
            "cma_free": fmt_mb(mem.get("CmaFree", 0)),
            "data_free": f"{fmt_gb(df['free_kb'])} ({df['use_pct']})",
            "bat": f"{m_lvl.group(1)}%" if m_lvl else "?",
            "bat_c": f"{int(m_tmp.group(1))/10:.1f}C" if m_tmp else "?",
            "tether": dev.has_usb_tethering(),
            "count": len(ready),
        }
    except Exception as e:
        return serial, {"error": str(e)}


def draw_header(st: dict) -> None:
    print(f"{C['cyan']}{C['b']}")
    print("  ╔══════════════════════════════════════════════════════════════════════════╗")
    print("  ║      ⚡  PHONESPEED v2.0  —  ANDROID EXTREME OPTIMIZATION SUITE  ⚡       ║")
    print("  ║     18 Specialist Tools  |  Zero-Root  |  Auto-Backup  |  HTML Report    ║")
    print(f"  ╚══════════════════════════════════════════════════════════════════════════╝{C['rst']}")
    if "error" in st:
        print(f"  {C['red']}● STATUS:{C['rst']} {st['error']}")
    else:
        inf = st["info"]
        teth = f"  {C['yellow']}[USB TETHER ON]{C['rst']}" if st["tether"] else ""
        multi = f" {C['dim']}({st['count']} devs){C['rst']}" if st["count"] > 1 else ""
        print(
            f"  {C['green']}● DEVICE:{C['rst']} {C['b']}{inf['brand']} {inf['model']}{C['rst']} "
            f"({inf['serial']}){multi} | A{inf['android']} | OEM: {C['cyan']}{inf['oem'].upper()}{C['rst']}{teth}"
        )
        print(
            f"  {C['dim']}  RAM:{C['rst']} {C['green']}{st['mem_avail']}{C['rst']} free  "
            f"{C['dim']}| Swap:{C['rst']} {st['swap_used']}  "
            f"{C['dim']}| CMA:{C['rst']} {st['cma_free']}  "
            f"{C['dim']}| /data:{C['rst']} {C['green']}{st['data_free']}{C['rst']}  "
            f"{C['dim']}| Batt:{C['rst']} {st['bat']} ({st['bat_c']})"
        )
    print(f"  {C['dim']}{'─' * 76}{C['rst']}")


def draw_menu() -> None:
    def row(k1, n1, k2, n2):
        print(
            f"   {C['cyan']}{C['b']}[{k1:>2s}]{C['rst']} {C['white']}{n1:29s}{C['rst']} "
            f"{C['cyan']}{C['b']}[{k2:>2s}]{C['rst']} {C['white']}{n2}{C['rst']}"
        )

    print(f"  {C['mag']}{C['b']}CORE & OPTIMIZATION{C['rst']}                   {C['mag']}{C['b']}SPECIALIST DOCTORS{C['rst']}")
    row("1", "Atomic Backup", "11", "Battery, Wakelocks & Alarms")
    row("2", "Deep Forensic Diagnose", "12", "Camera, ISP & Polling Tuner")
    row("3", "Surgical OEM Debloat", "13", "Network, 5G & DNS Benchmark")
    row("4", "Cache Purge & FSTRIM", "14", "Display, Jank & Touch Tuner")
    row("5", "Smart ART/Dexopt Tuner", "15", "RAM, Swap, CMA & LMK Doctor")
    row("6", "System/Blur/Cam/DNS Tune", "16", "Storage Forensics & Trash")
    row("7", "Workday Reliability Guard", "17", "Package/Bucket/Usage Manager")
    row("8", "MultiApp User 999 Audit", "18", "Before/After HTML Scorecard")
    row("9", "Live Telemetry Monitor", "10", "1-Command Rollback")
    print(f"\n   {C['green']}{C['b']}[ A]{C['rst']} {C['green']}{C['b']}FULL AUTO GOD-MODE{C['rst']} {C['dim']}(snapshot->backup->debloat->clean->dexopt->tune->verify->HTML){C['rst']}")
    print(f"   {C['yellow']}{C['b']}[ S]{C['rst']} Switch Device   {C['cyan']}{C['b']}[ R]{C['rst']} Refresh   {C['cyan']}{C['b']}[ D]{C['rst']} Open Guides   {C['red']}{C['b']}[ Q]{C['rst']} Quit")
    print(f"  {C['dim']}{'─' * 76}{C['rst']}")


def ask_yn(prompt: str, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    try:
        ans = input(f"  {C['yellow']}{prompt} [{hint}]: {C['rst']}").lstrip("\ufeff").strip().lower()
    except EOFError:
        return default
    return default if not ans else ans in ("y", "yes")


def pause() -> None:
    try:
        input(f"\n  {C['dim']}Press Enter to return to PhoneSpeed v2.0 console...{C['rst']}")
    except EOFError:
        pass


def full_auto(serial: str | None, apply: bool, include_optional: bool) -> None:
    t0 = time.time()
    badge = f"{C['green']}APPLY{C['rst']}" if apply else f"{C['yellow']}DRY-RUN{C['rst']}"
    print(f"\n  {C['b']}=== PHONESPEED v2.0 FULL AUTO [{badge}{C['b']}] ==={C['rst']}\n")
    if apply:
        _load("01_backup.py").run(serial=serial)
        _load("18_report_compare.py").run(serial=serial, snapshot="before")
    _load("02_diagnose.py").run(serial=serial)
    _load("03_debloat.py").run(serial=serial, apply=apply, include_optional=include_optional)
    _load("04_clean_storage.py").run(serial=serial, apply=apply, clean_disabled=True, remove_stale_apks=True)
    _load("05_dexopt_tuner.py").run(serial=serial, mode="smart", apply=apply)
    _load("06_tune_system.py").run(serial=serial, apply=apply, dns="auto")
    _load("12_camera_isp_tuner.py").run(serial=serial, apply=apply, compile_speed=False)
    _load("07_reliability_guard.py").run(serial=serial, fix=apply)
    _load("08_user999_audit.py").run(serial=serial, remove=False)
    if apply:
        _load("18_report_compare.py").run(serial=serial, snapshot="after", open_browser=True)
    print(f"\n  {C['green']}{C['b']}=== FULL AUTO DONE in {time.time() - t0:.1f}s ==={C['rst']}")
    print(f"  {C['yellow']}Manual final step:{C['rst']} Turn OFF RAM Expansion / Extended RAM in Settings UI, then restart once!")


def run_app_manager_menu(serial: str | None) -> None:
    print(f"\n  {C['cyan']}App Manager:{C['rst']} [1] List Disabled  [2] List 3rd-Party  [3] Search  [4] Enable  [5] Disable  [6] Bucket  [7] Restrict Heavy")
    sub = input(f"  {C['yellow']}Choice: {C['rst']}").strip()
    tool = TOOLS / "17_app_manager.py"
    base = [sys.executable, str(tool)] + (["--serial", serial] if serial else [])
    import subprocess
    if sub == "1":
        subprocess.run(base + ["--list-disabled"])
    elif sub == "2":
        subprocess.run(base + ["--list-3rd"])
    elif sub == "3":
        q = input("  Search text: ").strip()
        if q:
            subprocess.run(base + ["--search", q])
    elif sub == "4":
        p = input("  Package to enable: ").strip()
        if p:
            subprocess.run(base + ["--enable", p])
    elif sub == "5":
        p = input("  Package to disable: ").strip()
        if p:
            subprocess.run(base + ["--disable", p])
    elif sub == "6":
        p = input("  Package: ").strip()
        b = input("  Bucket [active/working_set/frequent/rare/restricted]: ").strip()
        if p and b:
            subprocess.run(base + ["--bucket", p, b])
    elif sub == "7":
        subprocess.run(base + ["--restrict-heavy"])


def interactive_menu(serial: str | None) -> None:
    while True:
        clr()
        serial, st = fetch_status(serial)
        draw_header(st)
        draw_menu()
        try:
            ch = input(f"  {C['cyan']}{C['b']}phonespeed>{C['rst']} ").lstrip("\ufeff").strip().lower()
        except EOFError:
            break
        if ch in ("q", "quit", "exit"):
            print(f"  {C['dim']}Bye!{C['rst']}")
            break
        if ch in ("r", ""):
            continue
        if ch == "d":
            if os.name == "nt":
                for f in ("TOOLS_GUIDE.md", "ANDROID_EXTREME_OPTIMIZATION_PLAYBOOK.md"):
                    fp = ROOT / f
                    if fp.exists():
                        os.startfile(str(fp))
            print(f"  Opened guides in {ROOT}")
            pause()
            continue
        if ch == "s":
            print()
            devs = list_devices()
            if devs:
                pick = input(f"\n  {C['yellow']}Number or serial: {C['rst']}").strip()
                if pick.isdigit() and 1 <= int(pick) <= len(devs):
                    serial = devs[int(pick) - 1]["serial"]
                elif pick:
                    serial = pick
            pause()
            continue

        try:
            if ch == "1":
                _load("01_backup.py").run(serial=serial)
            elif ch == "2":
                _load("02_diagnose.py").run(serial=serial, skip_dns=ask_yn("Skip DNS ping?", False))
            elif ch == "3":
                ap = ask_yn("APPLY debloat? (No = dry-run)", False)
                opt = ask_yn("Include unused optional apps (usagestats-safe)?", False)
                _load("03_debloat.py").run(serial=serial, apply=ap, include_optional=opt)
            elif ch == "4":
                ap = ask_yn("APPLY cleanup? (No = dry-run)", False)
                cd = ask_yn("Clean disabled bloat leftovers?", True)
                sa = ask_yn("Remove stale App Market APKs?", False)
                _load("04_clean_storage.py").run(serial=serial, apply=ap, clean_disabled=cd, remove_stale_apks=sa)
            elif ch == "5":
                mode = input(f"  {C['yellow']}Mode [smart/keep-core/trim] (default smart): {C['rst']}").strip().lower() or "smart"
                _load("05_dexopt_tuner.py").run(serial=serial, mode=mode, apply=ask_yn("APPLY dexopt?", False))
            elif ch == "6":
                dns = input(f"  {C['yellow']}DNS [auto/dns.google/one.one.one.one/off/skip] (default auto): {C['rst']}").strip() or "auto"
                _load("06_tune_system.py").run(serial=serial, apply=ask_yn("APPLY system tune?", False), dns=dns)
            elif ch == "7":
                _load("07_reliability_guard.py").run(serial=serial, fix=ask_yn("Auto-fix stopped=true & Doze WL?", True))
            elif ch == "8":
                _load("08_user999_audit.py").run(serial=serial, remove=ask_yn("REMOVE User 999 if 100% empty?", False))
            elif ch == "9":
                secs = input(f"  {C['yellow']}Duration seconds (default 30): {C['rst']}").strip()
                _load("09_live_monitor.py").run(serial=serial, seconds=int(secs) if secs.isdigit() else 30)
            elif ch == "10":
                _load("10_rollback.py").run(serial=serial, apply=ask_yn("EXECUTE rollback from latest backup?", False))
            elif ch == "11":
                _load("11_battery_wakelocks.py").run(serial=serial, apply=ask_yn("APPLY safe battery/wakelock fixes?", False))
            elif ch == "12":
                _load("12_camera_isp_tuner.py").run(serial=serial, apply=ask_yn("APPLY camera/ISP fixes & speed compile?", False))
            elif ch == "13":
                dns = input(f"  {C['yellow']}DNS [auto/dns.google/one.one.one.one/dns.quad9.net/off/skip] (default auto): {C['rst']}").strip() or "auto"
                _load("13_network_dns_tuner.py").run(serial=serial, apply=ask_yn("APPLY network/DNS tuning?", False), dns=dns)
            elif ch == "14":
                ref = input(f"  {C['yellow']}Refresh [keep/auto/60/90/120] (default keep): {C['rst']}").strip() or "keep"
                _load("14_display_touch_tuner.py").run(serial=serial, apply=ask_yn("APPLY display/blur/touch tuning?", False), refresh=ref)
            elif ch == "15":
                mc = input(f"  {C['yellow']}max_cached_processes (default 16): {C['rst']}").strip()
                _load("15_ram_swap_doctor.py").run(serial=serial, apply=ask_yn("APPLY RAM/LMKD tuning?", False), max_cached=int(mc) if mc.isdigit() else 16)
            elif ch == "16":
                _load("16_storage_forensics.py").run(serial=serial, clean=ask_yn("Clean safe junk (caches/thumbnails/APKs/disabled)?", False))
            elif ch == "17":
                run_app_manager_menu(serial)
            elif ch == "18":
                snap = input(f"  {C['yellow']}Snapshot tag [before/after] (default after): {C['rst']}").strip().lower() or "after"
                _load("18_report_compare.py").run(serial=serial, snapshot=snap, open_browser=True)
            elif ch == "a":
                ap = ask_yn("APPLY Full Auto God-Mode? (No = safe dry-run preview)", False)
                opt = ask_yn("Include unused optional apps (usagestats-safe)?", False)
                full_auto(serial=serial, apply=ap, include_optional=opt)
            else:
                print(f"  {C['red']}Invalid choice:{C['rst']} {ch!r}")
        except KeyboardInterrupt:
            print(f"\n  {C['yellow']}Cancelled.{C['rst']}")
        except Exception as e:
            print(f"\n  {C['red']}[ERROR]{C['rst']} {e}")
        pause()


def main() -> None:
    ap = argparse.ArgumentParser(description="PhoneSpeed v2.0 — Enterprise Android Extreme Optimization Console.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("--full-auto", action="store_true")
    ap.add_argument("--include-optional", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if args.list_devices:
        list_devices()
    elif args.full_auto:
        full_auto(serial=args.serial, apply=args.apply, include_optional=args.include_optional)
    else:
        interactive_menu(serial=args.serial)


if __name__ == "__main__":
    main()
