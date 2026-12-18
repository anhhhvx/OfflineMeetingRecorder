import json


def calculate_wer(reference_text: str, hypothesis_text: str) -> float:
    """Tính tỷ lệ lỗi từ (WER = (S + D + I) / N)."""
    ref = reference_text.lower().strip().split()
    hyp = hypothesis_text.lower().strip().split()

    if not ref:
        return 0.0 if not hyp else 1.0

    # Quy hoạch động tính khoảng cách Levenshtein ở mức từ
    dp = [[0] * (len(hyp) + 1) for _ in range(len(ref) + 1)]
    for i in range(len(ref) + 1):
        dp[i][0] = i
    for j in range(len(hyp) + 1):
        dp[0][j] = j

    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,       # Xóa (Deletion)
                dp[i][j - 1] + 1,       # Chèn (Insertion)
                dp[i - 1][j - 1] + cost # Thay thế (Substitution)
            )

    return round(dp[len(ref)][len(hyp)] / len(ref), 4)


def evaluate_words_json(words_json_path: str, reference_txt_path: str):
    """Đọc words.json và file văn bản chuẩn để tính WER."""
    with open(words_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    hyp_text = " ".join(w["text"] for w in data.get("words", []))

    with open(reference_txt_path, "r", encoding="utf-8") as f:
        ref_text = f.read()

    wer = calculate_wer(ref_text, hyp_text)
    print(f"Văn bản chuẩn : {ref_text.strip()}")
    print(f"ASR nhận dạng : {hyp_text.strip()}")
    print(f"WER           : {wer * 100:.2f}%")
    return wer


if __name__ == "__main__":
    evaluate_words_json(
        words_json_path="data/sessions/session_001/words.json",
        reference_txt_path="evaluation/references/sample_01.txt",
    )