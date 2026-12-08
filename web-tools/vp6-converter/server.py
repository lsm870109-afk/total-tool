#!/usr/bin/env python3
"""Local-only EA VP6 conversion service for NBA Live 06."""
from __future__ import annotations
import json, os, re, shutil, subprocess, tempfile, time
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
HOST, PORT = "127.0.0.1", 8765
MAX_UPLOAD = 2 * 1024 * 1024 * 1024
LOCAL_FFMPEG = ROOT / "tools" / "ffmpeg" / "bin"
FFMPEG = os.environ.get("FFMPEG", str(LOCAL_FFMPEG / "ffmpeg.exe") if (LOCAL_FFMPEG / "ffmpeg.exe").is_file() else "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", str(LOCAL_FFMPEG / "ffprobe.exe") if (LOCAL_FFMPEG / "ffprobe.exe").is_file() else "ffprobe")
NIHAV = os.environ.get("NIHAV_ENCODER", str(ROOT / "tools" / "nihav-encoder.exe"))

def run(cmd, timeout=7200):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, errors="replace", timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as e:
        raise RuntimeError(f"실행 파일을 찾을 수 없어: {e.filename}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("변환 제한 시간(2시간)을 초과했어.") from e
    if p.returncode:
        detail = (p.stderr or p.stdout or "세부 오류 없음")[-7000:]
        raise RuntimeError(f"외부 프로그램 종료 코드 {p.returncode}\n{detail}")
    return p

def tool_status():
    missing = []
    for exe, label in ((FFMPEG, "FFmpeg"), (FFPROBE, "FFprobe"), (NIHAV, "NihAV nihav-encoder")):
        found = shutil.which(exe) if not os.path.isabs(exe) else (exe if Path(exe).is_file() else None)
        if not found: missing.append(label + " 실행 파일을 찾지 못함")
    return missing

def probe(path):
    p = run([FFPROBE, "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height,r_frame_rate,avg_frame_rate,duration,nb_frames,sample_rate,channels",
             "-of", "json", str(path)], timeout=120)
    try: return json.loads(p.stdout)
    except json.JSONDecodeError: raise RuntimeError("입력 영상 정보를 읽지 못했어.")

def multipart(body, content_type):
    msg = BytesParser(policy=default).parsebytes(
        ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode() + body)
    fields, upload = {}, None
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        data = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename:
            upload = (Path(filename).name, data)
        elif name:
            fields[name] = data.decode("utf-8", "replace")
    return fields, upload

class Handler(BaseHTTPRequestHandler):
    server_version = "NBA06VP6Local/1.1"
    def log_message(self, *_): pass
    def send_json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data))); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            missing = tool_status()
            return self.send_json(200, {"ready": not missing, "missing": missing})
        if path in ("/", "/index.html"):
            data = (ROOT / "index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        self.send_error(404)
    def do_POST(self):
        if urlparse(self.path).path != "/api/convert": return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_UPLOAD: return self.send_json(413, {"error":"파일이 비어 있거나 2GB 제한을 넘었어."})
            ctype = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in ctype: return self.send_json(400, {"error":"multipart/form-data 요청이 필요해."})
            fields, item = multipart(self.rfile.read(length), ctype)
            if not item or not item[1]: return self.send_json(400, {"error":"업로드된 영상이 없어."})
            filename, payload = item
            fps = float(fields.get("fps", "30"))
            if fps not in (15.0, 24.0, 25.0, 29.97, 30.0): return self.send_json(400, {"error":"지원하지 않는 프레임레이트야."})
            resolution = fields.get("resolution", "source")
            if resolution not in ("source", "640x480", "1280x960"):
                return self.send_json(400, {"error":"지원하지 않는 출력 해상도야."})
            fit = fields.get("fit", "contain")
            if fit not in ("contain", "cover", "stretch"):
                return self.send_json(400, {"error":"화면 맞춤 설정이 잘못됐어."})
            sync_audio = fields.get("sync_audio", "on") == "on"
            version = fields.get("version", "vp61")
            if version not in ("vp60", "vp61", "vp62"): return self.send_json(400, {"error":"VP6 버전 값이 잘못됐어."})
            quant = int(fields.get("quant", "40"))
            if not 0 <= quant <= 63: return self.send_json(400, {"error":"양자화 값은 0~63이어야 해."})
            audio = fields.get("audio", "keep")
            if audio not in ("keep", "none"): return self.send_json(400, {"error":"오디오 설정이 잘못됐어."})
            missing = tool_status()
            if missing: return self.send_json(503, {"error":"변환 도구 준비가 안 됐어.", "detail":"\n".join(missing)+"\nsetup.bat을 실행해 줘."})
            with tempfile.TemporaryDirectory(prefix="nba06_vp6_") as td:
                td = Path(td); src = td / "source_input"; avi = td / "prepared.avi"; out = td / "converted.vp6"
                src.write_bytes(payload)
                meta = probe(src)
                streams = meta.get("streams", [])
                video = next((s for s in streams if s.get("codec_type") == "video"), None)
                if not video: return self.send_json(400, {"error":"입력 파일에서 영상 스트림을 찾지 못했어."})
                if not video.get("width") or not video.get("height"): return self.send_json(400, {"error":"영상 해상도를 확인할 수 없어."})
                has_audio = any(s.get("codec_type") == "audio" for s in streams) and audio == "keep"
                # Optional fixed 4:3 output. contain preserves the full image with bars;
                # cover fills the frame by cropping; stretch intentionally distorts.
                if resolution == "source":
                    vf = "scale=ceil(iw/2)*2:ceil(ih/2)*2,pad=ceil(iw/16)*16:ceil(ih/16)*16:(ow-iw)/2:(oh-ih)/2"
                else:
                    ow, oh = (640, 480) if resolution == "640x480" else (1280, 960)
                    if fit == "contain":
                        vf = f"scale={ow}:{oh}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={ow}:{oh}:(ow-iw)/2:(oh-ih)/2"
                    elif fit == "cover":
                        vf = f"scale={ow}:{oh}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={ow}:{oh}"
                    else:
                        vf = f"scale={ow}:{oh}"
                vf += f",fps={fps}"
                cmd = [FFMPEG, "-hide_banner", "-y", "-i", str(src), "-map", "0:v:0", "-vf", vf,
                       "-c:v", "rawvideo", "-pix_fmt", "yuv420p"]
                if has_audio:
                    cmd += ["-map", "0:a:0"]
                    # Align embedded source audio to the video duration without changing its pitch.
                    # This is PCM-path duration matching, not the separately validated EA ADPCM DAT packet workflow.
                    duration = video.get("duration")
                    if not duration:
                        try:
                            frame_count = float(video.get("nb_frames", 0))
                            rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or ""
                            num, den_rate = rate.split("/", 1)
                            rate_value = float(num) / float(den_rate)
                            if frame_count > 0 and rate_value > 0:
                                duration = frame_count / rate_value
                        except (TypeError, ValueError, ZeroDivisionError):
                            duration = None
                    if sync_audio and duration:
                        try:
                            duration = float(duration)
                            if 0 < duration < 86400:
                                cmd += ["-af", f"apad,atrim=duration={duration:.6f}"]
                        except (TypeError, ValueError):
                            pass
                    cmd += ["-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2"]
                else: cmd += ["-an"]
                cmd += ["-f", "avi", str(avi)]
                run(cmd, timeout=7200)
                # NihAV's published EA muxer recipe uses this timebase at 30 fps.
                # Scale the denominator to retain the selected output frame rate.
                den = round(983019 * fps / 30.0)
                timebase = f"32767/{den}"
                enc = f"timebase={timebase},encoder=vp6,version={version},quant={quant}"
                nihav_cmd = [NIHAV, "--input", str(avi), "--output", str(out),
                             "--output-format", "ea", "--ostream0", enc]
                if not has_audio: nihav_cmd.append("-an")
                run(nihav_cmd, timeout=7200)
                if not out.exists() or out.stat().st_size < 64:
                    raise RuntimeError("인코더가 유효한 출력 파일을 만들지 못했어.")
                with out.open("rb") as f: magic = f.read(4)
                if magic != b"MVhd":
                    raise RuntimeError("출력 파일의 EA MVhd 헤더가 확인되지 않아. 이 파일은 게임용 .vp6로 제공하지 않을게.")
                result = out.read_bytes()
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", fields.get("filename", "NBA06_converted.vp6"))[:80]
            if not safe.lower().endswith(".vp6"): safe += ".vp6"
            self.send_response(200); self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{safe}"')
            self.send_header("Content-Length", str(len(result))); self.send_header("X-EA-Header-Check", "MVhd")
            self.end_headers(); self.wfile.write(result)
        except RuntimeError as e:
            self.send_json(500, {"error":"변환 중 오류가 발생했어.", "detail":str(e)})
        except Exception as e:
            self.send_json(500, {"error":"요청 처리 중 예기치 못한 오류가 발생했어.", "detail":str(e)})

if __name__ == "__main__":
    missing = tool_status()
    print("NBA06 EA VP6 Converter")
    if missing:
        print("준비 필요:")
        for x in missing: print(" -", x)
    print(f"브라우저에서 http://{HOST}:{PORT} 접속")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
