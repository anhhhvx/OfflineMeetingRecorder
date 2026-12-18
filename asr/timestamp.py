import json
from pathlib import Path


def normalize_and_validate_words(raw_words: list) -> list:
    """
    Chuẩn hóa danh sách từ về định dạng chuẩn của nhóm:
    - text: chuỗi đã xóa khoảng trắng thừa
    - start_ms, end_ms: số nguyên mili-giây, không âm, end_ms >= start_ms
    - Đảm bảo thứ tự thời gian tăng dần
    """
    cleaned = []
    prev_end = 0

    for item in raw_words:
        text = str(item.get("text", "")).strip()
        if not text:
            continue

        # Chuyển sang mili-giây nguyên
        if "start_ms" in item:
            start_ms = int(round(item["start_ms"]))
            end_ms = int(round(item["end_ms"]))
        else:
            start_ms = int(round(float(item.get("start", 0.0)) * 1000))
            end_ms = int(round(float(item.get("end", 0.0)) * 1000))

        # Sửa lỗi biên nếu timestamp bị âm hoặc chồng lấp ngược
        start_ms = max(0, start_ms)
        if start_ms < prev_end:
            start_ms = prev_end
        if end_ms < start_ms:
            end_ms = start_ms + 50  # Gán thời lượng tối thiểu 50ms

        cleaned.append({
            "word_id": len(cleaned),
            "text": text,
            "start_ms": start_ms,
            "end_ms": end_ms,
            "confidence": round(float(item.get("confidence", 1.0)), 3),
        })
        prev_end = end_ms

    return cleaned


def save_words_json(words: list, output_path: str, session_id: str, language: str = "vi"):
    """Lưu kết quả từ kèm timestamp ra file words.json."""
    normalized = normalize_and_validate_words(words)
    payload = {
        "session_id": session_id,
        "language": language,
        "words": normalized,
    }
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload