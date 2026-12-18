#Kiểm thử độc lập module ASR
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from asr.timestamp import normalize_and_validate_words
from evaluation.evaluate_asr import calculate_wer


def test_timestamp_normalization():
    raw = [
        {"text": " Xin ", "start": 0.5, "end": 0.9, "confidence": 0.95},
        {"text": "chào", "start": 0.85, "end": 1.2, "confidence": 0.98},  # Cố tình lệch lùi 50ms
        {"text": "   ", "start": 1.3, "end": 1.4},                       # Chuỗi rỗng cần lọc
    ]
    res = normalize_and_validate_words(raw)
    assert len(res) == 2
    assert res[0]["text"] == "Xin"
    assert res[0]["start_ms"] == 500
    assert res[1]["start_ms"] >= res[0]["end_ms"], "Timestamp bị chồng lấp!"
    print("[PASS] test_timestamp_normalization")


def test_wer_calculation():
    assert calculate_wer("xin chào mọi người", "xin chào mọi người") == 0.0
    assert calculate_wer("xin chào mọi người", "xin chào các bạn") == 0.5
    print("[PASS] test_wer_calculation")


if __name__ == "__main__":
    test_timestamp_normalization()
    test_wer_calculation()