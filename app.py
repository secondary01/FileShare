"""FileShare — upload anything up to 300 MB, get a shareable download link.
Free-tier friendly: Flask + Gunicorn, files on local disk, metadata in JSON.
No login needed to download. Anyone with the link can download.
"""
import json
import os
import re
import secrets
import string
from datetime import datetime, timezone

from flask import Flask, abort, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DATA_DIR = os.path.join(BASE_DIR, "data")
DATA_FILE = os.path.join(DATA_DIR, "files.json")
MAX_BYTES = 300 * 1024 * 1024  # 300 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


def _load():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, DATA_FILE)


def _new_code():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def _fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
    return f"{n:.1f} GB"


@app.route("/")
def index():
    return render_template("index.html", max_mb=300)


@app.route("/health")
def health():
    return jsonify({"status": "ok", "max_mb": 300})


@app.route("/api/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "No file selected"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "No file selected"}), 400

    original = secure_filename(f.filename) or "file"
    # Keep name readable, cap length
    if len(original) > 120:
        name, _, ext = original.rpartition(".")
        original = (name[:100] + "." + ext) if ext else original[:120]

    data = _load()
    code = _new_code()
    while code in data:
        code = _new_code()

    stored = f"{code}_{original}"
    path = os.path.join(UPLOAD_FOLDER, stored)
    f.save(path)
    size = os.path.getsize(path)

    data[code] = {
        "filename": original,
        "stored": stored,
        "size": size,
        "size_human": _fmt_size(size),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "downloads": 0,
    }
    _save(data)

    base = request.host_url.rstrip("/")
    return jsonify({
        "ok": True,
        "code": code,
        "filename": original,
        "size": size,
        "size_human": _fmt_size(size),
        "page_url": f"{base}/d/{code}",
        "download_url": f"{base}/dl/{code}",
    })


@app.route("/d/<code>")
def download_page(code):
    if not re.fullmatch(r"[A-Za-z0-9]{8}", code or ""):
        abort(404)
    data = _load()
    meta = data.get(code)
    if not meta:
        abort(404)
    path = os.path.join(UPLOAD_FOLDER, meta["stored"])
    if not os.path.exists(path):
        abort(404)
    return render_template("file.html", code=code, meta=meta)


@app.route("/dl/<code>")
def download_file(code):
    if not re.fullmatch(r"[A-Za-z0-9]{8}", code or ""):
        abort(404)
    data = _load()
    meta = data.get(code)
    if not meta:
        abort(404)
    path = os.path.join(UPLOAD_FOLDER, meta["stored"])
    if not os.path.exists(path):
        abort(404)
    meta["downloads"] = int(meta.get("downloads", 0)) + 1
    data[code] = meta
    try:
        _save(data)
    except OSError:
        pass
    return send_file(path, as_attachment=True, download_name=meta["filename"])


@app.errorhandler(413)
def too_large(e):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "File too large — max 300 MB"}), 413
    return "File too large — max 300 MB", 413


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
