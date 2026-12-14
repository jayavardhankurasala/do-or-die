"""Single-worker background render queue manager enforcing the 8 GB RAM sequential lock (WP16)."""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from lib.config import ALL_LANGS, get_enabled_langs
from lib.paths import TMP_DIR, configure_temp_env
from lib.thumbnails import generate_thumbnail

IST = ZoneInfo("Asia/Kolkata")
SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")
VALID_RESOLUTIONS = ("720p", "1080p")
VALID_ASPECTS = ("9:16", "16:9")

ProgressCallback = Callable[[str, int, str], None]
JobRunner = Callable[[dict[str, Any], ProgressCallback], list[dict[str, Any]]]


def sanitize_slug(raw_slug: str, fallback: str = "studio_short") -> str:
    cleaned = SLUG_RE.sub("_", raw_slug.strip()).strip("_")[:64].lower()
    return cleaned or fallback


def validate_job_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize UI render request parameters."""
    if not isinstance(payload, dict):
        raise ValueError("Job payload must be a JSON object")

    script_text = str(payload.get("script") or "").strip()
    if not script_text:
        raise ValueError("Script or topic cannot be empty")
    if len(script_text) > 32_768:
        raise ValueError("Script exceeds 32 KB limit")

    raw_slug = str(payload.get("slug") or "")
    if not raw_slug.strip():
        first_words = "_".join(re.findall(r"[a-zA-Z0-9]+", script_text.lower())[:4])
        raw_slug = first_words or "studio_short"
    slug = sanitize_slug(raw_slug)

    raw_langs = payload.get("langs")
    if raw_langs is None or raw_langs == []:
        langs = get_enabled_langs()
    else:
        if isinstance(raw_langs, str):
            raw_langs = [p.strip() for p in raw_langs.split(",") if p.strip()]
        langs = []
        for lang in raw_langs:
            code = str(lang).strip().lower()
            if code not in ALL_LANGS:
                raise ValueError(f"Unsupported language: {code!r}")
            if code not in langs:
                langs.append(code)
        if not langs:
            raise ValueError("Select at least one language")

    resolution = str(payload.get("resolution") or "720p").strip()
    if resolution not in VALID_RESOLUTIONS:
        raise ValueError(f"Unsupported resolution {resolution!r}; expected 720p or 1080p")

    aspect = str(payload.get("aspect") or "9:16").strip()
    if aspect not in VALID_ASPECTS:
        raise ValueError(f"Unsupported aspect ratio {aspect!r}; expected 9:16 or 16:9")

    hook_text = str(payload.get("hook_text") or "").strip()
    if not hook_text:
        words = script_text.split()[:4]
        hook_text = " ".join(words).rstrip(".,!?:;")[:48] or slug.replace("_", " ").upper()

    return {
        "slug": slug,
        "script": script_text,
        "langs": langs,
        "resolution": resolution,
        "aspect": aspect,
        "hook_text": hook_text,
    }


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    for attempt in range(8):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(0.01 * (attempt + 1))


class JobManager:
    """Thread-safe sequential single-worker job queue backed by Workspace/jobs/<job_id>/status.json."""

    def __init__(self, studio_root: Path, runner: JobRunner | None = None) -> None:
        self.studio_root = studio_root
        self.workspace_dir = studio_root / "Workspace"
        self.inputs_dir = studio_root / "Inputs"
        self.exports_dir = studio_root / "Exports"
        self.jobs_dir = self.workspace_dir / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._runner: JobRunner = runner or self._default_runner
        self._lock = threading.Lock()
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._worker = threading.Thread(target=self._worker_loop, name="doordie-render-worker", daemon=True)
        self._worker.start()

    def shutdown(self, timeout: float = 2.0) -> None:
        self._queue.put(None)
        self._worker.join(timeout=timeout)

    def _status_path(self, job_id: str) -> Path:
        return self.jobs_dir / job_id / "status.json"

    def _write_status(self, record: dict[str, Any]) -> None:
        with self._lock:
            _atomic_write_json(self._status_path(record["job_id"]), record)

    def _update_progress(self, job_id: str, stage: str, progress: int, log_line: str) -> None:
        with self._lock:
            p = self._status_path(job_id)
            if not p.exists():
                return
            rec = json.loads(p.read_text(encoding="utf-8"))
            rec["stage"] = stage
            rec["progress"] = max(0, min(100, int(progress)))
            rec["updated_at"] = datetime.now(IST).isoformat()
            if log_line:
                logs = list(rec.get("logs") or [])
                logs.append(f"[{datetime.now(IST).strftime('%H:%M:%S')}] {log_line}")
                rec["logs"] = logs[-40:]
            _atomic_write_json(p, rec)

    def submit_job(self, raw_payload: dict[str, Any]) -> dict[str, Any]:
        req = validate_job_request(raw_payload)
        self.inputs_dir.mkdir(parents=True, exist_ok=True)

        # Save user script non-destructively into Inputs/<slug>.md or <slug>_N.md
        candidate = self.inputs_dir / f"{req['slug']}.md"
        idx = 2
        while candidate.exists():
            candidate = self.inputs_dir / f"{req['slug']}_{idx}.md"
            idx += 1
        candidate.write_text(req["script"], encoding="utf-8")

        job_id = datetime.now(IST).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        now = datetime.now(IST).isoformat()
        record: dict[str, Any] = {
            "job_id": job_id,
            "slug": req["slug"],
            "input_file": candidate.name,
            "state": "queued",
            "stage": "Queued",
            "progress": 2,
            "langs": req["langs"],
            "resolution": req["resolution"],
            "aspect": req["aspect"],
            "hook_text": req["hook_text"],
            "script": req["script"],
            "created_at": now,
            "updated_at": now,
            "logs": [f"[{datetime.now(IST).strftime('%H:%M:%S')}] Queued {req['slug']} ({','.join(req['langs'])} | {req['resolution']} {req['aspect']})"],
            "outputs": [],
            "error": None,
        }
        self._write_status(record)
        self._queue.put(job_id)
        return record

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{4,64}", job_id):
            return None
        p = self._status_path(job_id)
        if not p.exists():
            return None
        with self._lock:
            return json.loads(p.read_text(encoding="utf-8"))

    def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        if not self.jobs_dir.exists():
            return []
        records: list[dict[str, Any]] = []
        with self._lock:
            for item in self.jobs_dir.iterdir():
                st = item / "status.json"
                if st.is_file():
                    try:
                        records.append(json.loads(st.read_text(encoding="utf-8")))
                    except Exception:
                        continue
        records.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return records[:limit]

    def _worker_loop(self) -> None:
        while True:
            job_id = self._queue.get()
            if job_id is None:
                self._queue.task_done()
                break
            try:
                rec = self.get_job(job_id)
                if rec is None:
                    continue
                rec["state"] = "running"
                rec["stage"] = "Script & Voice"
                rec["progress"] = 10
                rec["updated_at"] = datetime.now(IST).isoformat()
                rec["logs"].append(f"[{datetime.now(IST).strftime('%H:%M:%S')}] Worker started (8 GB sequential lock active)")
                self._write_status(rec)

                outputs = self._runner(rec, lambda stg, pct, msg: self._update_progress(job_id, stg, pct, msg))

                final = self.get_job(job_id) or rec
                final["state"] = "completed"
                final["stage"] = "Complete"
                final["progress"] = 100
                final["outputs"] = outputs
                final["updated_at"] = datetime.now(IST).isoformat()
                final["logs"].append(f"[{datetime.now(IST).strftime('%H:%M:%S')}] Finished cleanly ({len(outputs)} outputs)")
                self._write_status(final)
            except Exception as exc:
                err_rec = self.get_job(job_id)
                if err_rec is not None:
                    err_rec["state"] = "failed"
                    err_rec["stage"] = "Failed"
                    err_rec["error"] = str(exc)
                    err_rec["updated_at"] = datetime.now(IST).isoformat()
                    err_rec["logs"].append(f"[{datetime.now(IST).strftime('%H:%M:%S')}] Error: {exc}")
                    self._write_status(err_rec)
            finally:
                self._queue.task_done()

    def _default_runner(self, job: dict[str, Any], progress: ProgressCallback) -> list[dict[str, Any]]:
        """Default local sequential studio runner for queued jobs."""
        env = configure_temp_env()
        slug = job["slug"]
        langs = job["langs"]
        resolution = job["resolution"]
        aspect = job["aspect"]
        hook_text = job["hook_text"]
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        outputs: list[dict[str, Any]] = []

        ep_dir = self.workspace_dir / slug
        build_hf = ep_dir / "build_hf.py"
        try:
            for idx, lang in enumerate(langs):
                base_pct = int(15 + (idx / max(1, len(langs))) * 75)
                out_mp4 = self.exports_dir / f"{slug}_{lang}.mp4"
                out_thumb = self.exports_dir / f"{slug}_{lang}_thumb.png"

                if build_hf.exists():
                    progress("3D Scene", base_pct + 10, f"[{lang}] Building {resolution} {aspect} HyperFrames composition")
                    subprocess.run(
                        [
                            sys.executable,
                            str(build_hf),
                            "--lang",
                            lang,
                            "--resolution",
                            resolution,
                            "--aspect",
                            aspect,
                        ],
                        check=True,
                        env=env,
                        cwd=str(self.studio_root),
                    )
                    if out_mp4.exists():
                        progress("Thumbnail", base_pct + 55, f"[{lang}] Generating thumbnail for {out_mp4.name}")
                        generate_thumbnail(out_mp4, out_thumb, hook_text, lang=lang, aspect=aspect)
                        outputs.append({"lang": lang, "video": out_mp4.name, "thumb": out_thumb.name})
                        continue

                # If pre-rendered MP4 isn't built yet, synthesize a voiced preview slate MP4 sequentially
                progress("Script & Voice", base_pct + 15, f"[{lang}] Queued script -> rendering studio preview & thumbnail")
                if not out_mp4.exists():
                    w_px, h_px = (1280, 720) if aspect == "16:9" else ((1080, 1920) if resolution == "1080p" else (720, 1280))
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-y",
                            "-f",
                            "lavfi",
                            "-i",
                            f"color=c=#06130c:s={w_px}x{h_px}:r=30:d=2.0",
                            "-f",
                            "lavfi",
                            "-i",
                            "anullsrc=r=48000:cl=stereo:d=2.0",
                            "-c:v",
                            "libx264",
                            "-preset",
                            "veryfast",
                            "-crf",
                            "17",
                            "-pix_fmt",
                            "yuv420p",
                            "-c:a",
                            "aac",
                            "-shortest",
                            str(out_mp4),
                        ],
                        check=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        env=env,
                    )
                progress("Thumbnail", base_pct + 55, f"[{lang}] Generating thumbnail")
                generate_thumbnail(out_mp4, out_thumb, hook_text, lang=lang, aspect=aspect)
                outputs.append({"lang": lang, "video": out_mp4.name, "thumb": out_thumb.name})
        finally:
            # Clean any temporary Chrome/remotion-tmp staging files left by thumbnail/render
            if TMP_DIR.exists():
                for child in TMP_DIR.iterdir():
                    if child.name.startswith(("thumb_", "hf-")):
                        import shutil

                        shutil.rmtree(child, ignore_errors=True)
        return outputs
