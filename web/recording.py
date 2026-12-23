"""Own the one active recording or processing job in the web server."""
import logging
import shutil
from datetime import datetime, timezone
from threading import Lock, Thread
from uuid import uuid4

from pipeline import process_session, read_metadata, write_metadata
from recorder.audio_capture import Recorder

LOGGER = logging.getLogger(__name__)


class RecordingConflict(Exception):
    """The request does not match the current recorder state."""


class RecordingService:
    def __init__(self, sessions_dir, recorder_settings, transcriber, num_speakers):
        self.sessions_dir = sessions_dir
        self.recorder_settings = recorder_settings
        self.transcriber = transcriber
        self.num_speakers = num_speakers
        self.lock = Lock()
        self.session_dir = None
        self.recorder = None
        self.worker = None

        for session_dir in sorted(sessions_dir.iterdir(), reverse=True):
            if not session_dir.is_dir() or session_dir.is_symlink():
                continue
            status = read_metadata(session_dir).get("status")
            if status in {"recording", "processing"}:
                write_metadata(session_dir, status="error", error="Dịch vụ đã dừng trước khi phiên hoàn tất.")
            if status and self.session_dir is None:
                self.session_dir = session_dir

    def current(self):
        with self.lock:
            if self.recorder is not None and self.recorder.process.poll() is not None:
                try:
                    self.recorder.stop()
                    error = "FFmpeg đã kết thúc trước khi bấm Dừng ghi. Có thể thử xử lý lại bản ghi."
                except RuntimeError:
                    error = "FFmpeg dừng trong khi ghi. Kiểm tra thiết bị và capture.log."
                self.recorder = None
                write_metadata(self.session_dir, status="error", error=error)
            return read_metadata(self.session_dir) if self.session_dir else None

    def start(self):
        with self.lock:
            if self.recorder is not None or self.worker is not None:
                raise RecordingConflict("Một phiên khác đang được ghi hoặc xử lý.")
            self.transcriber.check_available()
            for executable in ("ffmpeg", "ffprobe"):
                if shutil.which(executable) is None:
                    raise RuntimeError(f"Không tìm thấy {executable} trong PATH.")

            now = datetime.now(timezone.utc)
            session_dir = self.sessions_dir / f"{now:%Y%m%d_%H%M%S}_{uuid4().hex[:8]}"
            recorder = Recorder(output=session_dir / "recording.m4a", **self.recorder_settings)
            session_dir.mkdir()
            self.session_dir = session_dir
            metadata = write_metadata(
                session_dir, status="recording", started_at=now.isoformat(),
                created_at=now.astimezone().strftime("%Y-%m-%d %H:%M:%S"),
                title=f"Cuộc họp {now.astimezone():%Y-%m-%d %H:%M:%S}",
            )
            try:
                recorder.start()
            except Exception as exc:
                write_metadata(session_dir, status="error", error=str(exc))
                raise
            self.recorder = recorder
            return metadata

    def stop(self, session_id):
        with self.lock:
            if self.session_dir is None or self.session_dir.name != session_id:
                raise RecordingConflict("Phiên này không phải phiên đang ghi.")
            if self.recorder is None:
                return read_metadata(self.session_dir)

            session_dir, recorder = self.session_dir, self.recorder
            metadata = write_metadata(session_dir, status="processing", stage="finalizing")
            worker = Thread(target=self.finish, args=(session_dir, recorder), name="meeting-processing")
            try:
                worker.start()
            except RuntimeError:
                write_metadata(session_dir, status="recording", stage=None)
                raise
            self.worker = worker
            self.recorder = None
            return metadata

    def finish(self, session_dir, recorder):
        try:
            capture = recorder.stop()
            write_metadata(session_dir, capture=capture)
            process_session(session_dir, self.transcriber, self.num_speakers)
        except Exception as exc:
            LOGGER.exception("Meeting %s failed", session_dir.name)
            if read_metadata(session_dir).get("status") != "error":
                write_metadata(session_dir, status="error", error=str(exc))
        finally:
            with self.lock:
                self.worker = None

    def is_session_active(self, session_dir):
        with self.lock:
            return (
                (self.recorder is not None or self.worker is not None)
                and self.session_dir == session_dir
            )

    def delete_session(self, session_dir):
        with self.lock:
            if (self.recorder is not None or self.worker is not None) and self.session_dir == session_dir:
                raise RecordingConflict("Không thể xóa phiên đang ghi âm hoặc đang xử lý.")
            shutil.rmtree(session_dir)
            if self.session_dir == session_dir:
                self.session_dir = None

    def close(self):
        with self.lock:
            worker = self.worker
            if self.recorder is not None:
                try:
                    self.recorder.stop()
                    error = "Dịch vụ đã dừng. Bản ghi đã lưu và có thể xử lý lại."
                except Exception as exc:
                    LOGGER.exception("Could not finalize the recording during shutdown")
                    error = str(exc)
                write_metadata(self.session_dir, status="error", error=error)
                self.recorder = None
        if worker is not None:
            worker.join()
