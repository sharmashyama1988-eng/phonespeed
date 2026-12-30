"""09_live_monitor.py — Real-time RAM, Swap, CMA, Thermal, Load & Camera monitor."""
from __future__ import annotations

import argparse
import re
import time
from adb_core import AdbDevice, fmt_mb


def run(serial: str | None = None, seconds: int = 30, interval: float = 2.0) -> None:
    dev = AdbDevice(serial=serial)
    info = dev.info()
    print(f"Live Monitor: {info['brand']} {info['model']} ({info['serial']}) — {seconds}s (Ctrl+C to stop)")
    print(f"{'TIME':8s} | {'AVAIL':8s} | {'SWAP_USED':9s} | {'CMA_FREE':8s} | {'CPU_C':6s} | {'BAT_C':5s} | {'LOAD':5s} | CAM_ACTIVE")
    print("-" * 92)
    end = time.time() + seconds
    try:
        while time.time() < end:
            mem = dev.read_meminfo()
            load = dev.sh_out("cat /proc/loadavg").split()[0]
            th = dev.sh_out("dumpsys thermalservice | grep -A 6 'Current temperatures from HAL'")
            m_cpu = re.search(r"mName=CPU[^}]*mValue=([0-9.]+)", th)
            if not m_cpu:
                m_cpu = re.search(r"mValue=([0-9.]+), mType=0", th)
            m_bat = re.search(r"mValue=([0-9.]+), mType=2", th)
            cam = dev.sh_out("dumpsys media.camera | grep -A 1 'Active Camera Clients:'").replace("\n", " ")
            cam_short = "IDLE" if "[]" in cam else cam[:30]
            swap_used = mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)
            ts = time.strftime("%H:%M:%S")
            print(
                f"{ts:8s} | {fmt_mb(mem.get('MemAvailable', 0)):8s} | {fmt_mb(swap_used):9s} | "
                f"{fmt_mb(mem.get('CmaFree', 0)):8s} | {(m_cpu.group(1) if m_cpu else '?'):6s} | "
                f"{(m_bat.group(1) if m_bat else '?'):5s} | {load:5s} | {cam_short}"
            )
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Live Android telemetry monitor.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args()
    run(serial=args.serial, seconds=args.seconds, interval=args.interval)


if __name__ == "__main__":
    main()
