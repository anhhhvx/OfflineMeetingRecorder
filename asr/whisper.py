"""Run whisper-cli against a local multilingual model."""
import json
import math
import shutil
import subprocess
import time
import wave
from pathlib import Path

from asr.timestamp import save_words_json


class WhisperCppTranscriber:
    def __init__(self, executable: str, model: Path, language: str, threads: int):
        self.executable = executable
        self.model = model
        self.language = language
        self.threads = int(threads)

    def check_available(self):
        if shutil.which(self.executable) is None:
            raise RuntimeError("Không tìm thấy whisper-cli. Kiểm tra cấu hình asr.executable.")
        if not self.model.is_file():
            raise RuntimeError(f"Không tìm thấy model Whisper.cpp: {self.model.name}")

    def transcribe(self, wav_path: Path, output_path: Path, session_id: str):
        self.check_available()
        with wave.open(str(wav_path), "rb") as audio:
            duration_sec = audio.getnframes() / audio.getframerate()
        duration_ms = round(duration_sec * 1000)
        output_base = output_path.with_name("whisper")
        whisper_json = output_base.with_suffix(".json")
        whisper_json.unlink(missing_ok=True)
        command = [
            self.executable, "-m", str(self.model), "-f", str(wav_path),
            "-l", self.language, "-t", str(self.threads), "-ng",
            "-ml", "1", "-sow", "-ojf", "-of", str(output_base),
        ]
        started = time.perf_counter()
        with output_path.with_name("whisper.log").open("wb") as log:
            result = subprocess.run(command, stdout=log, stderr=log)
        elapsed = time.perf_counter() - started
        if result.returncode != 0 or not whisper_json.is_file():
            raise RuntimeError("Whisper.cpp xử lý thất bại. Xem whisper.log trong thư mục phiên.")

        with whisper_json.open(encoding="utf-8") as source:
            transcription = json.load(source)["transcription"]

        words = []
        previous_end = 0
        for segment in transcription:
            text = segment["text"].strip()
            if not text:
                continue
            if len(text.split()) != 1:
                raise ValueError("Whisper.cpp trả về đoạn có nhiều từ. Kiểm tra phiên bản whisper-cli.")

            offsets = segment["offsets"]
            start_ms = min(duration_ms, max(previous_end, offsets["from"]))
            end_ms = min(duration_ms, max(start_ms, offsets["to"]))
            tokens = [
                token for token in segment["tokens"]
                if token["text"].strip() and not token["text"].startswith("[_")
            ]
            probabilities = [token["p"] for token in tokens]
            word = {"text": text, "start_ms": start_ms, "end_ms": end_ms}
            if probabilities and all(math.isfinite(p) for p in probabilities):
                word["confidence"] = sum(probabilities) / len(probabilities)
            words.append(word)
            previous_end = end_ms

        save_words_json(words, str(output_path), session_id, self.language)
        return {
            "engine": "whisper.cpp",
            "model": self.model.name,
            "language": self.language,
            "threads": self.threads,
            "audio_duration_sec": round(duration_sec, 3),
            "processing_time_sec": round(elapsed, 3),
            "rtf": round(elapsed / duration_sec, 3) if duration_sec else None,
        }
