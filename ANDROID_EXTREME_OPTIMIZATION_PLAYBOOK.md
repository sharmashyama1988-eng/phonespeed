# Android Extreme Optimization Playbook (Zero-Root ADB Master Guide)

> **Scope:** Complete, battle-tested, **zero-root ADB** procedure to optimize **any Android smartphone** across **Camera, RAM, Swap/NANDSwap, CPU/GPU, Storage, ART/Dexopt, Battery, Thermals, UI Smoothness, Private DNS, and Workday Reliability** — with full backups and 1-command rollback.
>
> **Proven on:**
> - **Realme C75 5G (`RMX3943`, MT6835, 6 GB RAM, Realme UI 7.0 / Android 16)**
> - **Vivo Y28s 5G (`V2351`, MT6835, 4 GB RAM, Funtouch OS 15 / Android 15)**
>
> Compatible with **ColorOS / Realme UI / OxygenOS, Funtouch OS / OriginOS, HyperOS / MIUI, One UI, and Stock Android (Pixel/Motorola/Nothing)** with OEM-specific sections included.

---

## Core Safety Rules (Read First)

1. **Always back up first** (`settings`, `pm list packages`, `device_config`) and save every changed key + previous value into a JSON manifest before mutating anything.
2. **Never delete user data** (`pm clear` only on verified disabled bloatware, **never** on Snapchat, WhatsApp, Gallery, banking, or active apps).
3. **Never touch core OS / telecom / payment / biometric packages** (Dialer, SMS, Phone, GMS, Play Store, SystemUI, Launcher, Camera, Fingerprint/Face Unlock, Updater/OTA, Banking/UPI apps).
4. **Check `dumpsys usagestats` and `pm list users` before disabling anything** — never disable an app the user actually uses, and never kill an active App Cloner (`User 999`) profile that contains cloned apps.
5. **Respect Android 15/16 non-root limits:** shell (`uid 2000`) may receive `SecurityException` on `cmd appops set` (`MANAGE_APP_OPS_MODES`), `pm clear` (`CLEAR_APP_USER_DATA`), component-level `pm disable-user`, or allowlisted `device_config` flags (e.g. `activity_manager/use_freezer`). Always read back values after writing to verify.
6. **Do not break active USB tethering (`rndis0`)** — never run `adb reboot` blindly while the PC relies on phone USB tethering, and never flip `tether_offload_disabled=1` when BPF offload is active.
7. **Always verify `stopped=false`** after any `am force-stop` on critical apps (WhatsApp, Instagram, UPI/Banking) so FCM push notifications and calls still wake them up.

---

## Table of Contents

1. [Prerequisites & ADB Setup](#1-prerequisites--adb-setup)
2. [Phase 0 — Atomic Backup & Directory Setup](#2-phase-0--atomic-backup--directory-setup)
3. [Phase 1 — Full Forensic Diagnostics](#3-phase-1--full-forensic-diagnostics)
4. [Phase 2 — RAM Expansion / NANDSwap / zRAM Fix](#4-phase-2--ram-expansion--nandswap--zram-fix)
5. [Phase 3 — Surgical Debloat (All OEMs + Keep Lists)](#5-phase-3--surgical-debloat-all-oems--keep-lists)
6. [Phase 4 — Cache Purge, Leftover Junk & FSTRIM](#6-phase-4--cache-purge-leftover-junk--fstrim)
7. [Phase 5 — ART / Dexopt Smart Compilation](#7-phase-5--art--dexopt-smart-compilation)
8. [Phase 6 — System, CPU/GPU, Blur, Touch, LMKD & Freezer Tuning](#8-phase-6--system-cpugpu-blur-touch-lmkd--freezer-tuning)
9. [Phase 7 — Camera, Front-Cam Polling & Codec Fixes](#9-phase-7--camera-front-cam-polling--codec-fixes)
10. [Phase 8 — Battery, Wakelocks, Private DNS & Reliability](#10-phase-8--battery-wakelocks-private-dns--reliability)
11. [Phase 9 — Clean Reboot & Post-Reboot Verification](#11-phase-9--clean-reboot--post-reboot-verification)
12. [Phase 10 — One-Command Rollback Template](#12-phase-10--one-command-rollback-template)
13. [Phase 11 — Verified Real-World Benchmarks](#13-phase-11--verified-real-world-benchmarks)
14. [Phase 12 — Ready-to-Use 5-Subagent Audit Prompt](#14-phase-12--ready-to-use-5-subagent-audit-prompt)
15. [Troubleshooting FAQ](#15-troubleshooting-faq)

---

## 1. Prerequisites & ADB Setup

### On the Phone
1. **Settings → About device → Version / Build number** → tap **7 times** to unlock Developer Options.
2. **Developer Options → Enable `USB debugging`.**
3. Connect USB cable → set USB mode to **File Transfer (MTP)** (note: charging-only, MIDI, or standalone RNDIS tethering hides the ADB interface).
4. Unlock screen and tap **Allow** (check *Always allow from this computer*) when the RSA prompt appears.

### On Windows PowerShell (5.1)
If `adb` is not in `PATH`, locate it directly:

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
if (-not (Test-Path $adb)) {
    $adb = (Get-ChildItem -Path C:\ -Filter adb.exe -Recurse -ErrorAction SilentlyContinue -Depth 4 | Select-Object -First 1).FullName
}
& $adb devices -l
```

If `adb devices -l` is empty, verify what USB mode Windows sees:

```powershell
Get-PnpDevice -PresentOnly | Where-Object {
    $_.Class -in @('AndroidUsbDeviceClass','WPD','USB','USBDevice') -or
    $_.FriendlyName -match 'Android|ADB|MTP|RNDIS|MIDI|OPPO|Realme|Vivo|Samsung|Xiaomi'
} | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
```

- `unauthorized` → unlock phone & accept prompt.
- `authorizing` → wait 3–5 seconds and re-check.
- `MIDI function` / `RNDIS only` (no `ADB Interface`) → toggle USB debugging OFF/ON or switch USB mode to File Transfer.
- **Multiple devices:** always pass `-s <SERIAL>` to every command:

```powershell
$s = "<YOUR_DEVICE_SERIAL>"
& $adb -s $s shell getprop ro.product.model
```

> **Windows PowerShell tip:** Do not use `&&` or `||` in PowerShell 5.1, and avoid complex nested quotes inside `python -c`. Put multi-step logic in `.py` files and run `python script.py`.

---

## 2. Phase 0 — Atomic Backup & Directory Setup

Run this **before making any change**. Keep separate folders per device serial/model so backups never mix.

```python
# backup_and_diag.py
import subprocess
from pathlib import Path

ADB = r"platform-tools\adb.exe"  # Or full path to your adb.exe
SERIAL = ""  # Set device serial if multiple devices are attached
OUT = Path(__file__).parent / "backup_and_diag"
OUT.mkdir(parents=True, exist_ok=True)

def sh(cmd, timeout=60):
    args = [ADB] + (["-s", SERIAL] if SERIAL else []) + ["shell", cmd]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.stdout.strip(), r.stderr.strip()

BACKUPS = {
    "settings_global.txt": "settings list global",
    "settings_system.txt": "settings list system",
    "settings_secure.txt": "settings list secure",
    "device_config.txt": "cmd device_config list",
    "packages_all.txt": "pm list packages -f",
    "packages_enabled.txt": "pm list packages -e",
    "packages_disabled.txt": "pm list packages -d",
    "packages_3rd.txt": "pm list packages -3",
    "packages_sys.txt": "pm list packages -s",
    "users.txt": "pm list users",
    "doze_whitelist.txt": "dumpsys deviceidle whitelist",
    "props.txt": "getprop",
}

for fname, cmd in BACKUPS.items():
    out, err = sh(cmd)
    (OUT / fname).write_text(out + (f"\nSTDERR:\n{err}" if err else ""), encoding="utf-8")
    print(f"SAVED {fname} ({len(out.splitlines())} lines)")

print("BACKUP COMPLETE:", OUT)
```

---

## 3. Phase 1 — Full Forensic Diagnostics

Collect measurements across every subsystem **before touching a single setting** so you fix real bottlenecks instead of guessing.

### 3.1 Core Identity, Uptime, Load & Hardware
```bash
adb shell "getprop | grep -iE 'ro\.product\.(brand|model|device|name)|ro\.build\.version\.(release|security_patch|oplusrom|realme)|ro\.vivo\.os|ro\.soc\.|ro\.board\.platform|ro\.hardware|low_ram|os_type|fstab_suffix'"
adb shell "uptime; cat /proc/loadavg; free -m"
adb shell "nproc; for c in /sys/devices/system/cpu/cpu*/cpufreq/cpuinfo_max_freq; do echo \$c \$(cat \$c 2>/dev/null); done"
adb shell "for c in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo \$c \$(cat \$c 2>/dev/null); done"
```
**What to look for:**
- Uptime > 7 days + `SUnreclaim > 350 MB` → reboot strongly recommended to clear kernel slab leaks.
- `load average` consistently > 2× core count → background thrashing / runaway daemon.
- `ro.boot.fstab_suffix=emmc` or `/dev/block/mmcblk*` → **eMMC flash** (slow write speed, NANDSwap is devastating).

### 3.2 Memory, Swap, zRAM, CMA & VM Thrashing
```bash
adb shell "cat /proc/meminfo | grep -E 'MemTotal|MemFree|MemAvailable|Cached:|SwapTotal|SwapFree|Slab:|SReclaimable|SUnreclaim|CmaTotal|CmaFree|AnonPages'"
adb shell "dumpsys meminfo | tail -n 35"
adb shell "cat /proc/vmstat | grep -E 'pgmajfault|pswpin|pswpout|allocstall_normal|allocstall_movable|kswapd_low_wmark_hit_quickly|workingset_refault_anon|compact_stall|compact_fail|oom_kill'"
adb shell "dumpsys activity exit-info | grep -E 'LOW_MEMORY|o-kill|ANR|TOO MANY EMPTY' | head -n 60"
```
**Red flags:**
- `MemAvailable < 1.2 GB` (4 GB phone) or `< 2.0 GB` (6 GB phone).
- `CmaFree: 0 kB` → contiguous DMA buffer starvation (causes **Camera/Snapchat hangs & black screens**).
- `SwapTotal > physical RAM` or `pswpout` huge (each page = 4 KB; e.g., `123M pages = 470 GiB written`).
- `allocstall_normal + allocstall_movable` in the thousands → direct memory stalls freezing the UI thread.
- `LOW_MEMORY` kills hitting Camera, Snapchat, Instagram, or GMS repeatedly.

### 3.3 Storage, Cache Sizes & Write Speed (`diskstats` Parser)
```python
# parse_diskstats.py
import re, subprocess
ADB = r"platform-tools\adb.exe"  # Or full path to your adb.exe
ds = subprocess.run([ADB, "shell", "dumpsys diskstats"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
for l in ds.splitlines():
    if any(k in l for k in ["Latency:", "Recent Disk Write", "Data-Free:", "App Size:", "App Data Size:", "App Cache Size:"]):
        print(l)
mn = re.search(r"Package Names: \[(.*?)\]", ds)
ma = re.search(r"App Sizes: \[(.*?)\]", ds)
md = re.search(r"App Data Sizes: \[(.*?)\]", ds)
mc = re.search(r"Cache Sizes: \[(.*?)\]", ds)
if mn and ma and md and mc:
    names = [x.strip().strip('"') for x in mn.group(1).split(",")]
    apps = [int(x.strip()) for x in ma.group(1).split(",")]
    datas = [int(x.strip()) for x in md.group(1).split(",")]
    caches = [int(x.strip()) for x in mc.group(1).split(",")]
    print("\n-- TOP 20 BY CACHE (MB) --")
    for n, a, da, c in sorted(zip(names, apps, datas, caches), key=lambda r: r[3], reverse=True)[:20]:
        print(f"  {n:44s} app={a/1e6:7.1f} data={da/1e6:7.1f} cache={c/1e6:6.1f}")
    print("\n-- TOP 20 BY APP+DATA (MB) --")
    for n, a, da, c in sorted(zip(names, apps, datas, caches), key=lambda r: r[1]+r[2], reverse=True)[:20]:
        print(f"  {n:44s} app={a/1e6:7.1f} data={da/1e6:7.1f} sum={(a+da)/1e6:7.1f}")
```
> **Note:** `dumpsys diskstats` is a daily cached snapshot — uninstalled apps can still appear there, and cache totals don't instantly refresh until the next recalc. Always verify true free space with `df -h /data`.

### 3.4 Runaway Processes, Battery, Wakelocks, Alarms & Thermals
```bash
adb shell "top -b -n 1 -o PID,RES,VIRT,%CPU,%MEM,NAME -s 2 | head -n 35"
adb shell "dumpsys battery"
adb shell "dumpsys thermalservice | head -n 65"
adb shell "dumpsys power | grep -iE 'PARTIAL_WAKE_LOCK|AudioIn|mScreenOffTimeout|mZenMode' | head -n 40"
adb shell "dumpsys batterystats --charged | head -n 120"
adb shell "dumpsys alarm | grep -iE 'wakeup|u0a.*:' | head -n 60"
adb shell "dumpsys content | grep -iE 'FAILED|chromesync|Periodic Syncs' | head -n 40"
```

### 3.5 Camera, Crashes, ANRs & Users (MultiApp / App Clone)
```bash
adb shell "dumpsys media.camera | head -n 120"
adb shell "logcat -d -b crash"
adb shell "dumpsys dropbox | head -n 40"
adb shell "dumpsys dropbox --print data_app_anr 2>/dev/null | grep -E '^(202|Process:|Subject:|Foreground:)' | tail -n 40"
adb shell "dumpsys dropbox --print system_app_anr 2>/dev/null | grep -E '^(202|Process:|Subject:|Foreground:)' | tail -n 40"
adb shell "pm list users"
adb shell "pm list packages --user 999 -3"   # Check if cloned apps actually exist!
adb shell "du -sh /storage/emulated/999/* 2>/dev/null"
```

### 3.6 Display, Frame Jank (`gfxinfo`), Input & Network/DNS
```bash
adb shell "dumpsys display | grep -iE 'mDisplayModeSpecs|mDefaultPeakRefreshRate|refreshRateOverride|supportedModes' | head -n 30"
adb shell "dumpsys SurfaceFlinger | grep -iE 'refresh|missed|Blur|duration' | head -n 30"
adb shell "dumpsys gfxinfo com.android.launcher | grep -E 'Total frames|Janky|50th|90th|95th|99th|GPU|Slow|Missed'"
adb shell "dumpsys gfxinfo com.android.systemui | grep -E 'Total frames|Janky|50th|90th|95th|99th|GPU|Slow|Missed'"
adb shell "settings get secure enabled_input_methods"
adb shell "settings get secure enabled_accessibility_services"
adb shell "settings get secure enabled_notification_listeners"
adb shell "settings get global private_dns_mode; settings get global private_dns_specifier"
adb shell "ping -c 4 -W 2 8.8.8.8; ping -c 4 -W 2 1.1.1.1; ping -c 4 -W 2 dns.adguard-dns.com"
```
**Key diagnostic insight:**
- If `CPU p95/p99` is `40–200 ms` while `GPU p95/p99` is `3–13 ms`, jank is **100% CPU/memory-stall bound** — do **not** force experimental GPU flags like `SkiaVK`. Fix RAM/swap/background contention first!

### 3.7 Usage Stats Check (Before Disabling Any App)
```bash
adb shell "dumpsys usagestats | grep -E 'package=(com\.|in\.|net\.)' | head -n 100"
```
Always check `totalTimeUsed` and `lastTimeUsed` before touching apps like Vendor Browser, Office, Weather, Smart Sidebar, Meet, Games, EasyShare, or Theme Store.

### 3.8 Dexopt Distribution Check
```bash
adb shell "dumpsys package | grep -E 'arm64: \[status=' | sort | uniq -c | sort -nr | head -n 15"
```
If you see `200+` packages at `[status=speed] [reason=cmdline]`, someone previously ran bulk `compile -m speed -a` — wasting **5–10 GB** of storage!

---

## 4. Phase 2 — RAM Expansion / NANDSwap / zRAM Fix

### Check Current State
```bash
adb shell "getprop | grep -iE 'nandswap|extram|ramexpand|swapfile|fusion|vram|zram'"
adb shell "ps -A | grep hybridswap"
adb shell "settings get global zram_enabled"
```

### How It Works & Why Turning It OFF Helps
1. **Physical RAM** (`GB/s` speed, `ns` latency) — active apps.
2. **zRAM** (compressed **inside RAM**, ~`3.2×` ratio) — **fast & safe — keep `zram_enabled=1`!**
3. **RAM Expansion / NANDSwap / Extended RAM** (swapfile on **storage**) — on **eMMC (`11–14 MB/s` write speed)**, this is **100×+ slower** than RAM, causes massive I/O wait, micro-stutters, Camera/Snapchat LMK kills, heat, battery drain, and **hundreds of GiB/day of flash wear**!

### Exact UI Paths to Turn It OFF (Non-Root Persistent)
- **Realme UI / ColorOS / OxygenOS:** `Settings → About device → RAM → RAM Expansion → OFF → Restart`
- **Vivo / iQOO (Funtouch OS):** `Settings → RAM and storage space → RAM → Extended RAM → OFF → Restart`
- **Xiaomi / Redmi / POCO (HyperOS):** `Settings → Additional settings → Memory extension → OFF → Reboot`
- **Samsung (One UI):** `Settings → Device care → Memory → RAM Plus → OFF → Restart`

### Verify After Reboot
```bash
adb shell "getprop persist.sys.oplus.nandswap; getprop persist.sys.oplus.nandswap.swapsize.curr; ps -A | grep hybridswap"
adb shell "cat /proc/meminfo | grep -E 'MemAvailable|SwapTotal|SwapFree'"
```
Expected on ColorOS/Realme UI: `false`, `0`, no `hybridswapd` running, and ZRAM usage drastically lower.

---

## 5. Phase 3 — Surgical Debloat (All OEMs + Keep Lists)

### Safe Removal Commands (Reversible)
```bash
# Preferred (reversible with: pm enable --user 0 <pkg>):
adb shell pm disable-user --user 0 <pkg>

# Fallback if disable-user fails (reversible with: cmd package install-existing <pkg>):
adb shell pm uninstall -k --user 0 <pkg>

# Fallback for protected system adware (reversible with: pm unsuspend --user 0 <pkg>):
adb shell pm suspend --user 0 <pkg>
adb shell am set-standby-bucket <pkg> restricted
adb shell am force-stop <pkg>
```

> **Restore commands:**
> - `adb shell pm enable --user 0 <pkg>`
> - `adb shell cmd package install-existing <pkg>`
> - `adb shell pm unsuspend --user 0 <pkg>`

---

### A. Universal Safe Telemetry / Ads / Unused Junk (All Android Phones)
```text
com.google.android.adservices.api
com.google.mainline.adservices
com.google.mainline.telemetry
com.google.android.feedback
com.google.android.apps.wellbeing         # Only if Digital Wellbeing unused
com.google.android.apps.restore           # Setup-only
com.google.android.projection.gearhead    # Only if Android Auto unused
com.google.android.printservice.recommendation
com.android.egg
com.android.bips
com.android.printspooler
com.android.bookmarkprovider
com.android.providers.partnerbookmarks
com.android.email.partnerprovider
com.facebook.appmanager                   # Meta preinstall bloat (does NOT affect IG/WA!)
com.facebook.services
com.facebook.system
```

### B. Realme / OPPO / OnePlus (ColorOS / Realme UI)
**Safe to disable (verify with `usagestats` first for optional user tools):**
```text
# Tracking, Push, Telemetry, Ads
com.heytap.mcs
com.heytap.usercenter
com.heytap.accessory
com.heytap.mydevices
com.oplus.stdsp                # KEEP if you want Phone Manager install-risk scanning
com.oplus.cota
com.oplus.powermonitor
com.oplus.logkit
com.oplus.onetrace
com.oplus.obrain
com.oplus.crashbox
com.oplus.qualityprotect
com.oplus.statistics.rom
com.oplus.lfeh
com.daemon.shelper
com.debug.loggerui
com.mediatek.gnssdebugreport
com.taboola.scoop

# Heavy Optional / Unused Daemons (check usagestats first!)
com.coloros.smartsidebar       # Uses ~300+ MB RSS!
com.coloros.weather2
com.coloros.weather.service    # Together ~300 MB RSS!
com.coloros.childrenspace
com.coloros.scenemode
com.coloros.floatassistant
com.coloros.activation
com.coloros.karaoke
com.coloros.operationManual
com.oplus.healthservice
com.oplus.apprecover
com.oplus.voice.crs
com.oplus.cast
com.oplus.linker
com.oplus.melody
com.oplus.trafficmonitor
com.oplus.virtualcomm
com.oplus.virtualcomm2
com.aiunit.aon                 # Background front-cam polling (air-gestures/anti-peek)
com.realme.movieshot
com.realme.smartdrive
com.realmestore.app
com.realmecomm.app
com.nearme.gamecenter          # Ad/store app (DIFFERENT from com.oplus.games!)
com.heytap.browser
com.heytap.pictorial
com.heytap.music
com.heytap.cloud
com.oppo.quicksearchbox
com.google.android.setupwizard
android.autoinstalls.config.oppo
```

**Protected system adware (usually blocks `disable-user`/`uninstall` — use `pm suspend`):**
```text
com.heytap.htms                # Contains :ovads bound by exsystemservice (UID 1000)
com.nearme.instant.platform
```

**KEEP ENABLED (Real Boost / Store / Core OPlus Engines):**
```text
com.oplus.athena               # RAM & process manager
com.oplus.battery              # Thermal, charging & power manager
com.oplus.games                # Real HyperBoost / Pro Gamer Mode / FPS engine!
com.oplus.smartengine          # System engine
com.oplus.exsystemservice      # Core extension service
com.oplus.uiengine             # UI rendering engine
com.oplus.uxdesign
com.oplus.camera               # Camera app
com.oplus.aiunit               # AI Camera / Gallery AI models
com.oplus.deepthinker          # App preload & adaptive prediction (optional: keep for preload)
com.realme.aiengine            # Realme AI engine
com.oplus.sense.netprediction  # NetworkSense smart switching
com.oplus.sense.netscore
com.oplus.tai.wifiqoe          # Wi-Fi QoE & 5G/Wi-Fi handoff
com.oplus.tai.borderpresearch
com.oplus.nas / com.oplus.nhs / com.oplus.subsys
com.oplus.ota / com.oplus.sau / com.oplus.sauhelper
com.oplus.securityguard / com.oplus.securitypermission
com.oplus.multiapp             # KEEP if User 999 has cloned apps!
com.oplus.gesture              # KEEP for double-tap-to-wake (disable hover/eye flags instead!)
com.coloros.phonemanager
com.coloros.gallery3d
com.heytap.market              # If user uses App Market (turn off auto-update in settings!)
com.oplus.themestore           # If user uses Theme Store
```

### C. Vivo / iQOO (Funtouch OS / OriginOS)
**Safe to disable:**
```text
com.android.bbklog
com.bbk.iqoo.logsystem
com.vivo.feedback
com.vivo.nps
com.vivo.networkimprove
com.vivo.fuelsummary
com.vivo.Tips
com.vivo.website               # Often protected -> bg restrict
com.vivo.cota                  # Often protected -> bg restrict
com.vivo.game
com.vivo.gamecube
com.vivo.gamewatch             # Often protected -> bg restrict
com.vivo.aiengine
com.vivo.doubleinstance        # ONLY if pm list users has no cloned user!
com.vivo.floatingball          # Check usagestats first
com.android.browser            # Only if duplicate of Chrome/Vivo Browser
com.android.bbk.lockscreen3    # Lockscreen Magazine ads
com.vivo.desktopstickers
com.vivo.unionpay
com.vivo.widget.cleanspeed
com.vivo.card
com.vivo.musicwidgetmix
com.vivo.timerwidget
com.vivo.widget.gallery
com.vivo.widgetweather
com.vivo.doubletimezoneclock
com.vivo.monochromeicons
com.vivo.FMRadio
com.vivo.easyshare             # Check usagestats first
com.vivo.video.floating
com.bbk.cloud                  # Check usagestats first
android.autoinstalls.config.vivo.devices
```
**NEVER touch on Vivo:** `com.android.camera`, `com.vivo.alphacamera`, `com.vivo.vivo3rdalgoservice`, `com.vivo.faceui`, `com.vivo.fingerprintui`, `com.vivo.fingerprintvit`, `com.vivo.biometrics`, `com.vivo.daemonService`, `com.vivo.sps`, `com.vivo.pem`, `com.vivo.abe`, `com.vivo.upslide`, `com.vivo.recents`, `com.bbk.updater`, `com.vivo.gallery`, and any financing/EMI app.

### D. Quick Reference — Other OEMs
- **Xiaomi / HyperOS / MIUI:** `com.miui.msa.global` (ads), `com.miui.analytics`, `com.miui.daemon`, `com.xiaomi.joyose` *(optional — affects some game FPS tables, test carefully)*, `com.miui.bugreport`, `com.miui.yellowpage`, `com.xiaomi.mipicks` (GetApps), `com.miui.android.fashiongallery` (Wallpaper Carousel), `com.miui.videoplayer`, `com.miui.player`. Keep `com.miui.securitycenter` & `com.miui.powerkeeper` (never uninstall!).
- **Samsung / One UI:** `com.samsung.android.app.spage` (Samsung Free), `com.samsung.android.game.gametools` / `gamehome` *(only if unused)*, `com.samsung.android.bixby.agent` *(if unused)*, `com.samsung.android.rubin.app` (Customization Service), `com.microsoft.skydrive` *(if unused)*, `com.samsung.android.mapsagent`, `com.samsung.android.ipsgeofence`, `com.diotek.sec.lookup.dictionary`.
- **Clean Doze Whitelist of Disabled Apps:**
```bash
adb shell dumpsys deviceidle whitelist
# Remove any disabled bloat package that is still exempted from Doze:
adb shell dumpsys deviceidle whitelist -<disabled_pkg>
```

### E. Remove Empty `MultiApp` / App Cloner Profile (`User 999`)
**ONLY execute if `pm list packages --user 999 -3` is EMPTY AND `/storage/emulated/999` contains no user files!**
```bash
adb shell pm list users
adb shell pm list packages --user 999 -3
adb shell du -sh /storage/emulated/999/* 2>/dev/null
# If 100% empty:
adb shell am stop-user -f 999
adb shell pm remove-user 999
```
Permanently frees **~300–400 MB RSS** (stops duplicate `gms`, `google.android.as`, `ext.services` + duplicate location wakeups!).

### F. Background Restrictions for Heavy Non-Essential 3rd-Party Apps
Restrict food, shopping, OTT, and rarely used apps — **leave WhatsApp, Calls, SMS, Truecaller, UPI/Banking, Snapchat, Maps (navigation), Spotify (bg audio), and Camera unrestricted!**
```bash
# Heavy non-essential apps (shopping/food/OTT/rare):
adb shell am set-standby-bucket <pkg> restricted
adb shell cmd appops set <pkg> RUN_ANY_IN_BACKGROUND ignore   # May be blocked on Android 16

# Social apps needing FCM push without idle RAM hoarding (e.g. Instagram):
adb shell am set-standby-bucket com.instagram.android frequent
```

---

## 6. Phase 4 — Cache Purge, Leftover Junk & FSTRIM

```bash
# 1. Trim ALL reclaimable app caches across the device (ZERO data/logins/chats lost!)
adb shell pm trim-caches 999999999999

# 2. Clear external cache folders of heavy apps
for d in com.android.chrome com.google.android.youtube com.instagram.android com.vivo.browser com.yozo.vivo.office com.heytap.market; do
    adb shell "rm -rf /sdcard/Android/data/$d/cache/* 2>/dev/null || true"
done

# 3. Clear leftover internal data of ALREADY-DISABLED pure junk (skip GPay/cloud/setup/restore!)
for p in com.android.traceur com.oppo.quicksearchbox com.heytap.browser com.heytap.music com.taboola.scoop com.realmestore.app; do
    adb shell pm clear --user 0 $p   # Note: Android 16 may deny this with SecurityException
done

# 4. Delete leftover external Android/data folders of ALREADY-DISABLED junk apps
adb shell "rm -rf /storage/emulated/0/Android/data/com.realmestore.app /storage/emulated/0/Android/data/com.oppo.quicksearchbox /storage/emulated/0/Android/data/com.heytap.browser"

# 5. Remove stale App Market APK installers (verify with ls -lh first!)
adb shell "ls -lh /storage/emulated/0/Android/data/com.heytap.market/files/pkg/ 2>/dev/null"

# 6. Run NAND TRIM (crucial on eMMC / F2FS after freeing gigabytes!)
adb shell sm fstrim

# 7. Verify true free space
adb shell df -h /data
```

### Safe Manual In-App Storage Cleanups (Never Auto-Delete!)
- **Snapchat (`6+ GB` common):** `Snapchat → Settings → Clear Cache` *(NEVER Android `pm clear`!)*
- **WhatsApp `Sent` duplicates (`1+ GB`):** `WhatsApp → Settings → Storage and data → Manage storage`
- **Gallery Trash & Voice Recorder Trash:** empty *Recently Deleted* manually after review
- **Google Speech Services (`com.google.android.tts`):** delete unused offline voice packs
- **Gallery `blob_cache`:** safe to rebuild if needed, trades temporary thumbnail reload lag

---

## 7. Phase 5 — ART / Dexopt Smart Compilation

**Golden Rule:**
- **Core daily-driver / UI / Camera apps → `speed`** (100% native AOT — zero JIT lag!).
- **Other enabled apps → `speed-profile`** (hot paths native, dead unused code removed — lean storage & RAM mmap!).
- **Disabled apps → `verify`** (zero wasted `.odex/.art` bloat!).
- **Never run `cmd package compile -m speed -a` on 128 GB phones** — it bloats `/data` by **5–10 GB** with zero smoothness benefit for unused apps!

### Core Apps to Keep / Compile at `speed`
```bash
# Realme / ColorOS / OxygenOS:
for p in com.oplus.camera com.coloros.gallery3d com.android.launcher com.android.systemui com.snapchat.android com.whatsapp com.instagram.android com.google.android.inputmethod.latin com.android.settings com.google.android.dialer com.android.phone com.oplus.games com.google.android.providers.media.module com.android.chrome; do
    adb shell cmd package compile -m speed -f $p
done

# Vivo / Funtouch OS (add Vivo camera helpers!):
for p in com.android.camera com.vivo.alphacamera com.vivo.vivo3rdalgoservice com.android.launcher3 com.android.systemui com.snapchat.android; do
    adb shell cmd package compile -m speed -f $p
done
for p in com.whatsapp com.whatsapp.w4b com.instagram.android; do
    adb shell cmd package compile -m speed-profile -f $p
done
```

### Reclaim Bloated `speed` Compiled Code on Non-Essential Apps
```python
# trim_dexopt.py (reclaimed 5.93 GB on RMX3943 with 0 fails and 0 smoothness loss!)
import re, subprocess, time

ADB = r"platform-tools\adb.exe"  # Or full path to your adb.exe
SERIAL = ""
KEEP_SPEED = {
    "android", "com.oplus.camera", "com.snapchat.android", "com.whatsapp",
    "com.instagram.android", "com.android.launcher", "com.android.systemui",
    "com.coloros.gallery3d", "com.google.android.inputmethod.latin",
    "com.android.settings", "com.google.android.dialer", "com.android.phone",
    "com.oplus.games", "com.google.android.providers.media.module", "com.android.chrome",
}

def sh(cmd, timeout=300):
    args = [ADB] + (["-s", SERIAL] if SERIAL else []) + ["shell", cmd]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout).stdout.strip()

disabled = {l.replace("package:", "").strip() for l in sh("pm list packages -d").splitlines() if l.startswith("package:")}
dump = sh("dumpsys package dexopt", 90)
if "Dexopt state:" not in dump:
    dump = sh("dumpsys package", 120)

targets, cur = [], None
for line in dump.splitlines():
    m = re.match(r"^\s*\[([a-zA-Z0-9_.]+)\]\s*$", line)
    if m:
        cur = m.group(1)
        continue
    if cur and "[status=speed]" in line and "[reason=cmdline]" in line and cur not in KEEP_SPEED and cur not in targets:
        targets.append(cur)

cmds = [f"cmd package compile -m {'verify' if p in disabled else 'speed-profile'} -f {p}" for p in targets]
for i in range(0, len(cmds), 40):
    sh("; ".join(cmds[i:i+40]), 300)
    print(f"Batch {i//40 + 1} done")
sh("sm fstrim", 120)
print("Done! Recompiled", len(targets), "packages.")
```

---

## 8. Phase 6 — System, CPU/GPU, Blur, Touch, LMKD & Freezer Tuning

### Universal Android 13–16 Safe Tweaks
```bash
# 2x faster, still smooth animations (never 0.0 - some apps expect Animator callbacks)
adb shell settings put global window_animation_scale 0.5
adb shell settings put global transition_animation_scale 0.5
adb shell settings put global animator_duration_scale 0.5

# Enable Cached Apps Freezer (0% CPU for frozen background apps)
adb shell settings put global cached_apps_freezer enabled
adb shell cmd device_config put activity_manager use_freezer true   # May be allowlist-denied on Android 16

# Disable GPU-heavy window blurs & predictive back overhead
adb shell settings put global disable_window_blurs 1
adb shell settings put global enable_back_animation 0

# Stop 24/7 background scanning & logging
adb shell settings put global activity_starts_logging_enabled 0
adb shell settings put global wifi_verbose_logging 0
adb shell settings put global wifi_scan_always_enabled 0
adb shell settings put global ble_scan_always_enabled 0
adb shell settings put global adaptive_battery_management_enabled 1
adb shell settings put global app_standby_enabled 1

# Snappier touch response (400 ms -> 300 ms)
adb shell settings put secure long_press_timeout 300

# Anti-thrash LMKD & balanced cached process cap
# Use 16 on 4 GB RAM, 16-20 on 6 GB RAM!
adb shell settings put global activity_manager_constants max_cached_processes=16,max_phantom_processes=16
adb shell cmd device_config put activity_manager max_cached_processes 16
adb shell cmd device_config put activity_manager max_phantom_processes 16
adb shell cmd device_config put activity_manager bg_current_drain_auto_restrict_abusive_apps_enabled true
adb shell cmd device_config put lmkd_native thrashing_limit_critical 100
```

### Realme UI / ColorOS Extra Tuning
```bash
# Disable ColorOS material/animation blurs (big Mali GPU win)
adb shell settings put system animationBlurrySwitch 0
adb shell settings put system system_material_blur_enable 0

# Disable hidden ads, recommendations, telemetry & leftover Lockscreen Magazine flags
adb shell settings put global upload_apk_enable 0
adb shell settings put global send_action_app_error 0
adb shell settings put global recommend_install_switch 0          # Note: ColorOS may reset on boot
adb shell settings put global oplus_customize_system_stable_plan_switch 0
adb shell settings put global oppo_pictorial_auto_play 0
adb shell settings put global oppo_pictorial_enable_play 0
adb shell settings put system recommend_ad 0
adb shell settings put system instant_usage_stats_user_consent 0
adb shell settings put system oplus_customize_cta_user_experience 0
adb shell settings put system oplus_customize_cta_update_pictorial 0
adb shell settings put system keyguard_apk_show_pictorial 0
adb shell settings put system pictorial_enable 0
adb shell settings put system oplus_disable_pictorial_alive 1
adb shell settings put secure qs_scene_recommendation_enable 0
adb shell settings put secure glance_enabled 0
adb shell settings put secure system_sidebar_state 0
adb shell settings put secure system_sidebar_visible 0
```
- **About `high_performance_mode_on`:** Keep **`0`** for normal/workday battery & thermals (MT6835 `sugov_ext` already boosts to 2.4 GHz on demand). Set `1` only for short plugged-in/heavy gaming sessions.

### Vivo / Funtouch OS Extra Tuning
```bash
adb shell settings put system user_experience_improve_plan 0
adb shell settings put system enhanced_dynamic_effects 0
```

### Remove Uninstalled Ghost Keyboards (`enabled_input_methods`)
Check `adb shell settings get secure enabled_input_methods` — if an uninstalled IME appears (e.g. `com.flashkeyboard.leds`), filter it out cleanly in Python and write back the remaining valid entries.

---

## 9. Phase 7 — Camera, Front-Cam Polling & Codec Fixes

### 1. Stop Hidden Front-Camera AON Polling (ColorOS / Realme UI — Huge #1 Camera & Battery Fix!)
On `RMX3943`, `com.oplus.gesture` opened the **front camera 26 times (25.7 min, `150 mAh` = 93.6% of all camera drain!)** causing contention with Camera/Snapchat. Turn off the polling toggles while keeping **double-tap-to-wake** intact:

```bash
adb shell settings put system oplus_customize_smart_eye_protect_enable 0
adb shell settings put system oplus_customize_gesture_screen_hovering 0
adb shell settings put system oplus_space_gesture_special_operate 0
adb shell settings put system switch_gaze_fade_ringtone 0
adb shell settings put system double_ear_switch 0
adb shell settings put secure air_view_toggle 0                     # May be OEM-locked
adb shell settings put secure deepfake_face_detect_whatsapp_switch 0  # Orphan if support=0
```
*(Do **not** disable `com.oplus.gesture` itself. If `dumpsys media.camera` still shows `com.oplus.gesture` polling `device 1`, test `cmd appops set com.oplus.gesture CAMERA ignore` on Android 14/15.)*

### 2. Fix Camera / Snapchat Hangs (Especially on 4 GB Phones like Vivo Y28s)
- Root causes: `CmaFree = 0 kB`, swap thrashing on eMMC, `1.37+ GB` Snapchat cache, stale Camera2 client (`SecurityException: checkPidStatus:2229`), and uncompiled JIT spikes.
- Fix order:
  1. Turn OFF Extended RAM / RAM Expansion.
  2. Disable background bloatware + purge caches + `sm fstrim`.
  3. Compile `camera`, `alphacamera`, `vivo3rdalgoservice`, `snapchat`, `launcher`, `systemui` with **`-m speed -f`**.
  4. `am force-stop com.snapchat.android` (clears stale Camera2 handle), then **reboot** to reset `camerahalserver` + restore full `CmaFree`!
  5. Verify `dumpsys media.camera` shows `Active Camera Clients: []` and zero `checkPidStatus` errors in `logcat -b crash`.

### 3. Codec / Thermal Notes (MT6835 Dimensity 6300)
- **No HW AV1 decoder** (`c2.android.av1-dav1d.decoder` runs on CPU at ~`167 ms` latency!) — HEVC/AVC/VP9 are hardware accelerated.
- `ro.camera.temperature.limit=420` (42.0°C) — read-only vendor prop; reducing idle CPU/background polling keeps **8–10°C** thermal headroom.
- Keep `ro.camera.disableJpegR=true` on SDR LCD panels.

---

## 10. Phase 8 — Battery, Wakelocks, Private DNS & Reliability

### 1. Screen Timeout & Low-Battery Safety Net
```bash
# Prevent accidental 30-min screen-on drain (use 60000 for 1 min or 120000 for 2 min)
adb shell settings put system screen_off_timeout 120000

# Auto Power Saver at 15% (prevents mid-day 0% shutdown)
adb shell settings put system power_save_open_level 15
adb shell settings put system power_save_open_level_switch 1
```

### 2. Clear Stuck `AudioIn` Ghost Hotword Mic Wakelock
```bash
# If dumpsys power shows long PARTIAL_WAKE_LOCK 'AudioIn' from googlequicksearchbox:
adb shell am force-stop com.google.android.googlequicksearchbox
# Permanent UI fix: Google App → Settings → Voice → "Hey Google & Voice Match" → OFF
```

### 3. Fastest Encrypted Private DNS (Benchmark First!)
Always ping from the device on your ISP before picking:
- On our test ISP: **`dns.google` = `7.5 ms`**, `1.1.1.1` = `26.8 ms`, `dns.adguard-dns.com` = **`67–268 ms` (and can break UPI/banking!)**.

```bash
adb shell settings put global private_dns_specifier dns.google
adb shell settings put global private_dns_mode hostname
# Test:
adb shell ping -c 2 -W 2 google.com
```
*(Use `opportunistic` or `off` temporarily if a captive portal Wi-Fi fails to load login page.)*

### 4. Harden Calls, OTPs, UPI & Morning Alarms Against Doze
```bash
# Whitelist ONLY critical apps (examples — adjust for user's bank/UPI apps):
adb shell dumpsys deviceidle whitelist +net.one97.paytm
adb shell dumpsys deviceidle whitelist +com.google.android.dialer
adb shell dumpsys deviceidle whitelist +com.google.android.apps.messaging
adb shell dumpsys deviceidle whitelist +net.one97.paytm  # + your bank/UPI app package

# Verify WhatsApp, Instagram, UPI apps are NOT stuck in stopped=true!
for p in com.whatsapp com.instagram.android net.one97.paytm com.snapchat.android com.truecaller; do
    echo -n "$p: "
    adb shell dumpsys package $p | grep -m 1 'User 0:'
done

# If any critical app shows stopped=true, launch it once to restore FCM push & calls:
adb shell monkey -p com.whatsapp -c android.intent.category.LAUNCHER 1
adb shell input keyevent KEYCODE_HOME

# Verify next morning alarm is armed:
adb shell dumpsys alarm | grep -m 2 'alarmclock'
```

### 5. Quick Manual UI Tweaks
- **App Market → Settings:** `Auto update apps` → **Do not auto update apps**, `Notification alert` → **Off**.
- **Google Accounts (if 3+ accounts logged in):** disable Chrome/Calendar/Tasks/Location Reporting sync on unused secondary accounts (eliminates thousands of failed sync wakeups).
- **Charge overnight on original fast charger** if battery < 50% (leave 80% cap OFF before a heavy workday; enable Smart Charging on regular days).

---

## 11. Phase 9 — Clean Reboot & Post-Reboot Verification

Reboot once after finishing Phases 2–8 (when USB tethering is not needed):

```bash
adb reboot
```

Wait for boot complete, unlock phone, re-enable USB debugging if the OEM resets USB mode to MIDI/Charging, then run:

```bash
adb shell "getprop sys.boot_completed; uptime; cat /proc/loadavg"
adb shell "cat /proc/meminfo | grep -E 'MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree|SUnreclaim|CmaFree'"
adb shell "dumpsys meminfo | grep -E 'Free RAM:|Used RAM:|ZRAM:'"
adb shell "getprop persist.sys.oplus.nandswap; getprop persist.sys.oplus.nandswap.swapsize.curr; ps -A | grep hybridswap"
adb shell "pm list users; ps -A | grep u999"
adb shell "df -h /data"
adb shell "pm list packages -d | wc -l"
adb shell "dumpsys thermalservice | grep -A 6 'Current temperatures from HAL'"
adb shell "dumpsys media.camera | grep -A 3 'Active Camera Clients:'"
adb shell "logcat -d -b crash"
adb shell "settings get global window_animation_scale; settings get global disable_window_blurs; settings get global cached_apps_freezer; settings get global private_dns_mode; settings get global private_dns_specifier; settings get system screen_off_timeout; settings get system power_save_open_level_switch; settings get secure long_press_timeout"
```

---

## 12. Phase 10 — One-Command Rollback Template

Log every change into `changes_manifest.json` and keep this rollback script alongside it:

```python
# rollback.py
import json, subprocess
from pathlib import Path

ADB = r"platform-tools\adb.exe"  # Or full path to your adb.exe
SERIAL = ""  # Set if multiple devices
m = json.loads(Path("changes_manifest.json").read_text(encoding="utf-8"))

def sh(cmd):
    args = [ADB] + (["-s", SERIAL] if SERIAL else []) + ["shell", cmd]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.stdout.strip(): print(" ", r.stdout.strip())
    if r.stderr.strip(): print("  ERR:", r.stderr.strip())

for p in m.get("disabled", []):
    sh(f"pm enable --user 0 {p}")
for p in m.get("uninstalled_u0", []):
    sh(f"cmd package install-existing {p}")
for p in m.get("suspended", []):
    sh(f"pm unsuspend --user 0 {p}")
for ns, k, old in m.get("settings_prev", []):
    sh(f"settings delete {ns} {k}" if old in ("null", "", None) else f"settings put {ns} {k} '{old}'")
for ns, k, old in m.get("dc_prev", []):
    sh(f"cmd device_config delete {ns} {k}" if old in ("null", "", None) else f"cmd device_config put {ns} {k} {old}")
if m.get("enabled_ime_prev"):
    ime = m["enabled_ime_prev"]
    sh(f"settings put secure enabled_input_methods '{ime}'")
for p in m.get("bg_restricted", []):
    sh(f"cmd appops set {p} RUN_ANY_IN_BACKGROUND default")
    sh(f"am set-standby-bucket {p} active")
for p in m.get("doze_removed", []):
    sh(f"dumpsys deviceidle whitelist +{p}")
for p in m.get("doze_added", []):
    sh(f"dumpsys deviceidle whitelist -{p}")

print("ROLLBACK COMPLETE. Reboot recommended.")
```

---

## 13. Phase 11 — Verified Real-World Benchmarks

### Case 1: Realme C75 5G (`RMX3943` — 6 GB RAM, Dimensity 6300, Realme UI 7.0 / Android 16)
| Metric | Before | After (Post-Reboot) | Delta |
|---|---|---|---|
| `MemAvailable` | `1,986 MB` | **`2,680 MB`** | **`+694 MB`** |
| ZRAM / Swap Used | `2,295 MB` (`728 MB` phys) | **`898 MB`** (`260 MB` phys) | **`-61%`** |
| NANDSwap (`4 GB` eMMC) | ON (`470 GiB` write / 48h) | **`OFF`** (`hybridswapd` gone) | **Thrashing eliminated** |
| Kernel `SUnreclaim` | `387 MB` | **`303 MB`** | **`-84 MB`** |
| `/data` Free Space | `52 GB` (`50%` used) | **`62 GB`** (`40%` used) | **`+10–11 GB`** (`+5.93 GB` from dexopt!) |
| Disabled Packages | `46` | **`79`** | **`+33` net** *(stores & boost kept!)* |
| `MultiApp` (`User 999`) | Running (`3` dup procs) | **Removed (`0` procs)** | **`~300–400 MB` RSS saved** |
| Front-Cam Polling | `26× / 25.7 min` (`150 mAh`) | **All 5 toggles `= 0`** | **93.6% cam drain eliminated** |
| Private DNS | `off` (AdGuard `67–268 ms`) | **`dns.google` DoT** | **`7.5 ms` DNS RTT, `0%` loss** |
| Screen Timeout / Power Saver | `30 min` / OFF | **`2 min` / ON @ `15%`** | **Workday-safe** |
| Crashes | LMK kills `13×` Cam, `10×` Snap | **None** | **Fixed** |

### Case 2: Vivo Y28s 5G (`V2351` — 4 GB RAM, Dimensity 6300, Funtouch OS 15 / Android 15)
| Metric | Before | After (Post-Reboot) | Delta |
|---|---|---|---|
| `MemAvailable` | `609 MB` | **`1,621 MB`** | **`+1,012 MB` (2.66×)** |
| Swap / ZRAM Used | `2,249 MB` | **`70 MB`** | **`-96.9%`** |
| Total Used RAM | `4,690 MB` | **`2,491 MB`** | **`-47%`** |
| Kernel `SUnreclaim` | `446 MB` | **`232 MB`** | **`-214 MB`** |
| `/data` Free Space | `39 GB` (`63%` used) | **`61 GB`** (`42%` used) | **`+22 GB`** (`20.5 GB` cache purged!) |
| Idle CPU/GPU Temp | `51.6°C` (`59.8°C` peak) | **`38.2°C`** | **`-13.4°C`** |
| I/O Wait (`%iow`) | `56%` | **`0%`** | **Eliminated** |
| Disabled Packages | `4` | **`48`** (`+44` disabled) | **Persisted** |
| Snapchat / Camera | `checkPidStatus` crash + ANRs | **`status=speed`, 0 errors** | **Hang fixed** |

---

## 14. Phase 12 — Ready-to-Use 5-Subagent Audit Prompt

When connecting a **new phone** (e.g., OPPO A6x 5G), run this exact multi-agent audit workflow:

1. **Agent 1 — Full System Performance Auditor:** `settings`, `device_config`, `props`, `dropbox`, `exit-info`, `account` syncs, `alarm`, `deviceidle whitelist`, `logcat -b crash`, hidden OEM ad/telemetry flags.
2. **Agent 2 — Camera & ISP Specialist:** `dumpsys media.camera` (catch polling daemons like `com.oplus.gesture` or `faceui`!), HAL/codec/thermal props, `media_codecs_c2.xml` (AV1 HW check), `appops`, quick-launch flags.
3. **Agent 3 — Battery, Thermal & Reliability Guardian:** `batterystats --charged`, `dumpsys power` (`AudioIn`/partial wakelocks), `alarm`, `jobscheduler`, `thermalservice`, `screen_off_timeout`, auto power saver, `stopped=true` critical-app audit, morning alarm check.
4. **Agent 4 — Storage & RAM Surgeon:** `dumpsys meminfo` (PSS/RSS + WebView sandboxes!), `/proc/vmstat`, `CmaFree`, `NANDSwap`/`hybridswapd`, `pm list users` (`User 999`), `diskstats`, `/sdcard` largest folders, `f2fsFragScore`, stale APKs, disabled-app leftovers.
5. **Agent 5 — UI Smoothness, Input & Network Latency Tuner:** `SurfaceFlinger`, `display` refresh caps, `gfxinfo` CPU vs GPU p50/p90/p95/p99, `enabled_input_methods`, `accessibility_services`, `long_press_timeout`, Wi-Fi/5G/VoWiFi, Private DNS RTT benchmark (`8.8.8.8` vs `1.1.1.1` vs `adguard`), USB tethering BPF offload check.

**Rule for all 5 agents:** *STRICTLY READ-ONLY on device. Write separate `.py` parsers per agent. Cite exact measured evidence (`PID`, `MB`, `%`, `ms`, exact setting key/value) and classify every suggestion as `HIGH-IMPACT SAFE WIN`, `MODERATE / TRADE-OFF`, or `ALREADY OPTIMAL / DO NOT TOUCH`.*

---

## 15. Troubleshooting FAQ

> **Python Automation Suite:** All manual phases above are fully automated (dry-run by default, auto-backup, and 1-command rollback) inside `phonespeed.py` + `tools/` — see **[TOOLS_GUIDE.md](./TOOLS_GUIDE.md)** for complete CLI & interactive usage.

| Problem | Cause & Exact Fix |
|---|---|
| `adb devices` empty after reboot | OEM reset USB to MIDI/Charging. Unlock phone → toggle USB debugging or select File Transfer (MTP). |
| `SecurityException: MANAGE_APP_OPS_MODES` | Normal on Android 16 for shell `uid 2000`. Use `pm disable-user`, `pm suspend`, or `am set-standby-bucket` instead. |
| `SecurityException: CLEAR_APP_USER_DATA` | Normal on Android 16 for disabled system apps. Clear external `Android/data/<pkg>` leftovers or clear via App Info UI. |
| `DELETE_FAILED_USER_RESTRICTED` / `INTERNAL_ERROR` | OEM-protected system package. Apply `pm suspend --user 0 <pkg>` + `restricted` bucket + `am force-stop`. |
| `recommend_install_switch` resets to `1` on boot | ColorOS restores it at boot — harmless; ignore or leave as-is. |
| WhatsApp / Bank alerts stop after `force-stop` | App entered `stopped=true`. Open app once (or `monkey -p <pkg> -c android.intent.category.LAUNCHER 1`) to restore `stopped=false`. |
| `pm remove-user 999` returns error but disappears | ColorOS quirk — verify with `pm list users`, then run `am stop-user -f 999` and reboot to clear leftover `u999` processes. |
| Private DNS breaks captive-portal Wi-Fi or UPI | Temporarily set `settings put global private_dns_mode opportunistic` (or switch specifier to `dns.google` instead of ad-blocking DNS). |
| Theme Store / App Market asks for login after debloat | Re-enable `com.heytap.usercenter` (`pm enable --user 0 com.heytap.usercenter`). |
| Want to undo everything | Run `python rollback.py` from your device backup folder and reboot once. |
