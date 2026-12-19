"""Start and stop FFmpeg recording on Pi/Linux or Windows."""
import platform
import subprocess
from pathlib import Path

DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "sessions" / "recording.m4a"


def list_devices(backend=None):
    backend = backend or ("dshow" if platform.system() == "Windows" else "alsa")
    if backend == "dshow":
        command = ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"]
    elif backend == "pulse":
        command = ["pactl", "list", "short", "sources"]
    else:
        command = ["arecord", "-l"]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    return result.stdout + result.stderr


class Recorder:
    # ham init giup chuan bi ttin thu am
    def __init__(self, output=None, device="default", channels=1, sample_rate=48000,
                 bitrate_per_channel=96000, backend=None):
        self.requested_output = DEFAULT_OUTPUT if output is None else Path(output)
        self.output = self.requested_output
        self.device = device
        self.channels = int(channels)
        self.sample_rate = int(sample_rate)
        self.bitrate = int(bitrate_per_channel) * self.channels
        self.backend = backend or ("dshow" if platform.system() == "Windows" else "alsa")
        self.log_path = self.output.with_name("capture.log")
        self.process = None
        if min(self.channels, self.sample_rate, self.bitrate) <= 0:
            raise ValueError("Invalid recording settings")

    def start(self):
        # Thuan bao loi
        if self.process is not None:
            raise RuntimeError("Recorder already started")
        
        if not self.requested_output.parent.is_dir():
            raise FileNotFoundError(self.requested_output.parent)
        self.output = self.requested_output
        # Danh so ten file neu bi trung
        number = 1
        while self.output.exists():
            self.output = self.requested_output.with_name(
                f"{self.requested_output.stem} ({number}){self.requested_output.suffix}"
            )
            number += 1

        device = self.device # lay dia chi micro khai bao trong ham _init_
        # Khai bao dia chi nhan microphone cho FFmpeg
        # nếu nhận dshow -> window, trả
        if self.backend == "dshow" and not device.startswith("audio="):
            device = "audio=" + device
        # tuong duong cau lenh terminal:  ffmpeg -hide_banner -n -f alsa, luc nay chi tao lenh, chua chay
        command = ["ffmpeg", "-hide_banner", "-n", "-f", self.backend]
        # thêm sample rate và channel, truyền cho FFpmeg
        # command += ["-sample_rate", str(self.sample_rate), "-channels", str(self.channels)]
        channel_args = ["-channels", str(self.channels)]
        if self.backend == "alsa":
            help_text = subprocess.run(
                ["ffmpeg", "-hide_banner", "-h", "demuxer=alsa"],
                capture_output=True, text=True, errors="replace", check=True,
            ).stdout
            if "-ch_layout" in help_text:
                channel_args = ["-ch_layout", f"{self.channels}c"]
        command += ["-sample_rate", str(self.sample_rate), *channel_args]
        # chọn thiết bị + mã hóa AAC
        # -i hw:3,0	                Chọn thiết bị microphone.
        # -map 0:a:0	            Chọn luồng âm thanh đầu tiên của đầu vào đầu tiên.
        # -c:a aac	                Sử dụng bộ mã hóa AAC.
        # -b:a 96000	            Bitrate mục tiêu 96000 bit/s.
        # -movflags +faststart	    Đưa thông tin quản lý container M4A về đầu file để thuận tiện phát lại sau khi ghi hoàn tất.
        command += ["-i", device, "-map", "0:a:0", "-c:a", "aac",
                    "-b:a", str(self.bitrate), "-movflags", "+faststart"]
        # Phương thức subprocess.Popen() yêu cầu hệ điều hành khởi chạy FFmpeg dưới dạng một tiến trình con của chương trình Python.
        # giúp cho 
        with self.log_path.open("wb") as log:
            self.process = subprocess.Popen(command + [str(self.output)],
                                            stdin=subprocess.PIPE, stdout=log, stderr=log)

    def stop(self):
        if self.process is None:
            raise RuntimeError("Recorder not started")
        process = self.process
        try:
            if process.poll() is None:
                try:
                    process.stdin.write(b"q\n")
                    process.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
            code = process.wait(timeout=15)

            # Xử lý nếu FFmpeg bị treo -> buộc kết thúc
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise RuntimeError(f"Recording timed out; see {self.log_path}")
        finally:
            self.process = None
            process.stdin.close()
        if code != 0 or not self.output.is_file():
            raise RuntimeError(f"Recording failed; see {self.log_path}")

        # trả về thông tin phiên thu
        return {"backend": self.backend, 
                "device": self.device,
                "expected_channels": self.channels,
                "expected_sample_rate": self.sample_rate}
