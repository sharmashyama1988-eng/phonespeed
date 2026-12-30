"""06_tune_system.py — Universal + OEM system, blur, touch, LMKD, camera-polling & DNS tuner."""
from __future__ import annotations

import argparse
import re
from adb_core import AdbDevice, save_json


def benchmark_best_dns(dev: AdbDevice) -> str:
    candidates = [("dns.google", "8.8.8.8"), ("one.one.one.one", "1.1.1.1")]
    best_host, best_rtt = "dns.google", 9999.0
    for host, ip in candidates:
        out = dev.sh_out(f"ping -c 3 -W 2 {ip} | tail -n 2", timeout=15)
        m_rtt = re.search(r"rtt [^=]+=\s*([0-9.]+)/([0-9.]+)/([0-9.]+)", out)
        m_loss = re.search(r"(\d+)% packet loss", out)
        loss = int(m_loss.group(1)) if m_loss else 100
        avg = float(m_rtt.group(2)) if m_rtt else 9999.0
        print(f"  DNS bench {host} ({ip}): avg={avg} ms, loss={loss}%")
        if loss == 0 and avg < best_rtt:
            best_host, best_rtt = host, avg
    return best_host


def run(
    serial: str | None = None,
    apply: bool = False,
    dns: str = "auto",
    timeout_ms: int = 120000,
    anim: str = "0.5",
    max_cached: int = 16,
    long_press_ms: int = 300,
) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    bdir = dev.backup_dir()
    oem = info["oem"]
    print(f"System Tune ({'APPLY' if apply else 'DRY-RUN'}) | {info['brand']} {info['model']} | OEM={oem}")

    settings_plan = [
        ("global", "window_animation_scale", anim),
        ("global", "transition_animation_scale", anim),
        ("global", "animator_duration_scale", anim),
        ("global", "cached_apps_freezer", "enabled"),
        ("global", "disable_window_blurs", "1"),
        ("global", "enable_back_animation", "0"),
        ("global", "activity_starts_logging_enabled", "0"),
        ("global", "wifi_verbose_logging", "0"),
        ("global", "wifi_scan_always_enabled", "0"),
        ("global", "ble_scan_always_enabled", "0"),
        ("global", "adaptive_battery_management_enabled", "1"),
        ("global", "app_standby_enabled", "1"),
        ("global", "activity_manager_constants", f"max_cached_processes={max_cached},max_phantom_processes=16"),
        ("system", "screen_off_timeout", str(timeout_ms)),
        ("system", "power_save_open_level", "15"),
        ("system", "power_save_open_level_switch", "1"),
        ("secure", "long_press_timeout", str(long_press_ms)),
    ]

    if oem == "oplus":
        settings_plan += [
            # ColorOS / Realme UI blurs
            ("system", "animationBlurrySwitch", "0"),
            ("system", "system_material_blur_enable", "0"),
            # Stop com.oplus.gesture front-camera polling (keeps double-tap-to-wake intact!)
            ("system", "oplus_customize_smart_eye_protect_enable", "0"),
            ("system", "oplus_customize_gesture_screen_hovering", "0"),
            ("system", "oplus_space_gesture_special_operate", "0"),
            ("system", "switch_gaze_fade_ringtone", "0"),
            ("system", "double_ear_switch", "0"),
            ("secure", "deepfake_face_detect_whatsapp_switch", "0"),
            # Hidden ads, recommendations, telemetry & stale pictorial flags
            ("global", "upload_apk_enable", "0"),
            ("global", "send_action_app_error", "0"),
            ("global", "recommend_install_switch", "0"),
            ("global", "oplus_customize_system_stable_plan_switch", "0"),
            ("global", "oppo_pictorial_auto_play", "0"),
            ("global", "oppo_pictorial_enable_play", "0"),
            ("system", "recommend_ad", "0"),
            ("system", "instant_usage_stats_user_consent", "0"),
            ("system", "oplus_customize_cta_user_experience", "0"),
            ("system", "oplus_customize_cta_update_pictorial", "0"),
            ("system", "keyguard_apk_show_pictorial", "0"),
            ("system", "pictorial_enable", "0"),
            ("system", "oplus_disable_pictorial_alive", "1"),
            ("secure", "qs_scene_recommendation_enable", "0"),
            ("secure", "glance_enabled", "0"),
        ]
    elif oem == "vivo":
        settings_plan += [
            ("system", "user_experience_improve_plan", "0"),
            ("system", "enhanced_dynamic_effects", "0"),
        ]

    if dns != "skip":
        if dns == "off":
            settings_plan.append(("global", "private_dns_mode", "off"))
        else:
            host = benchmark_best_dns(dev) if dns == "auto" else dns
            settings_plan.append(("global", "private_dns_specifier", host))
            settings_plan.append(("global", "private_dns_mode", "hostname"))

    dc_plan = [
        ("activity_manager", "max_cached_processes", str(max_cached)),
        ("activity_manager", "max_phantom_processes", "16"),
        ("activity_manager", "bg_current_drain_auto_restrict_abusive_apps_enabled", "true"),
        ("lmkd_native", "thrashing_limit_critical", "100"),
    ]

    manifest = {"settings_prev": [], "dc_prev": [], "enabled_ime_prev": None, "audio_wl_reset": False}

    print("\n[1] Settings")
    for ns, k, v in settings_plan:
        prev, cur = dev.put_setting(ns, k, v)
        manifest["settings_prev"].append([ns, k, prev])
        if apply:
            print(f"  [{ns}] {k}: {prev} -> {cur}")

    print("\n[2] device_config")
    for ns, k, v in dc_plan:
        prev = dev.sh_out(f"cmd device_config get {ns} {k}")
        manifest["dc_prev"].append([ns, k, prev])
        if apply:
            rc, out, err = dev.sh(f"cmd device_config put {ns} {k} {v}")
            cur = dev.sh_out(f"cmd device_config get {ns} {k}")
            print(f"  [{ns}] {k}: {prev} -> {cur} {err if 'Exception' in err else ''}")
        else:
            print(f"  [DRY-RUN] device_config put {ns} {k} {v} (was {prev})")

    print("\n[3] Ghost uninstalled IME cleanup")
    ime_prev = dev.get_setting("secure", "enabled_input_methods")
    installed = dev.list_packages()
    parts = [p for p in ime_prev.split(":") if p]
    clean_parts = [p for p in parts if "/" not in p or p.split("/")[0] in installed]
    if len(clean_parts) < len(parts):
        removed = [p.split("/")[0] for p in parts if p not in clean_parts]
        manifest["enabled_ime_prev"] = ime_prev
        dev.put_setting("secure", "enabled_input_methods", ":".join(clean_parts))
        print(f"  Removed ghost IME(s): {removed}")
    else:
        print("  Clean (no ghost IMEs).")

    print("\n[4] Stuck AudioIn mic wakelock check")
    wl = dev.sh_out("dumpsys power | grep -i 'PARTIAL_WAKE_LOCK.*AudioIn'")
    if wl:
        print("  Detected AudioIn wakelock — resetting googlequicksearchbox")
        dev.sh_mut("am force-stop com.google.android.googlequicksearchbox")
        manifest["audio_wl_reset"] = True
    else:
        print("  None stuck.")

    if apply:
        save_json(bdir / "tune_manifest.json", manifest)
        print(f"\nManifest saved: {bdir / 'tune_manifest.json'}")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Universal + OEM Android system tuner.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--dns", default="auto", help="auto | dns.google | one.one.one.one | off | skip")
    ap.add_argument("--timeout", type=int, default=120000, help="screen_off_timeout in ms (default 120000 = 2m)")
    ap.add_argument("--anim", default="0.5", help="Animation scale (default 0.5)")
    ap.add_argument("--max-cached", type=int, default=16, help="max_cached_processes (16 for 4-6GB RAM)")
    ap.add_argument("--long-press", type=int, default=300, help="long_press_timeout in ms (default 300)")
    ap.add_argument("--apply", action="store_true", help="Execute changes (default is dry-run)")
    args = ap.parse_args()
    run(
        serial=args.serial, apply=args.apply, dns=args.dns,
        timeout_ms=args.timeout, anim=args.anim, max_cached=args.max_cached,
        long_press_ms=args.long_press,
    )


if __name__ == "__main__":
    main()
