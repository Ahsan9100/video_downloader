import os
import shutil
import tempfile
import threading
import uuid
from flask import Flask, jsonify, render_template, request, send_file
import yt_dlp

# Create the Flask application
app = Flask(__name__)

# Store progress for active background downloads by job_id
downloads = {}
downloads_lock = threading.Lock()


def is_valid_url(url):
    """Return True if the URL starts with http:// or https://."""
    return url.startswith("http://") or url.startswith("https://")


def create_ydl_opts(temp_dir, progress_hook=None):
    """Build yt-dlp options for downloading a single MP4 video into temp_dir."""
    # Use Node.js + YouTube's JS challenge solver so combined MP4 formats are available
    opts = {
        "noplaylist": True,
        "format": "best[ext=mp4]/best",
        "outtmpl": os.path.join(temp_dir, "%(title).80s.%(ext)s"),
        "js_runtimes": {"node": {"path": None}},
        "remote_components": ["ejs:github"],
    }
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    return opts


def run_download_job(job_id, url, temp_dir):
    """Download the video in a background thread and update progress state."""

    def progress_hook(data):
        status = data.get("status")
        if status == "downloading":
            downloaded = data.get("downloaded_bytes") or 0
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            downloaded_mb = downloaded / (1024 * 1024)

            if total and total > 0:
                percent = min(99, int(downloaded * 100 / total))
                total_mb = total / (1024 * 1024)
                message = f"Downloading... {percent}% ({downloaded_mb:.1f} / {total_mb:.1f} MB)"
            else:
                percent = 0
                message = f"Downloading... {downloaded_mb:.1f} MB"

            with downloads_lock:
                if job_id in downloads:
                    downloads[job_id].update(
                        {
                            "status": "downloading",
                            "percent": percent,
                            "message": message,
                        }
                    )
        elif status == "finished":
            with downloads_lock:
                if job_id in downloads:
                    downloads[job_id].update(
                        {
                            "status": "downloading",
                            "percent": 100,
                            "message": "Preparing file...",
                        }
                    )

    try:
        ydl_opts = create_ydl_opts(temp_dir, progress_hook=progress_hook)
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info)

        with downloads_lock:
            if job_id in downloads:
                downloads[job_id].update(
                    {
                        "status": "ready",
                        "percent": 100,
                        "message": "Download complete! Saving file...",
                        "file_path": file_path,
                    }
                )
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        with downloads_lock:
            if job_id in downloads:
                downloads[job_id].update(
                    {
                        "status": "error",
                        "error": "The video could not be downloaded. Please check the link.",
                    }
                )


def send_and_cleanup(file_path, temp_dir, job_id=None):
    """Send a file as an attachment and delete its temporary folder afterward."""
    response = send_file(file_path, as_attachment=True)
    # Allow Flask/Werkzeug to run call_on_close after streaming the file
    response.direct_passthrough = False

    def cleanup():
        shutil.rmtree(temp_dir, ignore_errors=True)
        if job_id is not None:
            with downloads_lock:
                downloads.pop(job_id, None)

    response.call_on_close(cleanup)
    return response


# Home page route: shows the HTML form
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# Start a background download job and return its job_id for progress polling
@app.route("/start-download", methods=["POST"])
def start_download():
    url = request.form.get("url", "").strip()
    if not is_valid_url(url):
        return (
            jsonify(
                {"error": "Please enter a valid URL starting with http:// or https://."}
            ),
            400,
        )

    job_id = str(uuid.uuid4())
    temp_dir = tempfile.mkdtemp()

    with downloads_lock:
        downloads[job_id] = {
            "status": "starting",
            "percent": 0,
            "message": "Fetching video info...",
            "file_path": None,
            "temp_dir": temp_dir,
            "error": None,
        }

    thread = threading.Thread(
        target=run_download_job, args=(job_id, url, temp_dir), daemon=True
    )
    thread.start()

    return jsonify({"job_id": job_id})


# Progress route: returns the current percentage and status for a download job
@app.route("/progress/<job_id>", methods=["GET"])
def progress(job_id):
    with downloads_lock:
        job = downloads.get(job_id)
        if not job:
            return jsonify({"error": "Download job not found."}), 404
        return jsonify(
            {
                "status": job["status"],
                "percent": job["percent"],
                "message": job["message"],
                "error": job["error"],
            }
        )


# File route: sends the finished video file to the browser and cleans up afterward
@app.route("/download-file/<job_id>", methods=["GET"])
def download_file(job_id):
    with downloads_lock:
        job = downloads.get(job_id)

    if not job or job["status"] != "ready" or not job["file_path"]:
        return (
            render_template(
                "index.html",
                error="The video could not be downloaded. Please check the link.",
            ),
            404,
        )

    return send_and_cleanup(job["file_path"], job["temp_dir"], job_id=job_id)


# Direct form fallback route (works even if JavaScript is disabled)
@app.route("/download", methods=["POST"])
def download():
    url = request.form.get("url", "").strip()

    if not is_valid_url(url):
        return render_template(
            "index.html",
            error="Please enter a valid URL starting with http:// or https://.",
        )

    temp_dir = tempfile.mkdtemp()
    ydl_opts = create_ydl_opts(temp_dir)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info)

        return send_and_cleanup(file_path, temp_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return render_template(
            "index.html",
            error="The video could not be downloaded. Please check the link.",
        )


# Start the Flask development server
if __name__ == "__main__":
    app.run(debug=True)
