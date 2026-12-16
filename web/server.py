import json
from pathlib import Path
from flask import Flask, jsonify, render_template, send_from_directory, abort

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


@app.route("/api/sessions")
def list_sessions():
    """Trả về danh sách các cuộc họp có trong data/sessions/."""
    if not SESSIONS_DIR.exists():
        return jsonify([])

    sessions = []
    for session_dir in sorted(SESSIONS_DIR.iterdir(), reverse=True):
        if not session_dir.is_dir():
            continue
        meta_file = session_dir / "metadata.json"
        if meta_file.exists():
            with open(meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
        else:
            meta = {"session_id": session_dir.name, "title": session_dir.name}
        sessions.append(meta)

    return jsonify(sessions)


@app.route("/api/sessions/<session_id>/transcript")
def get_transcript(session_id: str):
    """Trả về nội dung transcript.json của một phiên họp."""
    transcript_file = SESSIONS_DIR / session_id / "transcript.json"
    if not transcript_file.exists():
        abort(404, description="Không tìm thấy file transcript.json")

    with open(transcript_file, "r", encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.route("/api/sessions/<session_id>/audio")
def get_audio(session_id: str):
    """Cung cấp file âm thanh để trình duyệt phát và hỗ trợ tua (Range requests)."""
    session_dir = SESSIONS_DIR / session_id
    for filename in ["recording.m4a", "processed.wav"]:
        if (session_dir / filename).exists():
            return send_from_directory(session_dir, filename, conditional=True)
    abort(404, description="Không tìm thấy file âm thanh")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)