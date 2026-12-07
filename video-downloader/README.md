# Video Downloader

A beginner-friendly Python web application that lets you paste a public video link into a simple web page and download the video directly to your browser.

## Technology Stack

- **Python**: The programming language used to run the backend server and handle requests.
- **Flask**: A lightweight Python web framework that serves the web page (`/`), handles form submissions (`/download`), and sends the downloaded video file back to the browser.
- **yt-dlp**: A Python library/tool that extracts and downloads video files from supported URLs (configured for single videos, preferring MP4 format).
- **HTML**: Defines the structure of the web page and the URL submission form in `templates/index.html`.
- **CSS**: Embedded inside `<style>` in `templates/index.html` to provide a clean, responsive, centered card layout for desktop and mobile.
- **FFmpeg** *(optional)*: A media tool used by `yt-dlp` when separate video and audio streams need to be merged (for example, higher-resolution 720p/1080p YouTube streams). Single-file MP4 formats work without FFmpeg.

> **Note:** Node.js is configured in `app.py` (`js_runtimes`) along with `remote_components: ["ejs:github"]` so `yt-dlp` can resolve YouTube's JavaScript challenge and access ready-to-play MP4 formats.

## Project Structure

```text
video-downloader/
├── app.py
├── README.md
├── requirements.txt
├── venv/
└── templates/
    └── index.html
```

## Setup and Run Instructions (Windows)

1. **Open PowerShell or Command Prompt** inside the `video-downloader` folder:
   ```powershell
   cd video-downloader
   ```

2. **Create a virtual environment** (skip if `venv` already exists):
   ```powershell
   python -m venv venv
   ```

3. **Activate the virtual environment**:
   - In **Command Prompt (cmd)**:
     ```cmd
     venv\Scripts\activate
     ```
   - In **PowerShell**:
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   *(If PowerShell blocks script execution, you can run `.\venv\Scripts\python.exe` directly instead of activating.)*

4. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

5. **Run the application**:
   ```powershell
   python app.py
   ```

6. **Open in your browser**:
   Go to [http://127.0.0.1:5000](http://127.0.0.1:5000).

## How It Works

1. Visiting `/` (`GET`) renders `templates/index.html` with the URL input form.
2. When you submit a link, JavaScript disables the button, changes its label to **"Downloading... please wait"**, and sends a `POST` request to `/download`.
3. Flask trims whitespace and checks that the URL starts with `http://` or `https://`. Invalid URLs return a friendly red error message without starting a download.
4. For valid URLs, `yt-dlp` downloads a single video (`noplaylist: True`, preferring `mp4`, title trimmed to 80 characters) into a temporary directory created with `tempfile.mkdtemp()`.
5. Flask sends the file to your browser with `send_file(..., as_attachment=True)`.
6. After the response finishes sending (or if the download fails), `shutil.rmtree` removes the temporary folder and file from the server, and the button returns to **"Download"**.

## Legal & Usage Notice

**Please download only content you own or have permission to download.** Respect the terms of service and copyright rules of the platforms you use.
