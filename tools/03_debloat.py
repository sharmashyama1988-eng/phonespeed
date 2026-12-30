"""03_debloat.py — Usage-aware surgical OEM debloater with manifest & Doze cleanup."""
from __future__ import annotations

import argparse
from adb_core import AdbDevice, save_json

UNIVERSAL_SAFE = [
    "com.google.android.adservices.api",
    "com.google.mainline.adservices",
    "com.google.mainline.telemetry",
    "com.google.android.feedback",
    "com.google.android.printservice.recommendation",
    "com.android.egg",
    "com.android.bips",
    "com.android.printspooler",
    "com.android.bookmarkprovider",
    "com.android.providers.partnerbookmarks",
    "com.android.email.partnerprovider",
    "com.facebook.appmanager",
    "com.facebook.services",
    "com.facebook.system",
]

UNIVERSAL_OPTIONAL = [
    "com.google.android.apps.wellbeing",
    "com.google.android.apps.restore",
    "com.google.android.projection.gearhead",
    "com.google.android.apps.tachyon",
]

OEM_SAFE = {
    "oplus": [
        "com.heytap.mcs",
        "com.heytap.usercenter",
        "com.heytap.accessory",
        "com.heytap.mydevices",
        "com.heytap.pictorial",
        "com.oplus.cota",
        "com.oplus.powermonitor",
        "com.oplus.logkit",
        "com.oplus.onetrace",
        "com.oplus.obrain",
        "com.oplus.crashbox",
        "com.oplus.qualityprotect",
        "com.oplus.statistics.rom",
        "com.oplus.lfeh",
        "com.daemon.shelper",
        "com.debug.loggerui",
        "com.mediatek.gnssdebugreport",
        "com.taboola.scoop",
        "com.coloros.childrenspace",
        "com.coloros.scenemode",
        "com.coloros.floatassistant",
        "com.coloros.activation",
        "com.coloros.karaoke",
        "com.coloros.operationManual",
        "com.oplus.healthservice",
        "com.oplus.apprecover",
        "com.oplus.voice.crs",
        "com.oplus.trafficmonitor",
        "com.oplus.virtualcomm",
        "com.oplus.virtualcomm2",
        "com.aiunit.aon",
        "com.realme.movieshot",
        "com.realme.smartdrive",
        "com.nearme.gamecenter",
        "com.google.android.setupwizard",
        "android.autoinstalls.config.oppo",
        "com.heytap.htms",
        "com.nearme.instant.platform",
    ],
    "vivo": [
        "com.android.bbklog",
        "com.bbk.iqoo.logsystem",
        "com.vivo.feedback",
        "com.vivo.nps",
        "com.vivo.networkimprove",
        "com.vivo.fuelsummary",
        "com.vivo.Tips",
        "com.vivo.website",
        "com.vivo.cota",
        "com.vivo.game",
        "com.vivo.gamecube",
        "com.vivo.gamewatch",
        "com.vivo.aiengine",
        "com.android.bbk.lockscreen3",
        "com.vivo.desktopstickers",
        "com.vivo.unionpay",
        "com.vivo.widget.cleanspeed",
        "com.vivo.card",
        "com.vivo.musicwidgetmix",
        "com.vivo.timerwidget",
        "com.vivo.widget.gallery",
        "com.vivo.widgetweather",
        "com.vivo.doubletimezoneclock",
        "com.vivo.monochromeicons",
        "com.vivo.video.floating",
        "android.autoinstalls.config.vivo.devices",
    ],
    "xiaomi": [
        "com.miui.msa.global",
        "com.miui.analytics",
        "com.miui.daemon",
        "com.miui.bugreport",
        "com.miui.yellowpage",
        "com.miui.android.fashiongallery",
        "com.xiaomi.mipicks",
    ],
    "samsung": [
        "com.samsung.android.app.spage",
        "com.samsung.android.rubin.app",
        "com.samsung.android.mapsagent",
        "com.samsung.android.ipsgeofence",
        "com.diotek.sec.lookup.dictionary",
    ],
    "stock": [],
}

OEM_OPTIONAL = {
    "oplus": [
        "com.coloros.smartsidebar",
        "com.coloros.weather2",
        "com.coloros.weather.service",
        "com.oplus.cast",
        "com.oplus.linker",
        "com.oplus.melody",
        "com.heytap.browser",
        "com.heytap.cloud",
        "com.heytap.music",
        "com.realmestore.app",
        "com.realmecomm.app",
    ],
    "vivo": [
        "com.vivo.FMRadio",
        "com.vivo.easyshare",
        "com.vivo.floatingball",
        "com.bbk.cloud",
        "com.android.browser",
    ],
    "xiaomi": ["com.miui.videoplayer", "com.miui.player", "com.xiaomi.glgm"],
    "samsung": ["com.samsung.android.bixby.agent", "com.microsoft.skydrive"],
    "stock": [],
}

# Hard safety guard — NEVER disable these even if passed explicitly
NEVER_TOUCH = {
    "android", "com.android.systemui", "com.android.settings", "com.android.phone",
    "com.android.launcher", "com.android.launcher3", "com.android.vending",
    "com.google.android.gms", "com.google.android.dialer",
    "com.google.android.apps.messaging", "com.google.android.inputmethod.latin",
    "com.oplus.camera", "com.oplus.games", "com.oplus.athena", "com.oplus.battery",
    "com.oplus.aiunit", "com.oplus.deepthinker", "com.oplus.smartengine",
    "com.oplus.exsystemservice", "com.oplus.uiengine", "com.oplus.gesture",
    "com.oplus.ota", "com.oplus.sau", "com.oplus.sauhelper", "com.oplus.stdsp",
    "com.oplus.sense.netprediction", "com.oplus.sense.netscore",
    "com.oplus.tai.wifiqoe", "com.oplus.tai.borderpresearch",
    "com.heytap.market", "com.oplus.themestore", "com.coloros.gallery3d",
    "com.coloros.alarmclock", "com.coloros.phonemanager", "com.realme.aiengine",
    "com.android.camera", "com.vivo.alphacamera", "com.vivo.vivo3rdalgoservice",
    "com.vivo.faceui", "com.vivo.fingerprintui", "com.vivo.biometrics",
    "com.vivo.daemonService", "com.vivo.sps", "com.vivo.pem", "com.vivo.abe",
    "com.bbk.updater", "com.vivo.gallery",
    "com.whatsapp", "com.whatsapp.w4b", "com.snapchat.android", "com.instagram.android",
    "com.truecaller", "net.one97.paytm",
}


def run(serial: str | None = None, oem: str = "auto", apply: bool = False, include_optional: bool = False) -> dict:
    dev = AdbDevice(serial=serial, dry_run=not apply)
    info = dev.info()
    target_oem = info["oem"] if oem == "auto" else oem
    bdir = dev.backup_dir()
    print(f"Debloat ({'APPLY' if apply else 'DRY-RUN'}) | {info['brand']} {info['model']} | OEM={target_oem} | optional={include_optional}")

    installed = dev.list_packages()
    already_disabled = dev.list_packages("-d")
    candidates = list(dict.fromkeys(UNIVERSAL_SAFE + OEM_SAFE.get(target_oem, [])))
    optional_pkgs = set(UNIVERSAL_OPTIONAL + OEM_OPTIONAL.get(target_oem, []))
    if include_optional:
        candidates = list(dict.fromkeys(candidates + list(optional_pkgs)))

    # Protect recently used optional apps automatically via usagestats
    opt_present = [p for p in candidates if p in optional_pkgs and p in installed and p not in already_disabled]
    usage = dev.parse_usage_stats(opt_present) if opt_present else {}

    manifest = {
        "oem": target_oem,
        "dry_run": not apply,
        "disabled": [],
        "uninstalled_u0": [],
        "suspended": [],
        "skipped_used": [],
        "already_disabled": [],
        "protected_failed": [],
        "doze_removed": [],
    }

    for pkg in candidates:
        if pkg in NEVER_TOUCH or pkg not in installed:
            continue
        if pkg in already_disabled:
            manifest["already_disabled"].append(pkg)
            continue
        if pkg in usage and usage[pkg]:
            print(f"  [SKIP-USED] {pkg} ({usage[pkg]})")
            manifest["skipped_used"].append((pkg, usage[pkg]))
            continue

        if not apply:
            print(f"  [DRY-RUN DISABLE] {pkg}")
            manifest["disabled"].append(pkg)
            continue

        rc, out, err = dev.sh(f"pm disable-user --user 0 {pkg}")
        comb = (out + " " + err).lower()
        if rc == 0 and "disabled" in comb:
            print(f"  [DISABLED] {pkg}")
            manifest["disabled"].append(pkg)
            continue

        rc2, out2, err2 = dev.sh(f"pm uninstall -k --user 0 {pkg}")
        if rc2 == 0 and "success" in (out2 + " " + err2).lower():
            print(f"  [REMOVED-U0] {pkg}")
            manifest["uninstalled_u0"].append(pkg)
            continue

        rc3, out3, err3 = dev.sh(f"pm suspend --user 0 {pkg}")
        dev.sh(f"am set-standby-bucket {pkg} restricted")
        dev.sh(f"am force-stop {pkg}")
        if rc3 == 0 and "suspended state: true" in out3.lower():
            print(f"  [SUSPENDED] {pkg}")
            manifest["suspended"].append(pkg)
        else:
            print(f"  [RESTRICTED-ONLY] {pkg} ({out2 or err2})")
            manifest["protected_failed"].append((pkg, out2 or err2))

    # Clean disabled apps from Doze whitelist
    wl_raw = dev.sh_out("dumpsys deviceidle whitelist")
    dis_now = dev.list_packages("-d") if apply else (already_disabled | set(manifest["disabled"]))
    for line in wl_raw.splitlines():
        parts = line.split(",")
        if len(parts) >= 2 and parts[0] == "user" and parts[1] in dis_now:
            pkg = parts[1]
            if apply:
                dev.sh(f"dumpsys deviceidle whitelist -{pkg}")
            print(f"  [{'UNWHITELIST' if apply else 'DRY-RUN UNWHITELIST'}] {pkg}")
            manifest["doze_removed"].append(pkg)

    if apply:
        save_json(bdir / "debloat_manifest.json", manifest)
        print(f"\nManifest saved: {bdir / 'debloat_manifest.json'}")
    print(f"Summary: disabled={len(manifest['disabled'])}, removed_u0={len(manifest['uninstalled_u0'])}, suspended={len(manifest['suspended'])}, skipped_used={len(manifest['skipped_used'])}, doze_cleaned={len(manifest['doze_removed'])}")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Usage-aware surgical Android debloater.")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--oem", default="auto", choices=["auto", "oplus", "vivo", "xiaomi", "samsung", "stock"])
    ap.add_argument("--include-optional", action="store_true", help="Include unused optional apps (checks usagestats)")
    ap.add_argument("--apply", action="store_true", help="Execute changes (default is dry-run)")
    args = ap.parse_args()
    run(serial=args.serial, oem=args.oem, apply=args.apply, include_optional=args.include_optional)


if __name__ == "__main__":
    main()
