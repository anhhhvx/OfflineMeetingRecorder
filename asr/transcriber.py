import time
import wave
from pathlib import Path
from faster_whisper import WhisperModel

from asr.timestamp import save_words_json


def get_wav_duration_sec(wav_path: str) -> float:
    """Lấy thời lượng file WAV (giây) để tính hệ số RTF."""
    with wave.open(wav_path, "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate) if rate > 0 else 0.0


class OfflineTranscriber:
    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe_to_words_json(self, wav_path: str, output_json_path: str, session_id: str, language: str = "vi"):
        """Chạy ASR từ processed.wav và xuất file words.json kèm thông số RTF."""
        audio_dur = get_wav_duration_sec(wav_path)
        t0 = time.perf_counter()

        segments, _ = self.model.transcribe(
            wav_path,
            language=language,
            word_timestamps=True,
            vad_filter=True,
        )

        raw_words = []
        for seg in segments:
            if not seg.words:
                continue
            for w in seg.words:
                raw_words.append({
                    "text": w.word,
                    "start": w.start,
                    "end": w.end,
                    "confidence": w.probability,
                })

        elapsed = time.perf_counter() - t0
        rtf = (elapsed / audio_dur) if audio_dur > 0 else 0.0

        result = save_words_json(raw_words, output_json_path, session_id=session_id, language=language)
        return result, {
            "audio_duration_sec": round(audio_dur, 2),
            "processing_time_sec": round(elapsed, 2),
            "rtf": round(rtf, 3),
        }


if __name__ == "__main__":
    session_dir = Path("data/sessions/session_001")
    transcriber = OfflineTranscriber(model_size="base")
    _, stats = transcriber.transcribe_to_words_json(
        wav_path=str(session_dir / "processed.wav"),
        output_json_path=str(session_dir / "words.json"),
        session_id="session_001",
    )
    print(f"Hoàn tất ASR | Audio: {stats['audio_duration_sec']}s | Xử lý: {stats['processing_time_sec']}s | RTF: {stats['rtf']}")