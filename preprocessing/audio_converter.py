"""Convert audio to mono 16 kHz signed 16-bit PCM WAV."""
import subprocess
from pathlib import Path

# ham transcode chuyển source và output thành đối tượng path
def transcode(source, output, args):
    source, output = Path(source), Path(output)

    if source.resolve() == output.resolve():
        raise ValueError("Input and output must differ")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Tạo một file tạm có tên gần giống file đầu ra.
    temporary = output.with_name(output.stem + ".partial" + output.suffix)

    try:
        # chạy FFmpeg
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-y", "-i", str(source),
                        "-map", "0:a:0", *args, str(temporary)],
                        # kiểm tra trước khi đưa file vào vị trí real
                       check=True, capture_output=True)
        
        temporary.replace(output) # Đổi tên file tạm thành file đầu ra chính thức.
        
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(exc.stderr.decode(errors="replace")) from exc
    finally:
        temporary.unlink(missing_ok=True)
    return output


def convert_to_wav(source, output):
    return transcode(source, output, ["-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le"])
