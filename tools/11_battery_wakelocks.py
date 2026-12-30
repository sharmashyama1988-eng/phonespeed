"""11_battery_wakelocks.py — Deep battery health, drain, wakelock, alarm, job & sync auditor/fixer."""
from __future__ import annotations

import argparse
import re
from adb_core import AdbDevice, save_json


def run(serial: str | None = None, apply: bool = False, timeout_ms: int = 120000, saver_pct: int = 15) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    bdir = dev.backup_dir()
    print(f"Battery & Wakelock Audit ({'APPLY' if apply else 'READ-ONLY'}) | {info['brand']} {info['model']}")

    # 1. Battery & Thermal
    bat = dev.sh_out("dumpsys battery")
    bat_lines = [l.strip() for l in bat.splitlines() if any(k in l for k in ("level:", "status:", "health:", "voltage:", "temperature:", "Charge counter:", "Max charging"))]
    print("\n[1] Battery & Charging")
    for l in bat_lines:
        print(" ", l)
    cap_full = dev.sh_out("cat /sys/class/power_supply/battery/charge_full 2>/dev/null")
    cap_design = dev.sh_out("cat /sys/class/power_supply/battery/charge_full_design 2>/dev/null")
    if cap_full.isdigit() and cap_design.isdigit() and int(cap_design) > 0:
        print(f"  Health Ratio: {int(cap_full)/1000:.0f} / {int(cap_design)/1000:.0f} mAh ({int(cap_full)*100/int(cap_design):.1f}%)")

    print("\n[2] Thermal HAL")
    print(dev.sh_out("dumpsys thermalservice | grep -E 'Thermal Status:|Temperature\\{' | head -n 10"))

    # 2. Top UID drains from batterystats
    bs = dev.sh_out("dumpsys batterystats --charged", timeout=45)
    print("\n[3] Top Power Drainers (batterystats --charged)")
    drain_lines = []
    in_est = False
    for line in bs.splitlines():
        if "Estimated power use" in line:
            in_est = True
            continue
        if in_est:
            if not line.strip() or (len(drain_lines) >= 14):
                if drain_lines:
                    break
                continue
            s = line.strip()
            if s.startswith(("Capacity:", "Computed drain:", "Global", "Screen:", "Cpu:", "Camera:", "Uid ")):
                drain_lines.append(s)
                print(" ", s)

    # 3. Partial / AudioIn wakelocks
    pwr = dev.sh_out("dumpsys power")
    print("\n[4] Active Wakelocks & Screen Timeout")
    wls = [l.strip() for l in pwr.splitlines() if "PARTIAL_WAKE_LOCK" in l or "mScreenOffTimeoutSetting" in l or "mZenMode" in l]
    for w in wls[:15]:
        print(" ", w)
    audio_stuck = any("AudioIn" in w for w in wls)

    # 4. Top wakeup alarms
    al = dev.sh_out("dumpsys alarm", timeout=45)
    print("\n[5] Top Alarm Wakeup Packages")
    counts = re.findall(r"(u0a\d+:[a-zA-Z0-9_.]+|[a-zA-Z0-9_.]+):\s*\+\d+.*wakeups", al)
    wake_hits = [l.strip() for l in al.splitlines() if re.search(r"wakeups|alarmclock|deskclock", l)][:18]
    for wh in wake_hits:
        print(" ", wh[:140])

    # 5. Failed account syncs
    cnt = dev.sh_out("dumpsys content | grep -E 'chromesync|calendar|FAILED|Periodic Syncs' | head -n 15", timeout=30)
    print("\n[6] Account Sync Health")
    print(cnt or "  Clean.")

    # 6. Pending heavy jobs
    jobs = dev.sh_out("cmd jobscheduler dump 2>/dev/null | grep -E '^  JOB #' | head -n 15")
    if jobs:
        print("\n[7] Active JobScheduler Jobs (sample)")
        print(jobs)

    # Current settings
    cur_tmo = dev.get_setting("system", "screen_off_timeout")
    cur_ps_sw = dev.get_setting("system", "power_save_open_level_switch")
    cur_ps_lv = dev.get_setting("system", "power_save_open_level")
    print(f"\n[8] Current Safety Settings: screen_off_timeout={cur_tmo}ms, auto_power_saver={cur_ps_sw} @ {cur_ps_lv}%")

    actions = []
    if apply:
        print("\n--- APPLYING SAFE BATTERY FIXES ---")
        if cur_tmo.isdigit() and int(cur_tmo) > timeout_ms:
            dev.put_setting("system", "screen_off_timeout", str(timeout_ms))
            actions.append(f"screen_off_timeout: {cur_tmo} -> {timeout_ms}")
        dev.put_setting("system", "power_save_open_level", str(saver_pct))
        dev.put_setting("system", "power_save_open_level_switch", "1")
        actions.append(f"auto_power_saver: ON @ {saver_pct}%")
        if audio_stuck:
            dev.sh("am force-stop com.google.android.googlequicksearchbox")
            actions.append("reset stuck AudioIn wakelock (force-stopped googlequicksearchbox)")
        for a in actions:
            print("  [APPLIED]", a)

    res = {"battery": bat_lines, "drain": drain_lines, "audio_stuck": audio_stuck, "actions": actions}
    save_json(bdir / "battery_audit.json", res)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="Deep battery, wakelock, alarm & sync auditor/fixer.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--timeout", type=int, default=120000)
    ap.add_argument("--saver-pct", type=int, default=15)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, timeout_ms=args.timeout, saver_pct=args.saver_pct)


if __name__ == "__main__":
    main()
