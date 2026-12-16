import json
import wave
from pathlib import Path
import numpy as np
from scipy.fftpack import dct
from sklearn.cluster import AgglomerativeClustering


def read_wav_mono_16k(wav_path: str):
    """Đọc file WAV 16kHz mono (chuẩn hóa về float32 trong khoảng [-1, 1])."""
    with wave.open(wav_path, "rb") as wf:
        sample_rate = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())

    if sampwidth != 2:
        raise ValueError("Chỉ hỗ trợ WAV 16-bit PCM.")

    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if n_channels > 1:
        audio = audio.reshape(-1, n_channels).mean(axis=1)
    return audio, sample_rate


def detect_speech_segments(audio: np.ndarray, sr: int, frame_ms: int = 30, min_speech_ms: int = 300, max_silence_ms: int = 400):
    """Phát hiện các khoảng thời gian có tiếng nói (VAD) dựa trên năng lượng RMS."""
    frame_len = int(sr * frame_ms / 1000)
    num_frames = len(audio) // frame_len
    if num_frames == 0:
        return []

    frames = audio[: num_frames * frame_len].reshape(num_frames, frame_len)
    rms = np.sqrt(np.mean(frames**2, axis=1))

    # Ngưỡng động dựa trên mức nhiễu nền
    noise_floor = np.percentile(rms, 20)
    threshold = max(noise_floor * 2.5, 0.01)
    is_speech = rms > threshold

    raw_segments = []
    in_seg = False
    seg_start = 0

    for i, active in enumerate(is_speech):
        t_ms = i * frame_ms
        if active and not in_seg:
            in_seg = True
            seg_start = t_ms
        elif not active and in_seg:
            in_seg = False
            raw_segments.append([seg_start, t_ms])

    if in_seg:
        raw_segments.append([seg_start, num_frames * frame_ms])

    # Gộp các đoạn nghỉ ngắn (< max_silence_ms) và lọc đoạn nhiễu quá ngắn (< min_speech_ms)
    merged = []
    for seg in raw_segments:
        if not merged:
            merged.append(seg)
        elif seg[0] - merged[-1][1] <= max_silence_ms:
            merged[-1][1] = seg[1]
        else:
            merged.append(seg)

    return [s for s in merged if (s[1] - s[0]) >= min_speech_ms]


def extract_mfcc_embedding(segment_audio: np.ndarray, sr: int, n_mfcc: int = 13) -> np.ndarray:
    """Trích xuất vector đặc trưng MFCC trung bình cho một đoạn tiếng nói."""
    if len(segment_audio) < 400:
        return np.zeros(n_mfcc * 2)

    # Pre-emphasis
    emphasized = np.append(segment_audio[0], segment_audio[1:] - 0.97 * segment_audio[:-1])
    frame_size = int(0.025 * sr)
    hop_size = int(0.010 * sr)

    frames = []
    for start in range(0, len(emphasized) - frame_size, hop_size):
        frame = emphasized[start : start + frame_size] * np.hamming(frame_size)
        mag = np.abs(np.fft.rfft(frame, n=512))
        pow_spec = (1.0 / 512) * (mag**2)
        log_spec = np.log(pow_spec + 1e-10)
        mfcc = dct(log_spec, type=2, norm="ortho")[:n_mfcc]
        frames.append(mfcc)

    if not frames:
        return np.zeros(n_mfcc * 2)

    frames = np.array(frames)
    # Kết hợp giá trị trung bình và độ lệch chuẩn của MFCC làm đặc trưng giọng nói
    return np.concatenate([np.mean(frames, axis=0), np.std(frames, axis=0)])


def run_diarization(wav_path: str, output_json_path: str, session_id: str, num_speakers: int = 2):
    """Chạy toàn bộ pipeline phân đoạn người nói và xuất file speakers.json."""
    audio, sr = read_wav_mono_16k(wav_path)
    segments = detect_speech_segments(audio, sr)

    if not segments:
        result = {"session_id": session_id, "num_speakers": 0, "segments": []}
    else:
        embeddings = []
        for start_ms, end_ms in segments:
            s_idx = int(start_ms * sr / 1000)
            e_idx = int(end_ms * sr / 1000)
            embeddings.append(extract_mfcc_embedding(audio[s_idx:e_idx], sr))

        X = np.array(embeddings)
        actual_clusters = min(num_speakers, len(segments))

        if actual_clusters <= 1:
            labels = [0] * len(segments)
        else:
            clustering = AgglomerativeClustering(n_clusters=actual_clusters, metric="cosine", linkage="average")
            labels = clustering.fit_predict(X)

        speaker_segments = []
        for (start_ms, end_ms), label in zip(segments, labels):
            spk_name = f"SPEAKER_{int(label):02d}"
            # Gộp nếu 2 đoạn liên tiếp cùng một người nói
            if speaker_segments and speaker_segments[-1]["speaker"] == spk_name:
                speaker_segments[-1]["end_ms"] = int(end_ms)
            else:
                speaker_segments.append({
                    "speaker": spk_name,
                    "start_ms": int(start_ms),
                    "end_ms": int(end_ms),
                })

        result = {
            "session_id": session_id,
            "num_speakers": actual_clusters,
            "segments": speaker_segments,
        }

    Path(output_json_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return result


if __name__ == "__main__":
    # Chạy thử nghiệm độc lập với dữ liệu mẫu
    run_diarization(
        wav_path="data/sessions/session_001/processed.wav",
        output_json_path="data/sessions/session_001/speakers.json",
        session_id="session_001",
        num_speakers=2,
    )