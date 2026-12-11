# Backup inventory

Before editing any existing file, timestamped backups were written to:

```
artifacts/phase_18/backups/20261127_123436/
├── backend/app/core/config.py
├── backend/app/main.py
├── backend/requirements.txt
├── frontend/src/App.tsx
├── frontend/src/components/layout/Sidebar.tsx
└── frontend/src/lib/api/{client,endpoints,types}.ts
```

Sizes and hashes: `artifacts/phase_18/evidence/backup_inventory.txt`.

## Policy used
* Copy first, patch second, never overwrite in place without a copy.
* Preserve line endings (`newline=''` in Python; CRLF retained on Windows files).
* No secrets in any backup (none of these files contain credentials).
* Backups are evidence, not runtime input; the running app never reads this directory.

## Restore
Copy the desired file back over its working path. Note that `main.py` also depends on the new
`batch_service`/router; reverting only `main.py` leaves the new modules unused but harmless. Reverting
`requirements.txt` removes openpyxl/python-multipart declarations without uninstalling them.
