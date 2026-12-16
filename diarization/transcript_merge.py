import json
from pathlib import Path


def find_best_speaker(word_start: int, word_end: int, speaker_segments: list) -> str:
    """Tìm người nói có khoảng thời gian trùng khớp nhiều nhất với từ hiện tại."""
    best_speaker = "SPEAKER_00"
    max_overlap = 0

    for seg in speaker_segments:
        overlap_start = max(word_start, seg["start_ms"])
        overlap_end = min(word_end, seg["end_ms"])
        overlap = max(0, overlap_end - overlap_start)

        if overlap > max_overlap:
            max_overlap = overlap
            best_speaker = seg["speaker"]

    # Nếu từ rơi vào khoảng lặng nhỏ giữa 2 segment, lấy segment gần nhất theo tâm từ
    if max_overlap == 0 and speaker_segments:
        word_mid = (word_start + word_end) / 2
        closest_seg = min(
            speaker_segments,
            key=lambda s: abs(((s["start_ms"] + s["end_ms"]) / 2) - word_mid),
        )
        best_speaker = closest_seg["speaker"]

    return best_speaker


def merge_transcript(words_path: str, speakers_path: str, output_path: str):
    """Ghép words.json và speakers.json thành transcript.json hoàn chỉnh."""
    with open(words_path, "r", encoding="utf-8") as f:
        words_data = json.load(f)

    with open(speakers_path, "r", encoding="utf-8") as f:
        speakers_data = json.load(f)

    session_id = words_data.get("session_id", "unknown_session")
    words = words_data.get("words", [])
    segments = speakers_data.get("segments", [])

    utterances = []
    unique_speakers = set()

    for w in words:
        spk = find_best_speaker(w["start_ms"], w["end_ms"], segments)
        unique_speakers.add(spk)

        word_item = {
            "text": w["text"],
            "start_ms": int(w["start_ms"]),
            "end_ms": int(w["end_ms"]),
        }

        # Gom các từ liên tiếp của cùng một người nói (nếu không ngắt quãng quá 2 giây)
        if (
            utterances
            and utterances[-1]["speaker"] == spk
            and (word_item["start_ms"] - utterances[-1]["end_ms"] <= 2000)
        ):
            utterances[-1]["words"].append(word_item)
            utterances[-1]["end_ms"] = word_item["end_ms"]
            utterances[-1]["text"] += " " + word_item["text"]
        else:
            utterances.append({
                "id": len(utterances),
                "speaker": spk,
                "start_ms": word_item["start_ms"],
                "end_ms": word_item["end_ms"],
                "text": word_item["text"],
                "words": [word_item],
            })

    # Tạo bản đồ tên hiển thị mặc định cho UI
    speakers_map = {
        spk: f"Người nói {idx + 1}"
        for idx, spk in enumerate(sorted(unique_speakers))
    }

    transcript_output = {
        "session_id": session_id,
        "speakers_map": speakers_map,
        "utterances": utterances,
    }

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(transcript_output, f, ensure_ascii=False, indent=2)

    return transcript_output


if __name__ == "__main__":
    merge_transcript(
        words_path="data/sessions/session_001/words.json",
        speakers_path="data/sessions/session_001/speakers.json",
        output_path="data/sessions/session_001/transcript.json",
    )