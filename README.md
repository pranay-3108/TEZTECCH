# Teztech Video Studio

A local, plugin-based video builder for the fixed Teztech News vertical template.

## The intended workflow

1. Start the application on your computer.
2. Upload one ZIP file containing the video or videos.
3. If the ZIP contains one readable video, it is selected automatically. If it contains more than one, choose the correct video from the list.
4. Choose how the source video should sit in the centre panel: **Fit** keeps the whole video visible, while **Fill** covers the panel and crops excess edges.
5. Fine-tune **Zoom**, **Horizontal position** and **Vertical position**. Use **Reset framing** to return to the default view.
6. Edit the congratulations text inside the upper framed box. To colour a word or phrase, select it and choose one of the preset swatches or use **Custom**. Choose **Clear** to remove colour from the selected text. Different parts of the same message can use different colours.
7. Use the live preview to check both the text colours and video crop, then click **Create Teztech video**.
8. Download the finished MP4 when rendering completes.

The logo, teal background, upper frame, lower promotional message, contact details, presenter image and their positions are fixed. The editable upper message supports multiple colours within the same sentence, with preset and custom colour choices. The source video is placed in the centre area without stretching: Fit shows the entire source with transparent space where needed, and Fill crops excess edges to cover the panel. Zoom and horizontal/vertical position settings are shared by the live preview and final render. The source plays once for its full duration. The source audio is retained when present. Output is 1080 x 1920, 30 FPS, MP4/H.264 with AAC audio when the source has audio.

## Requirements

- Python 3.10 or newer.
- FFmpeg and FFprobe installed and available in the system `PATH`.
- A bold font available on the computer (Arial or DejaVu Sans is detected automatically).

The program uses FFmpeg to read and encode video. It supports common formats such as MP4, MOV, MKV, AVI, WEBM, M4V, WMV, MPEG, TS and 3GP when the installed FFmpeg build can decode their codecs. “Any video ZIP” therefore means a ZIP containing at least one video readable by the local FFmpeg installation; encrypted ZIPs and unsupported or damaged codecs are not guaranteed.

## Start on Windows

1. Install FFmpeg and make sure both `ffmpeg` and `ffprobe` commands work from Command Prompt.
2. Extract this project ZIP to a normal folder (do not run it from inside the ZIP).
3. Double-click `run_windows.bat`.
4. The first run creates a Python virtual environment and installs the app requirements.
5. Open `http://127.0.0.1:8000` in your browser if it does not open automatically.
6. Keep the command window open while using the studio. Close it to stop the local server.

## Start on macOS / Linux

```bash
chmod +x run_mac_linux.sh
./run_mac_linux.sh
```

Then open `http://127.0.0.1:8000`.

## Plugin architecture

The application core only wires routes, settings and plugin registration. Processing tasks live in their own plugins:

| Plugin | Responsibility |
|---|---|
| `archive_importer` | Safely extracts a ZIP and rejects unsafe paths / symlinks |
| `video_probe` | Finds playable videos and reads duration, dimensions, codec and audio metadata |
| `message_renderer` | Draws the editable multi-colour message in the fixed upper text box |
| `video_renderer` | Fits the video in the centre, keeps aspect ratio, preserves audio and exports MP4 |
| `exporter` | Provides the completed MP4 for download |

New features should be added as a separate plugin and registered in `app.py`; the existing processing plugins do not need to be rewritten.

## Project structure

```text
teztech-video-studio/
├── app.py
├── core/
│   ├── plugin_manager.py
│   └── settings.py
├── plugins/
│   ├── archive_importer/
│   ├── video_probe/
│   ├── message_renderer/
│   ├── video_renderer/
│   └── exporter/
├── assets/
│   └── template_source_reference.webp
├── static/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── template_clean.png
├── work/                 # Temporary local uploads and previews
├── output/               # Finished MP4 files
├── tests/                # Small unit tests for core plugins
├── requirements.txt
├── run_windows.bat
└── run_mac_linux.sh
```

## Limits and privacy

- ZIP upload limit: 2 GB. Maximum extracted content: 8 GB. These limits can be changed using `TEZTECH_MAX_ZIP_BYTES` and `TEZTECH_MAX_UNPACKED_BYTES` environment variables.
- A ZIP can contain multiple video files; the app lets you choose one.
- All processing happens on the computer running this app. It is bound to `127.0.0.1`, not exposed as a public website.
- Uploaded and rendered files remain in the local `work/` and `output/` folders until you delete them.
- This is the first local MVP. It does not include user accounts, remote hosting, cloud storage or a multi-user job queue.

## Run the included checks

```bash
python -m unittest discover -s tests -v
```


## Congratulations message formatting (V5)

The **03 — ONLY EDITABLE TEXT** editor includes formatting controls inside the message editor. Select any word or phrase, then choose a colour, font family, or text style. Multiple selections can use different combinations in the same message. Available font families are Arial, Georgia, Times New Roman, Verdana, Trebuchet MS and Courier New. Available styles are Regular, Bold, Italic and Bold italic. Formatting is included in the live template preview and the final exported MP4. Use **Clear formatting** to remove formatting from the selected text.


## Hindi and Marathi text (V5)

The message overlay is laid out by the browser and sent to the local renderer as a transparent PNG. This lets Chrome/Edge use Windows' installed Devanagari fallback fonts and complex-script shaping for Marathi/Hindi, while preserving per-word colours, font choices and styles in both the preview and MP4. The backend composites that exact overlay onto the fixed template, so the preview and export use the same text pixels. The editor displays a V5 marker in the header; extract the V5 ZIP into a new folder and launch that folder's `run_windows.bat` to avoid accidentally reopening an older project copy.
