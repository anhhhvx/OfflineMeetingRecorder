"""Read audio metadata with FFprobe."""
import json
import subprocess
from pathlib import Path

# probe_audio(path) đọc thông số file bằng FFprobe. 
# Hàm trả về codec, số kênh, tần số lấy mẫu, thời lượng, bitrate và kích thước file.
def probe_audio(path): # nhận path đến audio đã thu
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, errors="replace", check=True
    ) # chạy FFprobe -> metadata xong lưu vào result

    info = json.loads(result.stdout)
    if not info.get("streams"):
        raise ValueError("No audio stream")
    stream = info["streams"][0]
    duration = stream.get("duration")
    if duration in (None, "N/A"):
        duration = info.get("format", {}).get("duration")
    bitrate = stream.get("bit_rate")

    # kết quả tổng hợp
    return {
        "codec": stream["codec_name"],
        "channels": int(stream["channels"]),
        "sample_rate": int(stream["sample_rate"]),
        "duration_s": float(duration) if duration not in (None, "N/A") else None,
        "bitrate": int(bitrate) if bitrate not in (None, "N/A") else None,
        "size_bytes": Path(path).stat().st_size,
    }

# Tạm ẩn phần đo mức tín hiệu và kiểm tra cấu hình.
# import math
# import re
# # Hàm giải mã audio để đo RMS, Peak và đếm số mẫu
# def measure_audio(path, sample_rate):
#     # Decode the entire file. astats calculates the levels directly in FFmpeg.
#     result = subprocess.run(
#         ["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-xerror",
#          "-i", str(path), "-map", "0:a:0", "-af", "astats", "-f", "null", "-"],
#         capture_output=True, text=True, errors="replace", check=True
#     )
#     overall = result.stderr.rsplit("Overall", 1)[-1]
#     rms = re.search(r"RMS level dB:\s*(\S+)", overall)
#     peak = re.search(r"Peak level dB:\s*(\S+)", overall)
#     count = re.search(r"Number of samples:\s*(\S+)", overall)
#     if not (rms and peak and count):
#         raise ValueError("Cannot read audio statistics from FFmpeg")
#     frames = int(float(count.group(1)))
#     if frames <= 0:
#         raise ValueError("No decoded audio samples")
#     rms_db, peak_db = float(rms.group(1)), float(peak.group(1))
#     return {
#         "decoded_duration_s": round(frames / sample_rate, 6),
#         "sample_frames": frames,
#         "rms_dbfs": rms_db if math.isfinite(rms_db) else None,
#         "peak_dbfs": peak_db if math.isfinite(peak_db) else None,
#     }
#
#
# def validate_audio(path, expected_codec="aac", expected_channels=None,
#                    expected_sample_rate=None, *, expect_speech=False):
#     report = {"path": str(path), "status": "FAIL", "errors": [], "warnings": []}
#     try:
#         report.update(probe_audio(path))
#         report.update(measure_audio(path, report["sample_rate"]))
#     except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
#         detail = getattr(exc, "stderr", None)
#         report["errors"].append(detail.strip() if detail else str(exc))
#         return report
#
#     for key, expected in (("codec", expected_codec), ("channels", expected_channels),
#                           ("sample_rate", expected_sample_rate)):
#         if expected is not None and report[key] != expected:
#             report["errors"].append(f"{key}: expected {expected}, got {report[key]}")
#     rms = report["rms_dbfs"]
#     if rms is None and expect_speech:
#         report["errors"].append("No signal in expected speech recording")
#     elif rms is None or rms < -40:
#         report["warnings"].append("Low signal level")
#     peak = report["peak_dbfs"]
#     if peak is not None and peak >= -0.1:
#         report["warnings"].append("Peak near full scale; listen for clipping")
#     report["status"] = "FAIL" if report["errors"] else ("WARN" if report["warnings"] else "PASS")
#     return report
#
