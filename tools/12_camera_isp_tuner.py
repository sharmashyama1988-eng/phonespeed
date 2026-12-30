"""12_camera_isp_tuner.py — Camera, ISP, codec, front-cam polling & Snapdragon/MTK camera tuner."""
from __future__ import annotations

import argparse
import re
from collections import Counter
from adb_core import AdbDevice, save_json

OPLUS_POLL_FLAGS = [
    ("system", "oplus_customize_smart_eye_protect_enable", "0"),
    ("system", "oplus_customize_gesture_screen_hovering", "0"),
    ("system", "oplus_space_gesture_special_operate", "0"),
    ("system", "switch_gaze_fade_ringtone", "0"),
    ("system", "double_ear_switch", "0"),
    ("secure", "deepfake_face_detect_whatsapp_switch", "0"),
]


def run(serial: str | None = None, apply: bool = False, compile_speed: bool = True) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    bdir = dev.backup_dir()
    oem = info["oem"]
    print(f"Camera & ISP Tuner ({'APPLY' if apply else 'READ-ONLY'}) | {info['brand']} {info['model']} | OEM={oem}")

    # 1. Camera service events & polling detector
    cam_dump = dev.sh_out("dumpsys media.camera", timeout=45)
    active = re.search(r"Active Camera Clients:\s*(\[.*?\])", cam_dump, re.S)
    connects = re.findall(r"CONNECT device (\d+) client for package ([a-zA-Z0-9_.]+)", cam_dump)
    cnt = Counter((pkg, dev_id) for dev_id, pkg in connects)
    print(f"\n[1] Active Camera Clients: {active.group(1) if active else '?'}")
    print("[2] Recent Camera Connect Counts (detects background polling!)")
    for (pkg, dev_id), n in cnt.most_common(10):
        flag = "  <-- POLLING WARNING!" if pkg in ("com.oplus.gesture", "com.vivo.faceui") and n >= 8 else ""
        print(f"  {pkg:38s} device={dev_id} opens={n}{flag}")

    # 2. Key Camera / ISP / Thermal / Codec props
    print("\n[3] Camera, Thermal & Codec Capabilities")
    props = dev.sh_out("getprop | grep -iE 'camera\\.temperature\\.limit|disable_zsl|disableJpegR|defercap|videoeis|hevc_enc|nativecamera|vivocameralog'")
    print(props or "  (none exposed)")
    hw_av1 = dev.sh_out("grep -i 'av1' /vendor/etc/media_codecs*.xml 2>/dev/null | grep -iE 'mtk|qti|exynos|c2\\.(?!android)' | head -n 4")
    print(f"  HW AV1 Decoder: {'YES' if hw_av1 else 'NO (software AV1 on CPU -> extra heat/drain on YouTube!)'}")

    # 3. CMA & camera processes
    mem = dev.read_meminfo()
    print(f"\n[4] Camera Memory Health: CmaFree={mem.get('CmaFree', 0)//1024} MB / CmaTotal={mem.get('CmaTotal', 0)//1024} MB")
    cam_ps = dev.sh_out("ps -A | grep -iE 'camerahal|cameraserver|vivo3rd|camera3rd' | head -n 10")
    print(cam_ps or "  (none visible)")

    # 4. Dexopt status of camera apps
    cam_apps = [p for p in ("com.oplus.camera", "com.android.camera", "com.vivo.alphacamera", "com.vivo.vivo3rdalgoservice", "com.sec.android.app.camera", "com.coloros.gallery3d", "com.vivo.gallery", "com.snapchat.android", "com.instagram.android") if p in dev.list_packages()]
    print("\n[5] Camera Pipeline Dexopt Status")
    need_compile = []
    for p in cam_apps:
        st = dev.sh_out(f"dumpsys package {p} | grep -m 1 'arm64: \\[status='")
        print(f"  {p:34s} {st.strip()}")
        if "status=speed]" not in st:
            need_compile.append(p)

    # 5. Apply fixes
    actions = []
    if apply:
        print("\n--- APPLYING CAMERA & ISP OPTIMIZATIONS ---")
        if oem == "oplus":
            for ns, k, v in OPLUS_POLL_FLAGS:
                prev, cur = dev.put_setting(ns, k, v)
                print(f"  [{ns}] {k}: {prev} -> {cur}")
                actions.append([ns, k, prev])
        if compile_speed and need_compile:
            for p in need_compile:
                rc, out, err = dev.sh(f"cmd package compile -m speed -f {p}", timeout=300)
                print(f"  [COMPILE speed] {p}: rc={rc} {out or err}")
        # Clear stale Snapchat handle ONLY if camera reported active errors
        if "checkPidStatus" in dev.sh_out("logcat -d -b crash"):
            print("  Detected checkPidStatus crash! Resetting com.snapchat.android handle...")
            dev.sh("am force-stop com.snapchat.android")
        save_json(bdir / "camera_tune_manifest.json", {"settings_prev": actions})

    return {"connects": {f"{k[0]}:dev{k[1]}": v for k, v in cnt.items()}, "cma_free_kb": mem.get("CmaFree", 0), "need_compile": need_compile}


def main() -> None:
    ap = argparse.ArgumentParser(description="Camera, ISP, codec & polling specialist.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--no-compile", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    run(serial=args.serial, apply=args.apply, compile_speed=not args.no_compile)


if __name__ == "__main__":
    main()
