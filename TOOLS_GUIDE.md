# PhoneSpeed Python Automation Tools — Complete Usage Guide

All scripts in this folder use **pure Python 3 standard library** (zero `pip install` needed) and **safe DRY-RUN by default** on every mutating tool (nothing changes on your phone unless you explicitly pass `--apply`, `--fix`, or `--remove`).

---

## Folder Structure

```text
phonespeed\
├── setup.bat                                  # 1-click dependency installer (Python 3 + official ADB + PATH)
├── main.bat                                   # Double-click launcher (opens colored interactive CLI!)
├── phonespeed.py                              # Master interactive menu & full-auto CLI
├── ANDROID_EXTREME_OPTIMIZATION_PLAYBOOK.md   # Manual step-by-step playbook & benchmarks
├── TOOLS_GUIDE.md                             # This usage guide
├── backups\                                   # Auto-created per device (settings/manifests/reports)
└── tools\
    ├── setup_deps.ps1                         # PowerShell installer invoked by setup.bat
    ├── adb_core.py                            # Shared ADB auto-discovery, OEM detection & safety core
    ├── 01_backup.py                           # Full atomic backup
    ├── 02_diagnose.py                         # Deep forensic scanner (JSON + Markdown report)
    ├── 03_debloat.py                          # Usage-aware OEM debloater + Doze cleanup
    ├── 04_clean_storage.py                    # Cache purge, disabled-app leftovers & fstrim
    ├── 05_dexopt_tuner.py                     # Smart ART/Dexopt optimizer (keep core speed + trim bloat)
    ├── 06_tune_system.py                      # System, blur, touch, LMKD, camera-polling & DNS tuner
    ├── 07_reliability_guard.py                # Call/SMS/UPI/alarm/camera health checker & fixer
    ├── 08_user999_audit.py                    # Empty MultiApp / App Cloner User 999 inspector/cleaner
    ├── 09_live_monitor.py                     # Real-time RAM/Swap/CMA/Thermal/Load/Camera monitor
    ├── 10_rollback.py                         # Universal 1-command rollback from saved manifests
    ├── 11_battery_wakelocks.py                # Battery health, drain, wakelock, alarm, job & sync auditor/fixer
    ├── 12_camera_isp_tuner.py                 # Camera/ISP, HW AV1 check, front-cam polling & speed compile
    ├── 13_network_dns_tuner.py                # Wi-Fi/5G/tether audit + 4-provider Private DNS RTT benchmark
    ├── 14_display_touch_tuner.py              # Refresh rate, blurs, gfxinfo CPU vs GPU jank & touch tuner
    ├── 15_ram_swap_doctor.py                  # RAM, zRAM, NANDSwap, CMA, slab, VM thrash & LMK doctor
    ├── 16_storage_forensics.py                # F2FS, trash, WA Sent, APKs & disabled-app leftovers hunter
    ├── 17_app_manager.py                      # Search/enable/disable/bucket/usage/compile/restrict-heavy CLI
    └── 18_report_compare.py                   # Before/After snapshots & standalone HTML scorecard dashboard
```

---

## Easiest Way — Double-Click `main.bat`

1. Phone ko USB cable se lagao (**USB Debugging ON**, **File Transfer** mode).
2. `phonespeed\main.bat` par **double-click** karo.
3. Ek colored console khulega with live status bar (Model, Android, OEM, Free RAM, Swap, CMA, `/data` Free, Battery, USB Tether badge!).
4. Bas number type karo: **`1`–`18`** kisi bhi tool ke liye, **`A`** full auto mode (safe dry-run ya apply), **`S`** device switch, **`R`** refresh, **`D`** open `.md` guides, **`Q`** quit.

---

## Quick Start (PowerShell CLI)

Open **PowerShell** inside `phonespeed`:

```powershell
cd path\to\phonespeed

# 1. Check connected phones (must show "device", not "unauthorized")
python phonespeed.py --list-devices

# 2. Launch interactive menu (easiest way!)
python phonespeed.py

# OR run full pipeline in SAFE DRY-RUN first (zero changes on phone):
python phonespeed.py --full-auto

# 3. After reviewing dry-run output, apply everything safely (auto-backups first!):
python phonespeed.py --full-auto --apply

# Multiple phones connected? Always pass --serial:
python phonespeed.py --serial <SERIAL> --full-auto --apply
```

> **After running `--full-auto --apply`:** Manually turn OFF **RAM Expansion / Extended RAM / RAM Plus** in Phone Settings UI and **restart once**!

---

## Individual Tool Reference

### `01_backup.py` — Full Atomic Backup
Saves `settings_{global,system,secure}.txt`, `device_config.txt`, `packages_{all,enabled,disabled,3rd,sys}.txt`, `users.txt`, `doze_whitelist.txt`, `props.txt`, and `device_info.json` into `backups\<model>_<serial>_<timestamp>\`.

```powershell
python tools\01_backup.py
python tools\01_backup.py --serial <SERIAL>
```

---

### `02_diagnose.py` — Deep Forensic Scanner (Read-Only)
Scans CPU/uptime/loadavg, RAM/Swap/zRAM/CMA/`SUnreclaim`, VM thrashing (`pswpin`/`pswpout` GiB, `pgmajfault`, `allocstall`), NANDSwap/`hybridswapd`, `df -h`, `diskstats` top cache/data hogs, battery/thermals, `gfxinfo` jank (`launcher`, `systemui`, `snapchat`), camera polling (`com.oplus.gesture`), `AudioIn` mic wakelocks, ghost uninstalled IMEs, `User 999` emptiness, `dexopt` distribution, and **Private DNS RTT benchmark** (`8.8.8.8` vs `1.1.1.1` vs `dns.adguard-dns.com`).

Outputs `diag_report.json` and `diag_report.md` inside the device's backup folder.

```powershell
python tools\02_diagnose.py
python tools\02_diagnose.py --skip-dns     # Faster scan without ping tests
```

---

### `03_debloat.py` — Usage-Aware Surgical OEM Debloater
Auto-detects **ColorOS/Realme UI/OxygenOS (`oplus`)**, **Funtouch OS/OriginOS (`vivo`)**, **HyperOS/MIUI (`xiaomi`)**, **One UI (`samsung`)**, or **Stock (`stock`)**.

- Enforces a hard `NEVER_TOUCH` guardlist (Camera, Dialer, SMS, GMS, Play Store, Banking/UPI, WhatsApp, Snapchat, Instagram, `oplus.games`, `oplus.aiunit`, `oplus.deepthinker`, `oplus.athena`, `oplus.battery`, `NetworkSense`, `heytap.market`, `oplus.themestore`, etc.).
- With `--include-optional`, automatically checks `dumpsys usagestats` and skips any app you've actually used!
- Fallback order: `pm disable-user` → `pm uninstall -k --user 0` → `pm suspend` + `restricted` bucket + `force-stop`.
- Also removes already-disabled packages from Doze whitelist.
- Saves `debloat_manifest.json` for 1-command rollback.

```powershell
# Safe preview (dry-run):
python tools\03_debloat.py

# Apply safe telemetry/ad/bloat list only:
python tools\03_debloat.py --apply

# Also disable unused optional apps (smart sidebar, weather, cast, etc. if unused):
python tools\03_debloat.py --include-optional --apply

# Force a specific OEM list:
python tools\03_debloat.py --oem oplus --apply
```

---

### `04_clean_storage.py` — Cache Purge, Leftover Cleanup & FSTRIM
Zero-data-loss cleaner: trims all app caches (`pm trim-caches`), clears heavy external `cache/` directories, prints top `/sdcard` folders read-only (never deletes user photos/videos/chats), and runs `sm fstrim`.

```powershell
# Safe preview:
python tools\04_clean_storage.py

# Apply cache purge + fstrim:
python tools\04_clean_storage.py --apply

# Also clean leftover junk of already-disabled non-sensitive bloatware + stale App Market APKs:
python tools\04_clean_storage.py --clean-disabled --remove-stale-apks --apply
```

> **Note:** Android 16 may block `pm clear` on disabled system packages with `SecurityException`; the script catches it cleanly and continues with external cleanup + `fstrim`.

---

### `05_dexopt_tuner.py` — Smart ART/Dexopt Optimizer
- **`keep-core`**: Ensures core smoothness apps (`camera`, `launcher`, `systemui`, `snapchat`, `whatsapp`, `instagram`, `gallery`, `gboard`, `settings`, `dialer`, `phone`, `games`, `chrome`, Vivo camera helpers) are compiled at full **`speed`**.
- **`trim`**: Finds bloated non-essential `[status=speed] [reason=cmdline]` packages — recompiles **disabled → `verify`** and **enabled non-essential → `speed-profile`**, then runs `sm fstrim` (**reclaimed `5.93 GB` on Realme C75 5G with `0` smoothness loss!**).
- **`smart`** (default): Runs both `keep-core` and `trim`.

```powershell
# Preview:
python tools\05_dexopt_tuner.py

# Full smart optimization:
python tools\05_dexopt_tuner.py --mode smart --apply

# Only compile core apps to speed (great right after a phone update!):
python tools\05_dexopt_tuner.py --mode keep-core --apply
```

---

### `06_tune_system.py` — System, Blur, Touch, LMKD, Camera-Polling & DNS Tuner
Saves every previous value to `tune_manifest.json` and applies:
- `0.5×` animation scales, `cached_apps_freezer=enabled`, `disable_window_blurs=1`, `enable_back_animation=0`
- Background Wi-Fi/BLE scan & logging OFF, Adaptive Battery & App Standby ON
- `long_press_timeout=300 ms`, `screen_off_timeout=120000` (2 min), Auto Power Saver `ON @ 15%`
- `activity_manager_constants` (`max_cached_processes=16,max_phantom_processes=16`) & `lmkd_native.thrashing_limit_critical=100`
- **ColorOS/Realme UI:** material/animation blurs OFF, **`com.oplus.gesture` front-cam polling flags OFF** (keeps double-tap-to-wake!), orphan WA deepfake hook OFF, hidden ads/telemetry/pictorial flags OFF
- **Vivo Funtouch OS:** `user_experience_improve_plan=0`, `enhanced_dynamic_effects=0`
- Removes uninstalled ghost keyboards from `enabled_input_methods`
- Benchmarks `8.8.8.8` vs `1.1.1.1` and enables fastest encrypted **Private DNS (DoT)**
- Detects & resets stuck `AudioIn` mic wakelocks

```powershell
# Safe preview:
python tools\06_tune_system.py

# Apply with automatic fastest DNS & 2-min timeout:
python tools\06_tune_system.py --apply

# Custom timeout (1 min), RAM cap (12 on 3-4 GB phones), skip DNS change:
python tools\06_tune_system.py --timeout 60000 --max-cached 12 --dns skip --apply

# Restore default DNS if captive-portal Wi-Fi acts up:
python tools\06_tune_system.py --dns off --apply
```

---

### `07_reliability_guard.py` — Workday Reliability & Camera Health Guard
Checks every critical app (WhatsApp, W4B, Truecaller, Dialer, Messages, Paytm, PhonePe, GPay, Snapchat, Instagram, Alarm Clock, Camera) for `disabled`, `suspended`, **`stopped=true`** (which silently blocks calls/FCM pushes!), standby bucket, and Doze whitelist — plus next alarm time, active camera clients, and crash log.

```powershell
# Read-only health check (great every night before a busy day!):
python tools\07_reliability_guard.py

# Auto-fix stopped=true critical apps & whitelist core calls/SMS/UPI:
python tools\07_reliability_guard.py --fix
```

---

### `08_user999_audit.py` — Safe MultiApp / App Cloner (`User 999`) Cleaner
Inspects cloned 3rd-party apps, `/storage/emulated/999` folder sizes, and active `u999` processes. **Hard-aborts if any cloned 3rd-party app exists.**

```powershell
# Inspect only:
python tools\08_user999_audit.py

# Remove ONLY if 100% empty (irreversible — reclaims ~300-400 MB RSS):
python tools\08_user999_audit.py --remove
```

---

### `09_live_monitor.py` — Real-Time Telemetry Monitor
Prints live `MemAvailable`, `SwapUsed`, `CmaFree`, `CPU/Battery` temp, `loadavg`, and active Camera client while you test Snapchat, Camera, or gaming!

```powershell
python tools\09_live_monitor.py --seconds 60 --interval 2
```

---

### `10_rollback.py` — Universal 1-Command Rollback
Reads all `*_manifest.json` files inside the latest (or specified) backup folder and restores disabled/removed/suspended packages, `settings`, `enabled_input_methods`, `device_config`, standby buckets, and Doze whitelist!

```powershell
# Preview what would be restored:
python tools\10_rollback.py

# Execute full rollback:
python tools\10_rollback.py --apply

# Rollback from a specific backup folder:
python tools\10_rollback.py --backup-dir "backups\<MODEL>_<SERIAL>_<TIMESTAMP>" --apply
```

---

## v2.0 Specialist Doctors (`11`–`18`)

### `11_battery_wakelocks.py` — Deep Battery, Wakelock, Alarm & Sync Auditor/Fixer
Checks `charge_full`/`charge_full_design` health %, thermal HAL, top `batterystats --charged` UID drainers, active `PARTIAL_WAKE_LOCK` / `AudioIn` wakelocks, top wakeup alarms, failed `content` syncs (`chromesync`/`calendar`), and active jobs. With `--apply`, sets safe `screen_off_timeout` + Auto Power Saver `15%` and resets stuck `AudioIn` wakelocks.
```powershell
python tools\11_battery_wakelocks.py
python tools\11_battery_wakelocks.py --timeout 120000 --saver-pct 15 --apply
```

### `12_camera_isp_tuner.py` — Camera, ISP, Codec & Polling Specialist
Counts camera opens per package (flags `com.oplus.gesture`/`faceui` polling loops), checks HW AV1 decoder presence & thermal limits, prints `CmaFree` & camera pipeline dexopt status. With `--apply`, turns off ColorOS/Realme front-cam polling flags + orphan WA deepfake hook, compiles camera pipeline apps to `speed`, and resets `com.snapchat.android` if `checkPidStatus` crash exists.
```powershell
python tools\12_camera_isp_tuner.py
python tools\12_camera_isp_tuner.py --apply
```

### `13_network_dns_tuner.py` — Network, Wi-Fi/5G & 4-Provider DNS RTT Benchmark
Audits active interfaces (flags active USB tethering `rndis0`), Wi-Fi link/RSSI, TCP congestion control, and benchmarks **`dns.google` (`8.8.8.8`), `one.one.one.one` (`1.1.1.1`), `dns.quad9.net` (`9.9.9.9`), and `dns.adguard-dns.com`**. With `--apply --dns auto`, selects the fastest `0%`-loss UPI-safe encrypted DoT DNS and disables background Wi-Fi/BLE scanning.
```powershell
python tools\13_network_dns_tuner.py
python tools\13_network_dns_tuner.py --dns auto --apply
```

### `14_display_touch_tuner.py` — Display, Refresh, Blur, Jank (`gfxinfo`) & Touch Tuner
Prints active refresh rate caps, SurfaceFlinger missed VSyncs, and a full `gfxinfo` table across Launcher, SystemUI, Settings, Snapchat, Instagram, and WhatsApp — automatically flagging **CPU/RAM-stall vs GPU-bound** jank! With `--apply`, disables blurs, sets `0.5×` anims, `long_press_timeout 300`, removes ghost IMEs, and supports optional `--refresh auto|60|90|120`.
```powershell
python tools\14_display_touch_tuner.py
python tools\14_display_touch_tuner.py --refresh auto --apply
```

### `15_ram_swap_doctor.py` — RAM, zRAM, NANDSwap, CMA & Kernel Slab Doctor
Reports `MemAvailable`, `SwapUsed`, `ZRAM` compression ratio, `SUnreclaim`, `CmaFree`, top 15 processes by **PSS**, storage type (`eMMC` vs `UFS`), `[hybridswapd:0]` / `NANDSwap` state, `/proc/vmstat` GiB swapped in/out & direct alloc stalls, and `exit-info` kill counts (`LOW_MEMORY`, `o-kill`, `EMPTY_PROCS`, `ANR`). With `--apply`, aligns `activity_manager_constants`, `device_config`, `cached_apps_freezer`, and `lmkd thrashing_limit_critical=100`.
```powershell
python tools\15_ram_swap_doctor.py
python tools\15_ram_swap_doctor.py --max-cached 16 --apply
```

### `16_storage_forensics.py` — Deep Storage Forensics & Safe Junk Hunter
Audits `f2fsFragScore`, `diskstats` write speed/latency, largest `/sdcard` folders, `.trashed-*` recycle bins, `.SoundRecordRecycler`, `.thumbnails`, **WhatsApp `Media/Sent` vs `Private`**, orphaned APKs, and leftover `Android/data` of disabled apps. With `--clean`, removes **only** caches, thumbnails, App Market cached APKs, and disabled external leftovers (never deletes user photos/videos/chats/Downloads) + runs `sm fstrim`.
```powershell
python tools\16_storage_forensics.py
python tools\16_storage_forensics.py --clean
```

### `17_app_manager.py` — Safe Package, Bucket, Usage & Compile Manager
Full CLI package toolbox sharing the `NEVER_TOUCH` guardlist from `03_debloat.py`.
```powershell
python tools\17_app_manager.py --list-disabled
python tools\17_app_manager.py --list-3rd
python tools\17_app_manager.py --search heytap
python tools\17_app_manager.py --usage com.snapchat.android
python tools\17_app_manager.py --enable com.heytap.market
python tools\17_app_manager.py --disable com.some.bloat
python tools\17_app_manager.py --bucket com.instagram.android frequent
python tools\17_app_manager.py --compile com.snapchat.android speed
python tools\17_app_manager.py --restrict-heavy
```

### `18_report_compare.py` — Before/After Snapshots & HTML Dashboard
Captures JSON snapshots before and after optimization and builds a standalone dark-theme scorecard (`backups\<device>\phonespeed_report.html`) with KPI cards & color-coded deltas!
```powershell
python tools\18_report_compare.py --snapshot before
# ... run optimizations ...
python tools\18_report_compare.py --snapshot after --open
```

---

## Common Scenarios

| Scenario | Exact Command |
|---|---|
| **Brand-new phone (e.g., OPPO A6x 5G)** | `python phonespeed.py --full-auto` → inspect → `python phonespeed.py --full-auto --apply` → turn off RAM Expansion → Reboot |
| **Camera / Snapchat hangs** | `python tools\04_clean_storage.py --apply` → `python tools\05_dexopt_tuner.py --mode keep-core --apply` → `python tools\06_tune_system.py --apply` → Reboot |
| **Night before heavy workday** | `python tools\07_reliability_guard.py --fix` + `python tools\09_live_monitor.py --seconds 15` |
| **After a major OS update** | `python tools\02_diagnose.py` → `python tools\05_dexopt_tuner.py --mode keep-core --apply` → `python tools\06_tune_system.py --apply` |
| **Undo all changes** | `python tools\10_rollback.py --apply` → Reboot |

---

## Safety Tips
- Always run **without `--apply`** first on a new phone so you see every command before it executes.
- Never reboot via ADB if your PC currently depends on the phone's **USB tethering (`rndis0`)**.
- On **Android 16**, non-root `adb` can print `SecurityException` on `device_config` allowlisted flags or `pm clear` on disabled system apps — all scripts handle this safely without crashing.
