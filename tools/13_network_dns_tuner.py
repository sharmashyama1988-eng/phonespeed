"""13_network_dns_tuner.py — Network, Wi-Fi/5G, VoWiFi, tethering & Private DNS RTT tuner."""
from __future__ import annotations

import argparse
import re
from adb_core import AdbDevice, save_json

DNS_PROVIDERS = [
    ("dns.google", "8.8.8.8"),
    ("one.one.one.one", "1.1.1.1"),
    ("dns.quad9.net", "9.9.9.9"),
    ("dns.adguard-dns.com", "dns.adguard-dns.com"),
]


def ping_stats(dev: AdbDevice, target: str, count: int = 4) -> dict:
    out = dev.sh_out(f"ping -c {count} -W 2 {target} | tail -n 2", timeout=20)
    m_loss = re.search(r"(\d+)% packet loss", out)
    m_rtt = re.search(r"rtt [^=]+=\s*([0-9.]+)/([0-9.]+)/([0-9.]+)", out)
    return {
        "target": target,
        "loss_pct": int(m_loss.group(1)) if m_loss else 100,
        "min_ms": float(m_rtt.group(1)) if m_rtt else None,
        "avg_ms": float(m_rtt.group(2)) if m_rtt else None,
        "max_ms": float(m_rtt.group(3)) if m_rtt else None,
    }


def run(serial: str | None = None, apply: bool = False, dns: str = "auto") -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    bdir = dev.backup_dir()
    print(f"Network & DNS Tuner ({'APPLY' if apply else 'READ-ONLY'})")

    # 1. Active interfaces & USB tethering warning
    print("\n[1] Interfaces & Tethering")
    print(dev.sh_out("ip addr | grep -E '^[0-9]+:|inet ' | grep -v '127.0.0.1' | head -n 18"))
    if dev.has_usb_tethering():
        print("  [SAFEGUARD] USB Tethering (rndis0) ACTIVE — BPF offload untouched!")

    # 2. Wi-Fi & Cellular summary
    print("\n[2] Wi-Fi Link & Radio")
    wifi_line = dev.sh_out("dumpsys wifi | grep -E 'mWifiInfo|SSID:|Link speed|RSSI:|Frequency:' | head -n 6")
    print(wifi_line or "  Wi-Fi disconnected.")
    print("  TCP cc:", dev.sh_out("cat /proc/sys/net/ipv4/tcp_congestion_control 2>/dev/null || echo unreadable"))
    cur_mode = dev.get_setting("global", "private_dns_mode")
    cur_host = dev.get_setting("global", "private_dns_specifier")
    print(f"  Current Private DNS: mode={cur_mode}, specifier={cur_host}")

    # 3. Benchmark all 4 DNS providers
    print("\n[3] Private DNS RTT Benchmark")
    results = []
    for host, target in DNS_PROVIDERS:
        st = ping_stats(dev, target)
        st["host"] = host
        results.append(st)
        print(f"  {host:24s} avg={str(st['avg_ms']):>7s} ms | min={st['min_ms']} max={st['max_ms']} | loss={st['loss_pct']}%")

    # Pick fastest 0%-loss non-adblock DNS by default (UPI/banking safe!)
    safe_pool = [r for r in results if r["host"] != "dns.adguard-dns.com" and r["loss_pct"] == 0 and r["avg_ms"] is not None]
    best = min(safe_pool, key=lambda r: r["avg_ms"])["host"] if safe_pool else "dns.google"
    print(f"\n  Recommended fastest UPI-safe DoT DNS: {best}")

    settings_prev = []
    if apply:
        print("\n--- APPLYING NETWORK & DNS TUNING ---")
        plan = [
            ("global", "wifi_scan_always_enabled", "0"),
            ("global", "ble_scan_always_enabled", "0"),
            ("global", "wifi_verbose_logging", "0"),
            ("global", "mobile_data_always_on", "0"),
        ]
        if dns == "off":
            plan.append(("global", "private_dns_mode", "off"))
        elif dns != "skip":
            chosen = best if dns == "auto" else dns
            plan.append(("global", "private_dns_specifier", chosen))
            plan.append(("global", "private_dns_mode", "hostname"))

        for ns, k, v in plan:
            prev, cur = dev.put_setting(ns, k, v)
            settings_prev.append([ns, k, prev])
            print(f"  [{ns}] {k}: {prev} -> {cur}")

        # Verify live domain resolution
        chk = ping_stats(dev, "google.com", count=2)
        print(f"  Verify google.com: avg={chk['avg_ms']} ms, loss={chk['loss_pct']}%")
        save_json(bdir / "network_manifest.json", {"settings_prev": settings_prev})

    return {"dns_bench": results, "recommended": best, "applied": apply}


def main() -> None:
    ap = argparse.ArgumentParser(description="Network, Wi-Fi/5G & Private DNS RTT benchmark/tuner.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--dns", default="auto", help="auto | dns.google | one.one.one.one | dns.quad9.net | dns.adguard-dns.com | off | skip")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, dns=args.dns)


if __name__ == "__main__":
    main()
