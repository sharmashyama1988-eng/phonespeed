"""02_diagnose.py — Deep forensic read-only scanner across every Android subsystem."""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from adb_core import AdbDevice, fmt_gb, fmt_mb, save_json


def parse_diskstats(ds: str) -> dict:
    summary = {}
    for line in ds.splitlines():
        if any(k in line for k in ("Latency:", "Recent Disk Write", "Data-Free:", "App Size:", "App Data Size:", "App Cache Size:")):
            summary[line.split(":")[0].strip()] = line.strip()
    mn = re.search(r"Package Names: \[(.*?)\]", ds)
    ma = re.search(r"App Sizes: \[(.*?)\]", ds)
    md = re.search(r"App Data Sizes: \[(.*?)\]", ds)
    mc = re.search(r"Cache Sizes: \[(.*?)\]", ds)
    top_cache, top_total = [], []
    if mn and ma and md and mc:
        names = [x.strip().strip('"') for x in mn.group(1).split(",")]
        apps = [int(x.strip()) for x in ma.group(1).split(",")]
        datas = [int(x.strip()) for x in md.group(1).split(",")]
        caches = [int(x.strip()) for x in mc.group(1).split(",")]
        rows = list(zip(names, apps, datas, caches))
        top_cache = [
            {"pkg": n, "app_mb": round(a / 1e6, 1), "data_mb": round(d / 1e6, 1), "cache_mb": round(c / 1e6, 1)}
            for n, a, d, c in sorted(rows, key=lambda r: r[3], reverse=True)[:15]
        ]
        top_total = [
            {"pkg": n, "app_mb": round(a / 1e6, 1), "data_mb": round(d / 1e6, 1), "total_mb": round((a + d) / 1e6, 1)}
            for n, a, d, c in sorted(rows, key=lambda r: r[1] + r[2], reverse=True)[:15]
        ]
    return {"summary": summary, "top_cache": top_cache, "top_total": top_total}


def parse_vmstat(raw: str) -> dict:
    keys = (
        "pgmajfault", "pswpin", "pswpout", "allocstall_normal",
        "allocstall_movable", "kswapd_low_wmark_hit_quickly",
        "workingset_refault_anon", "compact_stall", "compact_fail", "oom_kill",
    )
    vals = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] in keys:
            vals[parts[0]] = int(parts[1])
    if "pswpin" in vals:
        vals["pswpin_gib"] = round(vals["pswpin"] * 4 / (1024 * 1024), 2)
    if "pswpout" in vals:
        vals["pswpout_gib"] = round(vals["pswpout"] * 4 / (1024 * 1024), 2)
    return vals


def parse_gfxinfo(dev: AdbDevice, pkg: str) -> dict:
    out = dev.sh_out(f"dumpsys gfxinfo {pkg}")
    info = {"pkg": pkg}
    for pat, k in [
        (r"Total frames rendered:\s*(\d+)", "frames"),
        (r"Janky frames:\s*(\d+\s*\([^)]+\))", "janky"),
        (r"50th percentile:\s*(\S+)", "p50"),
        (r"90th percentile:\s*(\S+)", "p90"),
        (r"95th percentile:\s*(\S+)", "p95"),
        (r"99th percentile:\s*(\S+)", "p99"),
        (r"95th gpu percentile:\s*(\S+)", "gpu_p95"),
        (r"99th gpu percentile:\s*(\S+)", "gpu_p99"),
    ]:
        m = re.search(pat, out, re.I)
        if m:
            info[k] = m.group(1)
    return info


def ping_avg(dev: AdbDevice, host: str) -> dict:
    out = dev.sh_out(f"ping -c 3 -W 2 {host} | tail -n 2", timeout=15)
    m_loss = re.search(r"(\d+)% packet loss", out)
    m_rtt = re.search(r"rtt [^=]+=\s*([0-9.]+)/([0-9.]+)/([0-9.]+)", out)
    return {
        "host": host,
        "loss_pct": int(m_loss.group(1)) if m_loss else None,
        "avg_ms": float(m_rtt.group(2)) if m_rtt else None,
    }


def run(serial: str | None = None, skip_dns: bool = False) -> dict:
    dev = AdbDevice(serial=serial)
    info = dev.info()
    bdir = dev.backup_dir()
    print(f"Scanning {info['brand']} {info['model']} ({info['serial']}, Android {info['android']}, OEM={info['oem']})...")

    mem = dev.read_meminfo()
    df = dev.read_df_data()
    uptime = dev.sh_out("uptime")
    loadavg = dev.sh_out("cat /proc/loadavg")
    vmstat = parse_vmstat(dev.sh_out("cat /proc/vmstat"))
    disk = parse_diskstats(dev.sh_out("dumpsys diskstats", timeout=45))
    nandswap_props = dev.sh_out("getprop | grep -iE 'nandswap|ramexpand|extram|swapfile|zram'")
    hybridswap = dev.sh_out("ps -A | grep hybridswap")
    users = dev.sh_out("pm list users")
    u999_3rd = dev.sh_out("pm list packages --user 999 -3") if "999" in users else ""
    thermal = dev.sh_out("dumpsys thermalservice | grep -A 7 'Current temperatures from HAL'")
    battery = dev.sh_out("dumpsys battery | grep -E 'level:|status:|health:|temperature:|voltage:|Max charging'")
    screen_timeout = dev.get_setting("system", "screen_off_timeout")
    ps_switch = dev.get_setting("system", "power_save_open_level_switch")
    ps_level = dev.get_setting("system", "power_save_open_level")
    anim = [dev.get_setting("global", k) for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")]
    blurs = dev.get_setting("global", "disable_window_blurs")
    freezer = dev.get_setting("global", "cached_apps_freezer")
    am_const = dev.get_setting("global", "activity_manager_constants")
    pdns_mode = dev.get_setting("global", "private_dns_mode")
    pdns_host = dev.get_setting("global", "private_dns_specifier")
    ime_raw = dev.get_setting("secure", "enabled_input_methods")
    installed = dev.list_packages()
    disabled = dev.list_packages("-d")
    ghost_imes = [
        p.split("/")[0] for p in ime_raw.split(":")
        if p and "/" in p and p.split("/")[0] not in installed
    ]
    top_procs = dev.sh_out("top -b -n 1 -o PID,RES,%CPU,%MEM,NAME -s 2 | head -n 22")
    cam_events = dev.sh_out("dumpsys media.camera | grep -E 'CONNECT|DISCONNECT|Active Camera Clients' | head -n 35")
    crashes = dev.sh_out("logcat -d -t 200 -b crash")
    audio_wl = dev.sh_out("dumpsys power | grep -i 'AudioIn' | head -n 8")
    dex_dist = dev.sh_out("dumpsys package | grep -E 'arm64: \\[status=' | sort | uniq -c | sort -nr | head -n 10", timeout=90)
    tethering = dev.has_usb_tethering()

    gfx = {}
    for p in ("com.android.launcher", "com.android.launcher3", "com.android.systemui", "com.snapchat.android"):
        if p in installed:
            gfx[p] = parse_gfxinfo(dev, p)

    dns_bench = []
    if not skip_dns:
        for h in ("8.8.8.8", "1.1.1.1", "dns.adguard-dns.com"):
            dns_bench.append(ping_avg(dev, h))

    # Build actionable flags
    findings = []
    if mem.get("MemAvailable", 9999999) < 1_500_000:
        findings.append(f"LOW MemAvailable: {fmt_mb(mem.get('MemAvailable', 0))}")
    if mem.get("CmaFree", 99999) < 10_000:
        findings.append(f"LOW CmaFree (camera buffer risk): {fmt_mb(mem.get('CmaFree', 0))}")
    if mem.get("SUnreclaim", 0) > 350_000:
        findings.append(f"HIGH kernel SUnreclaim slab (reboot recommended): {fmt_mb(mem.get('SUnreclaim', 0))}")
    if hybridswap or "nandswap]: [true]" in nandswap_props:
        findings.append("RAM Expansion / NANDSwap is ON — disable in Settings UI for smoothness & eMMC lifespan!")
    if "999" in users and not u999_3rd:
        findings.append("Empty MultiApp (User 999) running — run 08_user999_audit.py to reclaim ~300-400 MB RSS!")
    if screen_timeout.isdigit() and int(screen_timeout) > 300_000:
        findings.append(f"HIGH screen_off_timeout: {int(screen_timeout)/60000:.0f} min (recommend 1-2 min)")
    if ps_switch == "0":
        findings.append(f"Auto Power Saver is OFF (threshold {ps_level}%)")
    if ghost_imes:
        findings.append(f"Dead uninstalled IME(s) in enabled_input_methods: {', '.join(ghost_imes)}")
    if "com.oplus.gesture" in cam_events:
        findings.append("com.oplus.gesture is polling camera — run 06_tune_system.py to turn off hover/eye/gaze flags!")
    if "AudioIn" in audio_wl and "ACQ=-" in audio_wl:
        findings.append("Stuck AudioIn mic wakelock detected — force-stop googlequicksearchbox / toggle Hey Google")
    if tethering:
        findings.append("USB Tethering (rndis0) is ACTIVE — avoid auto-reboot!")

    report = {
        "device": info,
        "uptime": uptime,
        "loadavg": loadavg,
        "meminfo_kb": mem,
        "df_data": df,
        "vmstat": vmstat,
        "diskstats": disk,
        "nandswap_props": nandswap_props,
        "hybridswap_running": bool(hybridswap),
        "users": users,
        "u999_3rd_apps": u999_3rd,
        "thermal": thermal,
        "battery": battery,
        "settings": {
            "screen_off_timeout": screen_timeout,
            "power_save_open_level_switch": ps_switch,
            "power_save_open_level": ps_level,
            "animations": anim,
            "disable_window_blurs": blurs,
            "cached_apps_freezer": freezer,
            "activity_manager_constants": am_const,
            "private_dns_mode": pdns_mode,
            "private_dns_specifier": pdns_host,
            "ghost_imes": ghost_imes,
        },
        "packages_total": len(installed),
        "packages_disabled": len(disabled),
        "dexopt_dist": dex_dist,
        "gfxinfo": gfx,
        "dns_bench": dns_bench,
        "usb_tethering_active": tethering,
        "findings": findings,
        "top_procs": top_procs,
        "camera_events": cam_events,
        "crashes": crashes,
    }

    save_json(bdir / "diag_report.json", report)
    md_lines = [
        f"# Diagnostic Report — {info['brand']} {info['model']} (`{info['serial']}`)",
        "",
        f"- **Android / OS:** Android {info['android']} | OEM: `{info['oem']}` | Build: `{info['display_id']}`",
        f"- **Uptime:** `{uptime}` | **Packages:** `{len(installed)}` total / `{len(disabled)}` disabled",
        f"- **RAM:** Available `{fmt_mb(mem.get('MemAvailable', 0))}` / Total `{fmt_mb(mem.get('MemTotal', 0))}` | `CmaFree={fmt_mb(mem.get('CmaFree', 0))}` | `SUnreclaim={fmt_mb(mem.get('SUnreclaim', 0))}`",
        f"- **Swap:** Used `{fmt_mb(mem.get('SwapTotal', 0) - mem.get('SwapFree', 0))}` / Total `{fmt_mb(mem.get('SwapTotal', 0))}` | `hybridswapd={bool(hybridswap)}`",
        f"- **VM Thrash:** `pswpin={vmstat.get('pswpin_gib', 0)} GiB`, `pswpout={vmstat.get('pswpout_gib', 0)} GiB`, `pgmajfault={vmstat.get('pgmajfault', 0)}`, `allocstall={vmstat.get('allocstall_normal', 0) + vmstat.get('allocstall_movable', 0)}`",
        f"- **Storage `/data`:** Free `{fmt_gb(df['free_kb'])}` / Total `{fmt_gb(df['total_kb'])}` (`{df['use_pct']}` used)",
        f"- **Private DNS:** `{pdns_mode}` (`{pdns_host}`) | **Anim:** `{anim}` | **Blurs disabled:** `{blurs}` | **Freezer:** `{freezer}`",
        "",
        "## Actionable Findings",
    ]
    md_lines += [f"- {f}" for f in findings] or ["- No critical bottlenecks detected!"]
    md_lines += ["", "## Top Cache Hogs"]
    md_lines += [f"- `{r['pkg']}` — cache `{r['cache_mb']} MB`, data `{r['data_mb']} MB`" for r in disk["top_cache"][:10]]
    md_lines += ["", "## DNS RTT Benchmark"]
    md_lines += [f"- `{d['host']}` — avg `{d['avg_ms']} ms`, loss `{d['loss_pct']}%`" for d in dns_bench]
    md_lines += ["", "## Dexopt Distribution", "```text", dex_dist, "```"]
    (bdir / "diag_report.md").write_text("\n".join(md_lines), encoding="utf-8")

    print("\n" + "\n".join(md_lines[:45]))
    print(f"\nSaved full JSON & MD report in: {bdir}")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Deep read-only Android diagnostic scanner.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--skip-dns", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, skip_dns=args.skip_dns)


if __name__ == "__main__":
    main()
