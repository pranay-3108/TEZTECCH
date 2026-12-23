from __future__ import annotations

import asyncio
import logging
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.plugin_manager import PluginManager
from core.settings import (
    DEFAULT_MESSAGE,
    MAX_MESSAGE_CHARS,
    MAX_ZIP_BYTES,
    OUTPUT_DIR,
    OUTPUT_H,
    OUTPUT_W,
    STATIC_DIR,
    TEMPLATE_H,
    TEMPLATE_PATH,
    TEMPLATE_W,
    VIDEO_BOX,
    WORK_DIR,
)
from plugins.archive_importer import ArchiveImporterPlugin
from plugins.exporter import ExporterPlugin
from plugins.message_renderer import MessageRendererPlugin
from plugins.video_probe import VideoProbePlugin
from plugins.video_renderer import VideoRendererPlugin

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("teztech-video-studio")

app = FastAPI(
    title="Teztech Video Studio",
    description="A fixed branded video template with multilingual, multi-colour congratulations text.",
    version="1.1.0",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

plugins = PluginManager()
plugins.register("archive_importer", ArchiveImporterPlugin())
plugins.register("video_probe", VideoProbePlugin())
plugins.register("message_renderer", MessageRendererPlugin())
plugins.register("video_renderer", VideoRendererPlugin())
plugins.register("exporter", ExporterPlugin())

# A small local single-user app. IDs are unguessable and files stay on this computer.
VIDEO_INDEX: dict[str, dict[str, Any]] = {}
RENDER_JOBS: dict[str, dict[str, Any]] = {}


class TextColorSpan(BaseModel):
    start: int = Field(ge=0, le=MAX_MESSAGE_CHARS)
    end: int = Field(ge=1, le=MAX_MESSAGE_CHARS)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    font_family: Literal["Arial", "Georgia", "Times New Roman", "Verdana", "Trebuchet MS", "Courier New"] | None = None
    text_style: Literal["normal", "bold", "italic", "bold_italic"] | None = None


class PreviewRequest(BaseModel):
    message: str = Field(max_length=MAX_MESSAGE_CHARS)
    text_spans: list[TextColorSpan] = Field(default_factory=list, max_length=320)
    text_overlay_png: str = Field(min_length=16, max_length=5_000_000)


class RenderRequest(BaseModel):
    video_id: str
    message: str = Field(max_length=MAX_MESSAGE_CHARS)
    text_spans: list[TextColorSpan] = Field(default_factory=list, max_length=320)
    text_overlay_png: str = Field(min_length=16, max_length=5_000_000)
    fit_mode: Literal["fit", "fill"] = "fit"
    zoom: float = Field(default=1.0, ge=1.0, le=2.0)
    position_x: int = Field(default=0, ge=-50, le=50)
    position_y: int = Field(default=0, ge=-50, le=50)


def _format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _video_payload(video_id: str, video: dict[str, Any]) -> dict[str, Any]:
    info = video["info"]
    return {
        "id": video_id,
        "filename": video["path"].name,
        "duration_seconds": round(info["duration"], 3),
        "duration": _format_duration(info["duration"]),
        "width": info["width"],
        "height": info["height"],
        "codec": info["codec"],
        "fps": info["fps"],
        "has_audio": info["has_audio"],
        "size_bytes": info["size_bytes"],
    }


def _run_render(
    render_id: str,
    video_id: str,
    message: str,
    fit_mode: Literal["fit", "fill"],
    zoom: float,
    position_x: int,
    position_y: int,
    text_spans: list[dict[str, Any]],
    text_overlay_png: str,
) -> None:
    job = RENDER_JOBS[render_id]
    try:
        job.update({"status": "rendering", "progress": 0.0, "message": "Preparing your video"})
        video = VIDEO_INDEX[video_id]
        rendered_template = WORK_DIR / f"template_{render_id}.png"
        output_path = OUTPUT_DIR / f"Teztech_Video_{render_id[:8]}.mp4"

        plugins.get("message_renderer").render_from_overlay(
            message, rendered_template, text_spans, text_overlay_png
        )

        def on_progress(percent: float, message_text: str) -> None:
            job["progress"] = round(percent, 1)
            job["message"] = message_text

        plugins.get("video_renderer").render(
            video_path=video["path"],
            template_path=rendered_template,
            output_path=output_path,
            duration=video["info"]["duration"],
            has_audio=video["info"]["has_audio"],
            progress=on_progress,
            fit_mode=fit_mode,
            zoom=zoom,
            position_x=position_x,
            position_y=position_y,
        )
        # The preview image is temporary; the exported MP4 is retained for download.
        try:
            rendered_template.unlink(missing_ok=True)
        except OSError:
            pass
        job.update({
            "status": "complete",
            "progress": 100.0,
            "message": "Your Teztech video is ready",
            "output_path": str(output_path),
            "download_name": output_path.name,
            "duration": video["info"]["duration"],
            "output_width": 1080,
            "output_height": 1920,
        })
    except Exception as exc:  # surfaced to the UI as a concise job error
        logger.exception("Render failed for job %s", render_id)
        job.update({"status": "error", "message": str(exc), "progress": 0.0})


@app.get("/")
async def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/health")
async def health() -> dict[str, Any]:
    probe = plugins.get("video_probe")
    renderer = plugins.get("video_renderer")
    return {
        "ok": True,
        "ffprobe_available": probe.available(),
        "ffmpeg_available": renderer.available(),
        "plugins": plugins.names(),
        "template_available": TEMPLATE_PATH.exists(),
        "text_overlay_mode": "browser-shaped PNG (Indic-script compatible)",
        "app_version": "1.1.0",
    }


@app.get("/api/defaults")
async def defaults() -> dict[str, Any]:
    video_frame_width = int(round(VIDEO_BOX["w"] * (OUTPUT_W / TEMPLATE_W) / 2) * 2)
    video_frame_height = int(round(VIDEO_BOX["h"] * (OUTPUT_H / TEMPLATE_H) / 2) * 2)
    return {
        "message": DEFAULT_MESSAGE,
        "max_message_chars": MAX_MESSAGE_CHARS,
        "video_frame_width": video_frame_width,
        "video_frame_height": video_frame_height,
    }


@app.post("/api/upload")
async def upload_zip(file: UploadFile = File(...)) -> dict[str, Any]:
    filename = Path(file.filename or "upload.zip").name
    if Path(filename).suffix.lower() != ".zip":
        raise HTTPException(status_code=400, detail="Please upload a ZIP file containing your video.")

    job_id = uuid.uuid4().hex
    job_dir = WORK_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    archive_path = job_dir / "uploaded_video.zip"
    total = 0

    try:
        with archive_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ZIP_BYTES:
                    raise HTTPException(status_code=413, detail="ZIP is larger than the 2 GB upload limit.")
                out.write(chunk)

        extracted = await asyncio.to_thread(
            plugins.get("archive_importer").extract,
            archive_path,
            job_dir / "extracted",
        )
        found = await asyncio.to_thread(plugins.get("video_probe").discover, extracted)
        if not found:
            raise HTTPException(
                status_code=422,
                detail="No readable video was found in this ZIP. Add an MP4, MOV, MKV, AVI, WEBM or another FFmpeg-supported video file.",
            )

        videos: list[dict[str, Any]] = []
        for item in found:
            video_id = uuid.uuid4().hex
            VIDEO_INDEX[video_id] = {"path": item["path"], "info": {k: v for k, v in item.items() if k != "path"}}
            videos.append(_video_payload(video_id, VIDEO_INDEX[video_id]))

        logger.info("Imported ZIP %s; found %d readable video(s)", filename, len(videos))
        return {
            "upload_id": job_id,
            "videos": videos,
            "selected_video_id": videos[0]["id"] if len(videos) == 1 else None,
            "video_count": len(videos),
        }
    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    except ValueError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("ZIP upload failed")
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail="The ZIP could not be processed. Check the file and try again.") from exc
    finally:
        await file.close()


@app.get("/api/media/{video_id}")
async def media(video_id: str) -> FileResponse:
    video = VIDEO_INDEX.get(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video session not found. Upload the ZIP again.")
    return FileResponse(video["path"], media_type="video/mp4")


@app.post("/api/preview")
async def preview(request: PreviewRequest) -> Response:
    preview_path = WORK_DIR / f"preview_{uuid.uuid4().hex}.png"
    try:
        span_data = [span.model_dump() for span in request.text_spans]
        await asyncio.to_thread(
            plugins.get("message_renderer").render_from_overlay,
            request.message, preview_path, span_data, request.text_overlay_png,
        )
        image_bytes = preview_path.read_bytes()
        return Response(content=image_bytes, media_type="image/png", headers={"Cache-Control": "no-store"})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        preview_path.unlink(missing_ok=True)


@app.post("/api/render")
async def start_render(request: RenderRequest) -> dict[str, str]:
    video = VIDEO_INDEX.get(request.video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Upload a ZIP and select a video first.")
    if not request.message.strip():
        raise HTTPException(status_code=422, detail="Enter the congratulations text.")
    if len(request.message) > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=422, detail=f"Keep the message within {MAX_MESSAGE_CHARS} characters.")
    if not plugins.get("video_renderer").available() or not plugins.get("video_probe").available():
        raise HTTPException(status_code=503, detail="FFmpeg and FFprobe must be installed and available in PATH.")

    render_id = uuid.uuid4().hex
    RENDER_JOBS[render_id] = {"status": "queued", "progress": 0.0, "message": "Waiting to start"}
    thread = threading.Thread(
        target=_run_render,
        args=(
            render_id, request.video_id, request.message, request.fit_mode,
            request.zoom, request.position_x, request.position_y,
            [span.model_dump() for span in request.text_spans],
            request.text_overlay_png,
        ),
        daemon=True,
    )
    thread.start()
    return {"render_id": render_id}


@app.get("/api/render/{render_id}/status")
async def render_status(render_id: str) -> dict[str, Any]:
    job = RENDER_JOBS.get(render_id)
    if not job:
        raise HTTPException(status_code=404, detail="Render session not found.")
    result = {k: v for k, v in job.items() if k != "output_path"}
    if job.get("status") == "complete":
        result["download_url"] = f"/api/render/{render_id}/download"
    return result


@app.get("/api/render/{render_id}/download")
async def download_render(render_id: str) -> FileResponse:
    job = RENDER_JOBS.get(render_id)
    if not job or job.get("status") != "complete":
        raise HTTPException(status_code=404, detail="The completed video is not available yet.")
    return plugins.get("exporter").response(Path(job["output_path"]), job["download_name"])


@app.get("/api/plugins")
async def list_plugins() -> dict[str, list[str]]:
    return {"plugins": plugins.names()}
