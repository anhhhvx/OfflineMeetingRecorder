import json
import sys
from pathlib import Path
from flask import Flask, jsonify, render_template, send_from_directory, abort
from flask import request

# Keep `python web/server.py` available as a read-only viewer.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import read_metadata
from web.recording import RecordingConflict

BASE_DIR = Path(__file__).resolve().parent.parent
SESSIONS_DIR = BASE_DIR / "data" / "sessions"

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "web" / "templates"),
    static_folder=str(BASE_DIR / "web" / "static"),
)


@app.route("/")
def index():
    return render_template("index.html")


def session_directory(session_id):
    if not session_id or session_id in {".", ".."} or any(c in session_id for c in "/\\:"):
        return None
    session_dir = (SESSIONS_DIR / session_id).resolve()
    if session_dir.parent == SESSIONS_DIR.resolve() and session_dir.is_dir():
        return session_dir
    return None


def recording_service():
    service = app.config.get("RECORDING_SERVICE")
    if service is None:
        abort(503, description="Khởi động bằng python main.py để bật tính năng thu âm.")
    return service


@app.get("/api/recording")
def current_recording():
    service = app.config.get("RECORDING_SERVICE")
    return jsonify(enabled=service is not None, session=service.current() if service else None)


@app.post("/api/recording/start")
def start_recording():
    service = recording_service()
    if not request.is_json:
        return jsonify(error="Yêu cầu điều khiển ghi âm phải dùng application/json."), 415
    try:
        return jsonify(service.start()), 201
    except RecordingConflict as exc:
        return jsonify(error=str(exc)), 409
    except (OSError, RuntimeError, ValueError) as exc:
        app.logger.warning("Could not start recording: %s", exc)
        return jsonify(error=str(exc)), 503


@app.post("/api/recording/<session_id>/stop")
def stop_recording(session_id):
    service = recording_service()
    if not request.is_json:
        return jsonify(error="Yêu cầu điều khiển ghi âm phải dùng application/json."), 415
    try:
        metadata = service.stop(session_id)
        return jsonify(metadata), 202 if metadata["status"] == "processing" else 200
    except RecordingConflict as exc:
        return jsonify(error=str(exc)), 409
    except (OSError, RuntimeError) as exc:
        app.logger.warning("Could not stop recording: %s", exc)
        return jsonify(error=str(exc)), 503


@app.get("/api/sessions/<session_id>/status")
def get_session_status(session_id):
    session_dir = session_directory(session_id)
    if session_dir is None:
        abort(404)
    metadata = read_metadata(session_dir)
    response = jsonify(metadata)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/sessions")
def list_sessions():
    """Trả về danh sách các cuộc họp có trong data/sessions/."""
    if not SESSIONS_DIR.exists():
        return jsonify([])

    sessions = []
    # for session_dir in sorted(SESSIONS_DIR.iterdir(), reverse=True):
    #     if not session_dir.is_dir():
    #         continue
    #     meta_file = session_dir / "metadata.json"
    #     if meta_file.exists():
    #         with open(meta_file, "r", encoding="utf-8") as f:
    #             meta = json.load(f)
    #     else:
    #         meta = {"session_id": session_dir.name, "title": session_dir.name}
    #     sessions.append(meta)
    for entry in sorted(SESSIONS_DIR.iterdir(), reverse=True):
        session_dir = session_directory(entry.name)
        if session_dir is not None:
            meta = read_metadata(session_dir)
            if meta.get("status", "ready") == "ready":
                sessions.append(meta)

    return jsonify(sessions)


@app.route("/api/sessions/<session_id>/transcript")
def get_transcript(session_id: str):
    """Trả về nội dung transcript.json của một phiên họp."""
    # transcript_file = SESSIONS_DIR / session_id / "transcript.json"
    session_dir = session_directory(session_id)
    if session_dir is None or read_metadata(session_dir).get("status", "ready") != "ready":
        abort(404, description="Transcript chưa sẵn sàng.")
    transcript_file = session_dir / "transcript.json"
    if not transcript_file.exists():
        abort(404, description="Không tìm thấy file transcript.json")

    with open(transcript_file, "r", encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.route("/api/sessions/<session_id>/audio")
def get_audio(session_id: str):
    """Cung cấp file âm thanh để trình duyệt phát và hỗ trợ tua (Range requests)."""
    # session_dir = SESSIONS_DIR / session_id
    session_dir = session_directory(session_id)
    if session_dir is None or read_metadata(session_dir).get("status", "ready") != "ready":
        abort(404, description="Bản ghi chưa sẵn sàng.")
    for filename in ["recording.m4a", "processed.wav"]:
        if (session_dir / filename).exists():
            return send_from_directory(session_dir, filename, conditional=True)
    abort(404, description="Không tìm thấy file âm thanh")


if __name__ == "__main__":
    # app.run(host="0.0.0.0", port=5000, debug=True)
    app.run(host="0.0.0.0", port=5000, debug=False)
