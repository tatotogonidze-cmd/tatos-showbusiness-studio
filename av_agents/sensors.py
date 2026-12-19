"""Read-only audio/video technical QA probes powered by FFmpeg for AUDITOR & MASTER agents."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_root = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_root.exists():
        matches = list(winget_root.rglob("ffmpeg.exe"))
        if matches:
            return str(matches[0])
    raise FileNotFoundError("ffmpeg executable not found in PATH or WinGet packages.")


def probe_streams(ffmpeg: str, video_path: str) -> Dict[str, Any]:
    proc = subprocess.run([ffmpeg, "-hide_banner", "-i", video_path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    raw = proc.stderr

    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+).*?bitrate:\s*(\d+)\s*kb/s", raw)
    duration_s = 0.0
    bitrate_kbps = 0
    if dur_m:
        h, m, s, br = dur_m.groups()
        duration_s = int(h) * 3600 + int(m) * 60 + float(s)
        bitrate_kbps = int(br)

    vid_m = re.search(r"Stream #\d+:\d+.*?: Video:\s*([^,\s]+).*?,\s*(\d+)x(\d+).*?,\s*(\d+(?:\.\d+)?)\s*fps", raw)
    video_info: Dict[str, Any] = {}
    if vid_m:
        codec, w, h, fps = vid_m.groups()
        video_info = {
            "codec": codec,
            "width": int(w),
            "height": int(h),
            "fps": float(fps),
            "bt709": "bt709" in raw,
        }

    aud_m = re.search(r"Stream #\d+:\d+.*?: Audio:\s*([^,\s]+).*?,\s*(\d+)\s*Hz,\s*([^,]+)", raw)
    audio_info: Dict[str, Any] = {}
    if aud_m:
        acodec, sr, ch = aud_m.groups()
        audio_info = {
            "codec": acodec,
            "sample_rate_hz": int(sr),
            "channels": ch.strip(),
        }

    # Check MP4 faststart (moov before mdat in first 64 KB)
    faststart = False
    try:
        with open(video_path, "rb") as f:
            head = f.read(65536)
            moov_idx = head.find(b"moov")
            mdat_idx = head.find(b"mdat")
            if moov_idx != -1 and (mdat_idx == -1 or moov_idx < mdat_idx):
                faststart = True
    except OSError:
        pass

    return {
        "file": str(Path(video_path).resolve()),
        "size_mb": round(os.path.getsize(video_path) / (1024 * 1024), 2),
        "duration_s": round(duration_s, 3),
        "bitrate_kbps": bitrate_kbps,
        "faststart_moov_front": faststart,
        "video": video_info,
        "audio": audio_info,
    }


def probe_cadence(ffmpeg: str, video_path: str, sample_seconds: float = 5.0) -> Dict[str, Any]:
    """Check unique frames in a sample window using mpdecimate to detect frozen telecine duplicates."""
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-t",
            str(sample_seconds),
            "-i",
            video_path,
            "-vf",
            "mpdecimate",
            "-vsync",
            "vfr",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    matches = re.findall(r"frame=\s*(\d+)", proc.stderr)
    unique_frames = int(matches[-1]) if matches else 0
    unique_fps = round(unique_frames / sample_seconds, 2) if sample_seconds > 0 else 0.0
    return {
        "sample_seconds": sample_seconds,
        "unique_frames": unique_frames,
        "effective_unique_fps": unique_fps,
    }


def probe_loudness(ffmpeg: str, media_path: str, sample_seconds: float = 30.0) -> Dict[str, Any]:
    """Measure EBU R128 integrated loudness (LUFS) and True Peak (dBTP)."""
    cmd = [ffmpeg, "-hide_banner", "-nostats"]
    if sample_seconds > 0:
        cmd += ["-t", str(sample_seconds)]
    cmd += ["-i", media_path, "-af", "ebur128=peak=true", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    i_m = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", proc.stderr)
    tp_m = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", proc.stderr)
    return {
        "integrated_lufs": float(i_m[-1]) if i_m else None,
        "true_peak_dbfs": float(tp_m[-1]) if tp_m else None,
    }


def run_audit(video_path: str, brief_path: Optional[str] = None) -> Dict[str, Any]:
    ffmpeg = find_ffmpeg()
    streams = probe_streams(ffmpeg, video_path)
    cadence = probe_cadence(ffmpeg, video_path, sample_seconds=5.0)
    loudness = probe_loudness(ffmpeg, video_path, sample_seconds=30.0)

    checks = []
    vid = streams.get("video", {})
    aud = streams.get("audio", {})

    checks.append({
        "check": "video_stream_present",
        "pass": bool(vid),
        "detail": vid,
    })
    checks.append({
        "check": "audio_stream_present",
        "pass": bool(aud) and aud.get("sample_rate_hz", 0) >= 44100,
        "detail": aud,
    })
    checks.append({
        "check": "faststart_moov_atom",
        "pass": bool(streams.get("faststart_moov_front")),
        "detail": streams.get("faststart_moov_front"),
    })

    if brief_path and os.path.exists(brief_path):
        with open(brief_path, "r", encoding="utf-8") as f:
            brief = json.load(f)
        target_fps = brief.get("target_fps")
        if target_fps:
            checks.append({
                "check": "target_fps_match",
                "pass": abs(vid.get("fps", 0) - float(target_fps)) < 0.1,
                "detail": f"actual={vid.get('fps')}, expected={target_fps}",
            })
        target_dur = brief.get("duration_target_s")
        if target_dur:
            checks.append({
                "check": "target_duration_match",
                "pass": abs(streams.get("duration_s", 0) - float(target_dur)) <= 1.0,
                "detail": f"actual={streams.get('duration_s')}, expected={target_dur}",
            })

    overall_pass = all(c["pass"] for c in checks)
    return {
        "status": "PASS" if overall_pass else "FAIL",
        "streams": streams,
        "cadence": cadence,
        "loudness": loudness,
        "checks": checks,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Read-Only Audio-Video QA Sensors")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Run full technical QA audit on a video/master file")
    p_audit.add_argument("--video", required=True, help="Path to MP4/MOV video file")
    p_audit.add_argument("--brief", default=None, help="Optional path to brief.json")

    args = parser.parse_args()
    if args.cmd == "audit":
        report = run_audit(args.video, args.brief)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "PASS" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
