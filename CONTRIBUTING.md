# Contributing to PhoneSpeed

Thanks for contributing to PhoneSpeed! Please follow these strict rules to keep every device safe:

1. **Zero external dependencies** — use Python 3 standard library only so anyone can run the suite without `pip install`.
2. **Dry-run by default** — every mutating tool must default to read-only preview unless `--apply`, `--fix`, `--clean`, or `--remove` is passed.
3. **Never delete user data** — never auto-delete photos, videos, chats, Downloads, or active app data.
4. **Protect critical packages** — never add telecom, SMS, camera, biometric, GMS, Play Store, OTA, banking/UPI, or OEM performance-boost engines to debloat lists.
5. **Reversible manifests** — record previous values for every changed setting, `device_config`, package, standby bucket, and Doze entry so `tools/10_rollback.py` can undo it cleanly.
6. **Verify before PR** — run:
   ```powershell
   python -m py_compile phonespeed.py tools\*.py
   ```
7. **No personal data** — never commit device serials, backup files, screenshots with personal info, or hardcoded local usernames/paths.
