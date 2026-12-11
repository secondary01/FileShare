# FileShare

Upload anything up to **300 MB** — APK, ZIP, video, photo, PDF — and get a shareable download link. Anyone with the link can download, no login needed.

## How it works

- Open the site, tap to choose a file (or drag & drop)
- Upload with live progress bar
- Copy the link (`/d/<code>`) and send it to anyone on WhatsApp / Telegram
- They open the link and tap Download

## Run locally

```bash
pip install -r requirements.txt
python app.py
```

## Deploy (Render, free)

- Push this repo to GitHub, create a Render Web Service from it (free plan)
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 300 --workers 1 --threads 4`

## Notes

- Max file size: 300 MB (enforced client-side and server-side, 413 if bigger)
- Files are stored on the server disk under `uploads/`, metadata in `data/files.json`
- Render free tier disk is ephemeral: files survive while the service runs, but a redeploy / restart can wipe them. For permanent storage, plug in an external store (S3 / R2 / Supabase Storage) later.
- Free tier sleeps when idle — first load after a while can take ~1 minute to wake up.
