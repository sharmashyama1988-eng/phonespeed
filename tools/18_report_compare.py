"""18_report_compare.py — Before/After snapshot comparer & standalone HTML dashboard generator."""
from __future__ import annotations

import argparse
import html
import os
import re
from datetime import datetime
from adb_core import AdbDevice, load_json, save_json


def take_snapshot(dev: AdbDevice) -> dict:
    info = dev.info()
    mem = dev.read_meminfo()
    df = dev.read_df_data()
    th = dev.sh_out("dumpsys thermalservice | grep -A 6 'Current temperatures from HAL'")
    m_cpu = re.search(r"mValue=([0-9.]+), mType=0", th)
    m_bat = re.search(r"mValue=([0-9.]+), mType=2", th)
    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "device": f"{info['brand']} {info['model']} ({info['serial']})",
        "android": f"Android {info['android']} | OEM: {info['oem'].upper()}",
        "mem_avail_mb": round(mem.get("MemAvailable", 0) / 1024, 1),
        "swap_used_mb": round((mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) / 1024, 1),
        "sunreclaim_mb": round(mem.get("SUnreclaim", 0) / 1024, 1),
        "cma_free_mb": round(mem.get("CmaFree", 0) / 1024, 1),
        "data_free_gb": round(df["free_kb"] / (1024 * 1024), 2),
        "data_used_pct": df["use_pct"],
        "disabled_count": len(dev.list_packages("-d")),
        "cpu_c": float(m_cpu.group(1)) if m_cpu else None,
        "bat_c": float(m_bat.group(1)) if m_bat else None,
        "nandswap": dev.sh_out("getprop persist.sys.oplus.nandswap") or "N/A",
        "dns": f"{dev.get_setting('global', 'private_dns_mode')} ({dev.get_setting('global', 'private_dns_specifier')})",
        "blurs_off": dev.get_setting("global", "disable_window_blurs"),
        "anim": dev.get_setting("global", "window_animation_scale"),
        "timeout_s": int(dev.get_setting("system", "screen_off_timeout") or 0) // 1000,
    }


def _delta(b, a, unit="", higher_is_better=True):
    if b is None or a is None:
        return "—", "neutral"
    d = round(a - b, 2)
    sign = "+" if d > 0 else ""
    good = (d > 0) if higher_is_better else (d < 0)
    cls = "neutral" if d == 0 else ("good" if good else "warn")
    return f"{sign}{d}{unit}", cls


def write_html(bdir, before: dict, after: dict) -> str:
    rows_spec = [
        ("Available RAM", "mem_avail_mb", " MB", True),
        ("Swap / ZRAM Used", "swap_used_mb", " MB", False),
        ("Kernel SUnreclaim", "sunreclaim_mb", " MB", False),
        ("CMA Free (Camera)", "cma_free_mb", " MB", True),
        ("Free Storage (/data)", "data_free_gb", " GB", True),
        ("Disabled Bloatware", "disabled_count", "", True),
        ("CPU Temp", "cpu_c", " °C", False),
        ("Battery Temp", "bat_c", " °C", False),
        ("Screen Timeout", "timeout_s", " s", False),
    ]
    tr_html = []
    cards = []
    for label, key, unit, hib in rows_spec:
        bv, av = before.get(key), after.get(key)
        d_txt, cls = _delta(bv, av, unit, hib)
        tr_html.append(
            f"<tr><td>{html.escape(label)}</td><td>{bv}{unit}</td>"
            f"<td><b>{av}{unit}</b></td><td class='{cls}'>{d_txt}</td></tr>"
        )
        if key in ("mem_avail_mb", "swap_used_mb", "data_free_gb", "disabled_count"):
            cards.append(
                f"<div class='card'><div class='lbl'>{html.escape(label)}</div>"
                f"<div class='val'>{av}{unit}</div><div class='delta {cls}'>{d_txt}</div></div>"
            )

    out_html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>PhoneSpeed Report — {html.escape(after['device'])}</title>
<style>
  body{{background:#0b0b0d;color:#f5f5f7;font-family:'Segoe UI',system-ui,sans-serif;margin:0;padding:32px;}}
  .wrap{{max-width:960px;margin:0 auto;}}
  h1{{letter-spacing:.08em;text-transform:uppercase;font-size:24px;margin:0 0 6px;background:linear-gradient(90deg,#38bdf8,#a78bfa);-webkit-background-clip:text;-webkit-text-fill-color:transparent;}}
  .sub{{color:#9ca3af;font-family:monospace;font-size:13px;margin-bottom:24px;}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:24px;}}
  .card{{background:#141419;border:1px solid #262632;border-radius:12px;padding:18px;}}
  .lbl{{color:#9ca3af;font-size:12px;text-transform:uppercase;letter-spacing:.08em;}}
  .val{{font-size:26px;font-weight:700;margin:6px 0;}}
  .delta{{font-family:monospace;font-size:13px;}}
  .good{{color:#34d399;}} .warn{{color:#fbbf24;}} .neutral{{color:#9ca3af;}}
  table{{width:100%;border-collapse:collapse;background:#141419;border:1px solid #262632;border-radius:12px;overflow:hidden;}}
  th,td{{padding:12px 16px;text-align:left;border-bottom:1px solid #1f1f2a;font-size:14px;}}
  th{{background:#1b1b24;color:#9ca3af;text-transform:uppercase;font-size:11px;letter-spacing:.08em;}}
  .meta{{margin-top:20px;font-family:monospace;font-size:12px;color:#9ca3af;background:#141419;border:1px solid #262632;border-radius:10px;padding:14px;}}
</style></head><body><div class="wrap">
<h1>PhoneSpeed Optimization Scorecard</h1>
<div class="sub">{html.escape(after['device'])} &nbsp;|&nbsp; {html.escape(after['android'])} &nbsp;|&nbsp; {html.escape(before['timestamp'])} &rarr; {html.escape(after['timestamp'])}</div>
<div class="grid">{''.join(cards)}</div>
<table><thead><tr><th>Metric</th><th>Before</th><th>After</th><th>Delta</th></tr></thead>
<tbody>{''.join(tr_html)}</tbody></table>
<div class="meta">
  Private DNS: {html.escape(before['dns'])} &rarr; <b>{html.escape(after['dns'])}</b><br>
  Window Blurs Disabled: {before['blurs_off']} &rarr; <b>{after['blurs_off']}</b> &nbsp;|&nbsp;
  Animation Scale: {before['anim']} &rarr; <b>{after['anim']}</b> &nbsp;|&nbsp;
  NANDSwap: {html.escape(before['nandswap'])} &rarr; <b>{html.escape(after['nandswap'])}</b>
</div></div></body></html>"""

    out_path = bdir / "phonespeed_report.html"
    out_path.write_text(out_html, encoding="utf-8")
    return str(out_path)


def run(serial: str | None = None, snapshot: str = "after", open_browser: bool = False) -> str | None:
    dev = AdbDevice(serial=serial)
    bdir = dev.backup_dir()
    snap = take_snapshot(dev)
    out_json = bdir / f"snapshot_{snapshot}.json"
    save_json(out_json, snap)
    print(f"Saved {snapshot} snapshot: {out_json}")

    bpath = bdir / "snapshot_before.json"
    apath = bdir / "snapshot_after.json"
    if bpath.exists() and apath.exists():
        html_path = write_html(bdir, load_json(bpath), load_json(apath))
        print(f"HTML Dashboard generated: {html_path}")
        if open_browser and os.name == "nt":
            os.startfile(html_path)
        return html_path
    print("Take both 'before' and 'after' snapshots to generate the HTML comparison dashboard.")
    return str(out_json)


def main() -> None:
    ap = argparse.ArgumentParser(description="Capture before/after snapshots & generate HTML scorecard.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--snapshot", default="after", choices=["before", "after"])
    ap.add_argument("--open", action="store_true", help="Open generated HTML report in browser")
    args = ap.parse_args()
    run(serial=args.serial, snapshot=args.snapshot, open_browser=args.open)


if __name__ == "__main__":
    main()
