"""14_display_touch_tuner.py — Display refresh, blur, SurfaceFlinger/gfxinfo jank & touch tuner."""
from __future__ import annotations

import argparse
import re
from adb_core import AdbDevice, save_json


def gfx_metrics(dev: AdbDevice, pkg: str) -> dict | None:
    out = dev.sh_out(f"dumpsys gfxinfo {pkg}")
    if "Total frames rendered" not in out:
        return None
    d = {"pkg": pkg}
    for pat, k in [
        (r"Total frames rendered:\s*(\d+)", "frames"),
        (r"Janky frames:\s*(\d+)\s*\(([^)]+)\)", "janky"),
        (r"50th percentile:\s*(\d+)ms", "p50"),
        (r"90th percentile:\s*(\d+)ms", "p90"),
        (r"95th percentile:\s*(\d+)ms", "p95"),
        (r"99th percentile:\s*(\d+)ms", "p99"),
        (r"95th gpu percentile:\s*(\d+)ms", "gpu_p95"),
        (r"99th gpu percentile:\s*(\d+)ms", "gpu_p99"),
        (r"Missed Vsync:\s*(\d+)", "missed_vsync"),
        (r"Slow UI thread:\s*(\d+)", "slow_ui"),
    ]:
        m = re.search(pat, out, re.I)
        if m:
            d[k] = m.group(2) if k == "janky" else int(m.group(1))
    return d


def run(
    serial: str | None = None,
    apply: bool = False,
    anim: str = "0.5",
    long_press_ms: int = 300,
    refresh: str = "keep",
) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    bdir = dev.backup_dir()
    oem = info["oem"]
    print(f"Display & Touch Tuner ({'APPLY' if apply else 'READ-ONLY'}) | {info['brand']} {info['model']}")

    # 1. Display / Refresh Rate
    print("\n[1] Display & Refresh Rate")
    peak = dev.get_setting("system", "peak_refresh_rate")
    min_r = dev.get_setting("system", "min_refresh_rate")
    print(f"  peak_refresh_rate={peak}, min_refresh_rate={min_r}")
    print(dev.sh_out("dumpsys display | grep -E 'mDefaultPeakRefreshRate|mDisplayModeSpecs|refreshRateOverride' | head -n 6"))
    print(dev.sh_out("dumpsys SurfaceFlinger | grep -E 'Total missed|Blur|refresh-rate' | head -n 6"))

    # 2. Frame Jank Scorecard + CPU vs GPU diagnosis
    print("\n[2] Frame Jank Scorecard (gfxinfo)")
    installed = dev.list_packages()
    jank_rows = []
    cpu_bound = False
    for p in ("com.android.launcher", "com.android.launcher3", "com.android.systemui", "com.android.settings", "com.snapchat.android", "com.instagram.android", "com.whatsapp"):
        if p in installed:
            g = gfx_metrics(dev, p)
            if g and g.get("frames", 0) > 0:
                jank_rows.append(g)
                print(
                    f"  {p:26s} frames={g.get('frames', 0):6d} jank={g.get('janky', '?'):>6s} | "
                    f"CPU p95/99={g.get('p95', '?')}/{g.get('p99', '?')}ms | GPU p95/99={g.get('gpu_p95', '?')}/{g.get('gpu_p99', '?')}ms"
                )
                if g.get("p99", 0) >= 50 and g.get("gpu_p99", 0) <= 16:
                    cpu_bound = True
    if cpu_bound:
        print("  -> DIAGNOSIS: Jank is CPU/MEMORY-STALL BOUND (GPU is super fast). Do NOT force SkiaVK — fix RAM/swap/bloat first!")

    # 3. Input / Accessibility / Ghost IMEs
    print("\n[3] Touch, Input & Accessibility")
    lp = dev.get_setting("secure", "long_press_timeout")
    ps = dev.get_setting("system", "pointer_speed")
    acc = dev.get_setting("secure", "enabled_accessibility_services")
    nl = dev.get_setting("secure", "enabled_notification_listeners")
    ime_raw = dev.get_setting("secure", "enabled_input_methods")
    ghost = [x.split("/")[0] for x in ime_raw.split(":") if x and "/" in x and x.split("/")[0] not in installed]
    print(f"  long_press_timeout={lp}ms, pointer_speed={ps}, accessibility={acc}, ghost_IMEs={ghost or 'None'}")

    manifest = {"settings_prev": [], "enabled_ime_prev": None}
    if apply:
        print("\n--- APPLYING DISPLAY & TOUCH TUNING ---")
        plan = [
            ("global", "window_animation_scale", anim),
            ("global", "transition_animation_scale", anim),
            ("global", "animator_duration_scale", anim),
            ("global", "disable_window_blurs", "1"),
            ("global", "enable_back_animation", "0"),
            ("secure", "long_press_timeout", str(long_press_ms)),
        ]
        if oem == "oplus":
            plan += [("system", "animationBlurrySwitch", "0"), ("system", "system_material_blur_enable", "0")]
        if refresh != "keep":
            if refresh == "auto":
                plan += [("system", "min_refresh_rate", "0.0"), ("system", "peak_refresh_rate", "120.0")]
            else:
                plan += [("system", "peak_refresh_rate", f"{float(refresh):.1f}")]
        for ns, k, v in plan:
            prev, cur = dev.put_setting(ns, k, v)
            manifest["settings_prev"].append([ns, k, prev])
            print(f"  [{ns}] {k}: {prev} -> {cur}")
        if ghost:
            manifest["enabled_ime_prev"] = ime_raw
            clean = [x for x in ime_raw.split(":") if x and ("/" not in x or x.split("/")[0] in installed)]
            dev.put_setting("secure", "enabled_input_methods", ":".join(clean))
            print(f"  Removed ghost IME(s): {ghost}")
        save_json(bdir / "display_touch_manifest.json", manifest)

    return {"jank": jank_rows, "cpu_bound": cpu_bound, "ghost_imes": ghost}


def main() -> None:
    ap = argparse.ArgumentParser(description="Display, refresh, blur, jank & touch latency tuner.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--anim", default="0.5")
    ap.add_argument("--long-press", type=int, default=300)
    ap.add_argument("--refresh", default="keep", choices=["keep", "auto", "60", "90", "120"])
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, anim=args.anim, long_press_ms=args.long_press, refresh=args.refresh)


if __name__ == "__main__":
    main()
