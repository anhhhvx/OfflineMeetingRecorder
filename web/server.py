import json
import shutil
import sys
from pathlib import Path
from flask import Flask, jsonify, render_template, send_from_directory, abort
from flask import request

# Keep `python web/server.py` available as a read-only viewer.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import read_metadata, write_metadata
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


def _update_transcript_title(session_dir: Path, title: str):
    """Đồng bộ trường title trong transcript.json nếu file đã tồn tại."""
    transcript_file = session_dir / "transcript.json"
    if not transcript_file.is_file():
        return
    with transcript_file.open("r", encoding="utf-8") as source:
        data = json.load(source)
    data["title"] = title
    temporary = session_dir / "transcript.partial"
    try:
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False, indent=2)
        temporary.replace(transcript_file)
    finally:
        temporary.unlink(missing_ok=True)


@app.patch("/api/sessions/<session_id>")
def rename_session(session_id: str):
    """Đổi tên hiển thị của phiên ghi âm và cập nhật ngay vào file JSON."""
    if not request.is_json:
        return jsonify(error="Yêu cầu đổi tên phải dùng application/json."), 415

    session_dir = session_directory(session_id)
    if session_dir is None:
        return jsonify(error="Không tìm thấy phiên ghi âm."), 404

    service = app.config.get("RECORDING_SERVICE")
    metadata = read_metadata(session_dir)
    if (service and service.is_session_active(session_dir)) or metadata.get("status") in {"recording", "processing"}:
        return jsonify(error="Không thể đổi tên khi phiên đang ghi âm hoặc đang xử lý."), 409

    payload = request.get_json(silent=True) or {}
    raw_title = payload.get("title")
    if not isinstance(raw_title, str):
        return jsonify(error="Tên cuộc họp không hợp lệ."), 400
    new_title = raw_title.strip()
    if not new_title:
        return jsonify(error="Tên cuộc họp không được để trống."), 400
    if len(new_title) > 200:
        return jsonify(error="Tên cuộc họp quá dài (tối đa 200 ký tự)."), 400

    try:
        updated = write_metadata(session_dir, title=new_title)
        _update_transcript_title(session_dir, new_title)
    except OSError as exc:
        app.logger.warning("Could not rename session %s: %s", session_id, exc)
        return jsonify(error="Không thể cập nhật file JSON của phiên ghi âm."), 500

    return jsonify(updated), 200


@app.delete("/api/sessions/<session_id>")
def delete_session(session_id: str):
    """Xóa toàn bộ thư mục phiên ghi âm (file audio và các file JSON liên quan)."""
    session_dir = session_directory(session_id)
    if session_dir is None:
        return jsonify(error="Không tìm thấy phiên ghi âm."), 404

    service = app.config.get("RECORDING_SERVICE")
    try:
        if service is not None:
            service.delete_session(session_dir)
        else:
            metadata = read_metadata(session_dir)
            if metadata.get("status") in {"recording", "processing"}:
                return jsonify(error="Không thể xóa phiên đang ghi âm hoặc đang xử lý."), 409
            shutil.rmtree(session_dir)
    except RecordingConflict as exc:
        return jsonify(error=str(exc)), 409
    except OSError as exc:
        app.logger.warning("Could not delete session %s: %s", session_id, exc)
        return jsonify(error="Không thể xóa thư mục phiên ghi âm. Hãy thử lại."), 500

    return jsonify(deleted=True, session_id=session_id), 200


if __name__ == "__main__":
    # app.run(host="0.0.0.0", port=5000, debug=True)
    app.run(host="0.0.0.0", port=5000, debug=False)
