# File này tự sinh ra audio để test phần phân tách và giao diện thôi nhé, sau này có thể xóa đi không ảnh hưởng
import json
import sys
import wave
from pathlib import Path
import numpy as np

# Thêm thư mục gốc dự án vào sys.path để import module diarization
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from diarization.speaker_diarization import run_diarization
from diarization.transcript_merge import merge_transcript


def create_mock_session(session_id: str = "session_test"):
    """Tạo dữ liệu giả lập (processed.wav, metadata.json, words.json) trên Windows."""
    session_dir = ROOT_DIR / "data" / "sessions" / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    sr = 16000
    duration_sec = 8.0
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    audio = np.zeros_like(t, dtype=np.float32)

    # Giả lập 2 người nói với tần số cơ bản và âm sắc khác nhau:
    # Người 1 (0.5s - 3.0s & 5.8s - 7.5s): Tần số cơ bản 160 Hz + hài bậc 2
    spk1_mask = ((t >= 0.5) & (t <= 3.0)) | ((t >= 5.8) & (t <= 7.5))
    audio[spk1_mask] = 0.4 * np.sin(2 * np.pi * 160 * t[spk1_mask]) + 0.2 * np.sin(2 * np.pi * 320 * t[spk1_mask])

    # Người 2 (3.5s - 5.3s): Tần số cơ bản 350 Hz + hài bậc 3
    spk2_mask = (t >= 3.5) & (t <= 5.3)
    audio[spk2_mask] = 0.4 * np.sin(2 * np.pi * 350 * t[spk2_mask]) + 0.25 * np.sin(2 * np.pi * 1050 * t[spk2_mask])

    # Thêm nhiễu nền rất nhỏ để mô phỏng môi trường phòng họp
    rng = np.random.default_rng(42)
    audio += rng.normal(0, 0.002, size=audio.shape).astype(np.float32)
    audio = np.clip(audio, -1.0, 1.0)

    # 1. Lưu file processed.wav (16kHz, mono, 16-bit PCM)
    wav_path = session_dir / "processed.wav"
    pcm_data = (audio * 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_data.tobytes())

    # 2. Lưu metadata.json (giả lập đầu ra của Khoa)
    meta_data = {
        "session_id": session_id,
        "title": "Họp thử nghiệm Offline (Mock Data)",
        "created_at": "2026-12-16 21:00",
        "duration_ms": int(duration_sec * 1000),
        "sample_rate": sr,
        "channels": 1,
        "processed_wav": "processed.wav",
    }
    with open(session_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta_data, f, ensure_ascii=False, indent=2)

    # 3. Lưu words.json (giả lập đầu ra của Khang khớp mốc thời gian trên)
    mock_words = [
        {"word_id": 0, "text": "Xin", "start_ms": 550, "end_ms": 900},
        {"word_id": 1, "text": "chào", "start_ms": 950, "end_ms": 1350},
        {"word_id": 2, "text": "mọi", "start_ms": 1450, "end_ms": 1850},
        {"word_id": 3, "text": "người", "start_ms": 1900, "end_ms": 2350},
        {"word_id": 4, "text": "nhé.", "start_ms": 2400, "end_ms": 2900},

        {"word_id": 5, "text": "Chào", "start_ms": 3550, "end_ms": 3950},
        {"word_id": 6, "text": "bạn,", "start_ms": 4000, "end_ms": 4400},
        {"word_id": 7, "text": "bắt", "start_ms": 4450, "end_ms": 4800},
        {"word_id": 8, "text": "đầu", "start_ms": 4850, "end_ms": 5100},
        {"word_id": 9, "text": "thôi.", "start_ms": 5120, "end_ms": 5280},

        {"word_id": 10, "text": "Ok", "start_ms": 5850, "end_ms": 6250},
        {"word_id": 11, "text": "tiến", "start_ms": 6350, "end_ms": 6850},
        {"word_id": 12, "text": "hành", "start_ms": 6900, "end_ms": 7450},
    ]
    words_path = session_dir / "words.json"
    with open(words_path, "w", encoding="utf-8") as f:
        json.dump({"session_id": session_id, "language": "vi", "words": mock_words}, f, ensure_ascii=False, indent=2)

    return session_dir, wav_path, words_path


def test_full_pipeline():
    session_dir, wav_path, words_path = create_mock_session("session_test")
    speakers_path = session_dir / "speakers.json"
    transcript_path = session_dir / "transcript.json"

    # Chạy bước 1: Phân đoạn người nói
    spk_res = run_diarization(str(wav_path), str(speakers_path), "session_test", num_speakers=2)
    assert len(spk_res["segments"]) >= 2, "Lỗi: Không tách được các đoạn người nói!"

    # Chạy bước 2: Ghép nhãn người nói vào từ
    trans_res = merge_transcript(str(words_path), str(speakers_path), str(transcript_path))
    assert len(trans_res["utterances"]) == 3, f"Kỳ vọng 3 lượt nói nhưng ra {len(trans_res['utterances'])}"

    # Kiểm tra người nói lượt 1 và lượt 3 phải giống nhau, khác lượt 2
    u0, u1, u2 = trans_res["utterances"]
    assert u0["speaker"] == u2["speaker"], "Lỗi: Người nói 1 ở đầu và cuối bị gán khác nhãn!"
    assert u0["speaker"] != u1["speaker"], "Lỗi: Không phân biệt được Người nói 1 và Người nói 2!"

    print("=== KIỂM THỬ THÀNH CÔNG 100% ===")
    for u in trans_res["utterances"]:
        print(f"[{u['start_ms']}ms - {u['end_ms']}ms] {u['speaker']}: {u['text']}")


if __name__ == "__main__":
    test_full_pipeline()