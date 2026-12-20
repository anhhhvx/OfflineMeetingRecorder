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
