#!/usr/bin/env python3
"""YT5BS - free YouTube video/audio downloader website.

Only download videos you own or have permission to download.
Run:  python3 app.py   (needs: pip install yt-dlp, and ffmpeg installed)
Open: http://localhost:8000
"""
import json
import os
import re
import shutil
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

BASE = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8000"))
# Ek waqt me zyada downloads server ko slow kar dete hain, is liye queue limit.
DOWNLOAD_SLOTS = threading.Semaphore(int(os.environ.get("MAX_PARALLEL", "2")))

YT_RE = re.compile(
    r"^https?://(www\.|m\.|music\.)?(youtube\.com/(watch|shorts|live|embed)|youtu\.be/)"
)


def valid_yt_url(url: str) -> bool:
    return bool(url and len(url) < 500 and YT_RE.match(url.strip()))


def ydl_opts(**extra):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 3,
    }
    opts.update(extra)
    return opts


def get_info(url: str) -> dict:
    with YoutubeDL(ydl_opts(skip_download=True)) as ydl:
        info = ydl.extract_info(url, download=False)
    heights = sorted(
        {f["height"] for f in info.get("formats", []) if f.get("height") and f.get("vcodec") != "none"},
        reverse=True,
    )
    return {
        "title": info.get("title", "Video"),
        "thumbnail": info.get("thumbnail", ""),
        "duration": info.get("duration", 0),
        "channel": info.get("uploader", ""),
        "qualities": heights,
    }


def download_file(url: str, kind: str, quality: str, tmpdir: str) -> Path:
    if kind == "audio":
        fmt = "bestaudio/best"
        post = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    elif quality.isdigit():
        fmt = f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
        post = []
    else:
        fmt = "bestvideo+bestaudio/best"
        post = []

    opts = ydl_opts(
        format=fmt,
        outtmpl=os.path.join(tmpdir, "%(title).80s.%(ext)s"),
        merge_output_format="mp4" if kind == "video" else None,
        postprocessors=post,
        restrictfilenames=False,
    )
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    if kind == "audio":
        path = path.with_suffix(".mp3")
    if not path.exists():
        files = [p for p in Path(tmpdir).iterdir() if p.is_file()]
        if not files:
            raise DownloadError("File download nahi hui")
        path = max(files, key=lambda p: p.stat().st_size)
    return path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = (BASE / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/info":
            url = parse_qs(parsed.query).get("url", [""])[0]
            if not valid_yt_url(url):
                return self.send_json({"error": "Sahi YouTube link paste karen"}, 400)
            try:
                return self.send_json(get_info(url))
            except Exception as e:
                return self.send_json({"error": friendly_error(e)}, 502)
        if parsed.path == "/api/download":
            q = parse_qs(parsed.query)
            url = q.get("url", [""])[0]
            kind = q.get("type", ["video"])[0]
            quality = q.get("quality", ["best"])[0]
            if not valid_yt_url(url):
                return self.send_json({"error": "Sahi YouTube link paste karen"}, 400)
            if kind not in ("video", "audio"):
                kind = "video"
            return self.handle_download(url, kind, quality)
        self.send_json({"error": "Not found"}, 404)

    def handle_download(self, url, kind, quality):
        if not DOWNLOAD_SLOTS.acquire(timeout=120):
            return self.send_json({"error": "Server busy hai, thodi dair baad try karen"}, 503)
        tmpdir = tempfile.mkdtemp(prefix="ytdl_")
        try:
            path = download_file(url, kind, quality, tmpdir)
            size = path.stat().st_size
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(size))
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{quote(path.name)}",
            )
            self.end_headers()
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.wfile, length=1024 * 256)
        except Exception as e:
            try:
                self.send_json({"error": friendly_error(e)}, 502)
            except Exception:
                pass
        finally:
            DOWNLOAD_SLOTS.release()
            shutil.rmtree(tmpdir, ignore_errors=True)


def friendly_error(e: Exception) -> str:
    msg = str(e)
    if "Sign in to confirm" in msg or "bot" in msg.lower():
        return "YouTube ne server ko bot samajh kar rok diya hai. Thodi dair baad try karen ya doosra server use karen."
    if "Private video" in msg:
        return "Ye video private hai, download nahi ho sakti."
    if "Video unavailable" in msg:
        return "Ye video available nahi hai."
    if "age" in msg.lower():
        return "Ye video age-restricted hai, download nahi ho sakti."
    return "Download nahi ho saka. Link check kar ke dobara try karen."


if __name__ == "__main__":
    print(f"YT5BS chal raha hai: http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
