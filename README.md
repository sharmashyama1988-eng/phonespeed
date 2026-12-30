# PhoneSpeed v2.0

<p align="center">
  <strong>Zero-Root Enterprise Android Extreme Optimization Suite &amp; Diagnostic Console</strong><br>
  18 specialized Python ADB tools &bull; Pure stdlib (zero <code>pip install</code>) &bull; Dry-run by default &bull; Auto-backup &amp; 1-command rollback
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/Android-11%20%E2%80%93%2016-3DDC84?style=flat-square&logo=android&logoColor=white">
  <img alt="Root" src="https://img.shields.io/badge/Root-Not%20Required-0ea5e9?style=flat-square">
  <img alt="Dependencies" src="https://img.shields.io/badge/pip%20deps-0-success?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square">
</p>

---

## Why PhoneSpeed?

Modern budget and mid-range Android devices suffer from **4 GB/8 GB eMMC swap thrashing (`RAM Expansion` / `NANDSwap`), hidden front-camera polling loops, bloated bulk-`speed` ART compilation, stale gigabyte app caches, Doze-whitelisted adware, GPU blur stalls, and runaway telemetry daemons**.

**PhoneSpeed v2.0** diagnoses every subsystem with measured kernel evidence (`/proc/meminfo`, `/proc/vmstat`, `dumpsys meminfo`, `media.camera`, `batterystats`, `gfxinfo`, `SurfaceFlinger`, `diskstats`, DNS RTT) and safely applies reversible, zero-root optimizations with a dark-theme **Before/After HTML Scorecard Dashboard**.

### Verified Real-World Benchmarks

| Metric | Realme C75 5G (6 GB, Android 16) | Vivo Y28s 5G (4 GB, Android 15) |
|---|---|---|
| **Available RAM (`MemAvailable`)** | `1,986` &rarr; **`2,680 MB`** (`+694 MB`) | `609` &rarr; **`1,621 MB`** (`+1,012 MB`, **2.66&times;**) |
| **Swap / ZRAM Used** | `2,295` &rarr; **`898 MB`** (**`-61%`**) | `2,249` &rarr; **`70 MB`** (**`-96.9%`**) |
| **Kernel `SUnreclaim` Slab** | `387` &rarr; **`303 MB`** (`-84 MB`) | `446` &rarr; **`232 MB`** (`-214 MB`) |
| **Free Storage (`/data`)** | `52` &rarr; **`62 GB`** (**`+10–11 GB`**) | `39` &rarr; **`61 GB`** (**`+22 GB`**) |
| **Disabled Bloat / Telemetry** | `46` &rarr; **`79`** *(all stores/boost kept)* | `4` &rarr; **`48`** *(+44 disabled)* |
| **Idle CPU / GPU Temp** | Cool &amp; stable | `51.6&deg;C` &rarr; **`38.2&deg;C`** (`-13.4&deg;C`) |
| **Camera / Snapchat Fix** | Front-cam polling (`150 mAh`) eliminated | `checkPidStatus` crash &amp; ANRs fixed |

---

## Quick Start (Windows)

1. On your Android phone: enable **Developer Options &rarr; USB Debugging**, connect via USB (**File Transfer / MTP** mode), and accept the RSA prompt.
2. Double-click **`setup.bat`** *(auto-checks Python 3, downloads official Google `platform-tools` if missing, verifies all scripts)*.
3. Double-click **`main.bat`** to launch the interactive **PhoneSpeed v2.0 Console**!

```powershell
# Or run directly via CLI:
python phonespeed.py --list-devices
python phonespeed.py --full-auto          # Safe DRY-RUN preview (zero changes!)
python phonespeed.py --full-auto --apply  # Auto-backup + optimize + HTML scorecard
```

> **Multi-device?** Pass `--serial <SERIAL>` to any script or press **`S`** inside the console.

---

## Complete Tool Matrix (`18` Specialist Tools)

| # | Script | Purpose |
|---|---|---|
| `01` | `tools/01_backup.py` | Full atomic backup (`settings`, `device_config`, `packages`, `users`, `doze`, `props`) |
| `02` | `tools/02_diagnose.py` | Deep forensic scanner &rarr; `diag_report.json` + `diag_report.md` |
| `03` | `tools/03_debloat.py` | Usage-aware OEM debloater (`oplus` / `vivo` / `xiaomi` / `samsung` / `stock`) + `NEVER_TOUCH` guard |
| `04` | `tools/04_clean_storage.py` | Zero-data-loss `pm trim-caches`, disabled-app leftover cleanup & `sm fstrim` |
| `05` | `tools/05_dexopt_tuner.py` | Smart ART/Dexopt: core apps full `speed`, unused/bloated apps `speed-profile` / `verify` |
| `06` | `tools/06_tune_system.py` | `0.5x` anims, blurs OFF, `300 ms` touch, `2 min` timeout, `15%` saver, LMKD, cam-poll, DoT DNS |
| `07` | `tools/07_reliability_guard.py` | Workday guard: wakes `stopped=true` calls/WA/UPI apps, Doze whitelist, alarms & camera check |
| `08` | `tools/08_user999_audit.py` | Safe empty `MultiApp / App Cloner (User 999)` detector & optional remover |
| `09` | `tools/09_live_monitor.py` | Real-time terminal monitor (`MemAvailable`, `SwapUsed`, `CmaFree`, CPU/Battery temp, load, camera) |
| `10` | `tools/10_rollback.py` | Universal 1-command rollback from all saved `*_manifest.json` files |
| `11` | `tools/11_battery_wakelocks.py` | Battery health, `batterystats` drainers, `AudioIn` wakelocks, wakeup alarms, syncs & jobs |
| `12` | `tools/12_camera_isp_tuner.py` | Camera open/polling detector, HW AV1 codec check, `CmaFree`, thermal limit & `speed` compile |
| `13` | `tools/13_network_dns_tuner.py` | Wi-Fi/5G/tether guard + 4-provider Private DNS RTT benchmark (`dns.google`, `1.1.1.1`, `9.9.9.9`, AdGuard) |
| `14` | `tools/14_display_touch_tuner.py` | Refresh caps, SurfaceFlinger missed VSyncs, `gfxinfo` CPU vs GPU jank diagnosis, ghost IME removal |
| `15` | `tools/15_ram_swap_doctor.py` | Top 15 PSS, zRAM ratio, `NANDSwap`/`hybridswapd`, `eMMC` vs `UFS`, `/proc/vmstat` thrash & LMK kills |
| `16` | `tools/16_storage_forensics.py` | `f2fsFragScore`, `/sdcard` top dirs, `.trashed-*`, WhatsApp `Sent`/`Private`, APKs & safe `--clean` |
| `17` | `tools/17_app_manager.py` | Search, list disabled/3rd, usage, enable/disable (`NEVER_TOUCH` safe), bucket, compile, `--restrict-heavy` |
| `18` | `tools/18_report_compare.py` | Before/After snapshots & standalone dark-theme **HTML Scorecard Dashboard** |

---

## Documentation

- **[TOOLS_GUIDE.md](TOOLS_GUIDE.md)** &mdash; Complete CLI reference, flags, and common workflows
- **[ANDROID_EXTREME_OPTIMIZATION_PLAYBOOK.md](ANDROID_EXTREME_OPTIMIZATION_PLAYBOOK.md)** &mdash; Deep manual step-by-step playbook, OEM lists, troubleshooting FAQ, and 5-subagent audit prompt
- **[CONTRIBUTING.md](CONTRIBUTING.md)** &mdash; Guidelines for adding OEM profiles and safely contributing

---

## Safety Architecture

- **Dry-run by default** on every mutating script — nothing executes unless `--apply`, `--fix`, `--clean`, or `--remove` is explicitly passed.
- **Hard `NEVER_TOUCH` guardlist** protects Dialer, SMS, Camera, GMS, Play Store, SystemUI, Launcher, Banking/UPI, WhatsApp, Snapchat, Instagram, OTA updaters, and core boost engines.
- **Usage-stats aware** — optional apps with real usage are automatically skipped during debloat.
- **Zero user data deleted** — photos, videos, chats, and logins are never touched.
- **USB tethering aware** — detects active `rndis0`/`ncm0` and warns before any disruptive action.
- **100% Reversible** — every setting, package state, standby bucket, and Doze change is recorded in JSON manifests and restorable via `tools/10_rollback.py --apply`.

---

## Supported OEMs

- **Realme UI / ColorOS / OxygenOS** (`oplus`)
- **Vivo / iQOO Funtouch OS / OriginOS** (`vivo`)
- **Xiaomi / Redmi / POCO HyperOS / MIUI** (`xiaomi`)
- **Samsung One UI** (`samsung`)
- **Stock Android / Pixel / Motorola / Nothing** (`stock`)

---

## License

MIT License &mdash; see [LICENSE](LICENSE). Use responsibly and always inspect dry-run output before applying changes.
