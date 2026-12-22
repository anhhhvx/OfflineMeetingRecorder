# Offline Meeting Recorder

Ghi âm cuộc họp và tạo transcript có thể tìm kiếm, có mốc thời gian, xử lý cục bộ. Trong cách triển khai chính, microphone USB cắm vào Raspberry Pi. Người dùng trên Windows hoặc Ubuntu mở web để ghi, tìm nội dung và nghe lại bằng loa của máy mình.

## Cách hoạt động

```text
Mic USB → FFmpeg thu AAC/M4A → Dừng ghi → WAV mono PCM 16-bit, 16 kHz
  → Whisper.cpp tạo chữ và mốc từng từ → Phân đoạn người nói → Ghép transcript
  → Flask phục vụ danh sách phiên, transcript và bản ghi cho trình duyệt
```

- Tìm từ khóa trong phiên đang mở. Bấm vào một từ hoặc mốc của lượt nói để tua bản ghi.
- Pi chạy một phiên ghi hoặc xử lý tại một thời điểm. Sau khi bấm **Dừng ghi**, giao diện hiển thị tiến độ từng bước.
- Tải phần mềm và model cần Internet ở lần cài đầu. Sau đó thu, nhận dạng, lưu và phát lại có thể chạy qua mạng nội bộ khi Internet đã ngắt.
- Whisper.cpp cung cấp mốc thực nghiệm theo từng từ. Kiểm tra độ chính xác bằng cách nghe lại. `diarization.num_speakers` là số người nói dự kiến, được đặt trong cấu hình. [Tài liệu Whisper.cpp về timestamp](https://github.com/ggml-org/whisper.cpp/tree/v1.9.1#word-level-timestamp-experimental)

## Yêu cầu

| Máy | Cần chuẩn bị |
| --- | --- |
| Raspberry Pi 4, 4GB RAM | Raspberry Pi OS 64-bit được khuyến nghị, Python 3.10 trở lên, mic USB, FFmpeg/FFprobe, ALSA, `whisper-cli` và model cục bộ. |
| Windows / Ubuntu dùng để điều khiển | Trình duyệt, SSH client và kết nối mạng đến Pi. |
| Máy chạy ứng dụng trực tiếp | Python 3.10 trở lên, môi trường ảo riêng, FFmpeg/FFprobe, binary Whisper.cpp tương ứng hệ điều hành, model và mic trên máy đó. |

Model mặc định là `models/ggml-base-q5_1.bin`, bản multilingual có hỗ trợ tiếng Việt. Dùng chung file model giữa các hệ điều hành. Với mỗi máy chạy ứng dụng, tạo `.venv` và cài binary Whisper.cpp riêng.

## 1. Kết nối với Raspberry Pi lần đầu

### Chuẩn bị trên Pi

1. Cắm mic USB và cấp nguồn cho Pi. Cho Pi và máy tính vào cùng mạng Wi-Fi/LAN. Hai thiết bị cần liên lạc được với nhau qua cổng SSH `22`.
2. Nếu cài Pi không màn hình bằng thẻ mới, dùng Raspberry Pi Imager để chọn hệ điều hành, đặt hostname, tạo tài khoản, khai báo Wi-Fi và bật **SSH** trước khi ghi thẻ. Ghi thẻ bằng Imager sẽ xóa dữ liệu trên thẻ được chọn. [Raspberry Pi Imager](https://www.raspberrypi.com/documentation/computers/imager.html)
3. Nếu Pi đã truy cập được bằng **Raspberry Pi Connect → Screen sharing**, mở Terminal của Pi và chạy các lệnh bên dưới để bật SSH và xem thông tin kết nối.

   ```bash
   sudo systemctl enable --now ssh
   whoami
   hostname
   hostname -I
   ```

Ví dụ dưới đây dùng tài khoản `khoa` và hostname `RasberryKhoa`. Thay bằng thông tin của Pi nếu khác. Nếu hostname không phân giải, dùng IP Wi-Fi của Pi từ `hostname -I` hoặc danh sách thiết bị của router. Trong các lệnh tiếp theo, luôn dùng tài khoản và hostname hoặc IP đã kết nối SSH thành công. [Truy cập Raspberry Pi qua SSH](https://www.raspberrypi.com/documentation/computers/remote-access.html#ssh)

### Từ Windows

Mở **PowerShell** hoặc terminal PowerShell của VS Code và kiểm tra kết nối tới Pi.

```powershell
Get-Command ssh, scp
Test-NetConnection RasberryKhoa -Port 22
ssh khoa@RasberryKhoa
```

Nếu `ssh` chưa có, cài **OpenSSH Client** trong **Settings → Optional features**, rồi mở lại terminal. [Cài OpenSSH trên Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse)

### Từ Ubuntu

Mở **Terminal Ubuntu** và thử đăng nhập vào Pi.

```bash
ssh -V
ssh -o ConnectTimeout=5 khoa@RasberryKhoa.local
```

Nếu thiếu `ssh`, chạy `sudo apt update` rồi `sudo apt install -y openssh-client`. [Tài liệu OpenSSH của Ubuntu](https://documentation.ubuntu.com/server/how-to/security/openssh-server/)

Khi đăng nhập thành công, dấu nhắc chuyển sang dạng `khoa@RasberryKhoa:~ $`. Lệnh nhập ở đó chạy **trên Pi**. Gõ `exit` để trở lại terminal trên máy tính trước khi chạy các lệnh chép file bên dưới.

## 2. Chép mã nguồn lên Pi

Dùng các lệnh này nếu mã nguồn mới nhất còn trên máy tính. Chạy tại thư mục gốc của bản dự án muốn triển khai. Gói gồm mã nguồn, giao diện và cấu hình cơ sở. Model, môi trường ảo và bản thu được quản lý riêng.

**Windows — PowerShell trong thư mục dự án**

```powershell
$pi = 'khoa@RasberryKhoa'
$archive = Join-Path $env:TEMP 'OfflineMeetingRecorder-pi.tar.gz'
tar.exe -czf $archive --exclude=__pycache__ README.md main.py pipeline.py config.yaml requirements.txt asr diarization evaluation preprocessing recorder web
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được gói mã nguồn.' }
Push-Location $env:TEMP
scp '.\OfflineMeetingRecorder-pi.tar.gz' "${pi}:"
Pop-Location
```

**Ubuntu — Terminal trong thư mục dự án**

```bash
pi='khoa@RasberryKhoa.local'
tar -czf /tmp/OfflineMeetingRecorder-pi.tar.gz --exclude=__pycache__ README.md main.py pipeline.py config.yaml requirements.txt asr diarization evaluation preprocessing recorder web &&
  scp /tmp/OfflineMeetingRecorder-pi.tar.gz "${pi}:"
```

Nếu đang cập nhật một bản đã chạy, dừng server trước khi giải nén và giữ lại `config.pi-test.yaml` hiện có. [Chép file qua SCP](https://www.raspberrypi.com/documentation/computers/remote-access.html#share-files-with-scp)

Giải nén gói trong **Terminal của Pi**.

```bash
mkdir -p "$HOME/OfflineMeetingRecorder"
tar -xzf "$HOME/OfflineMeetingRecorder-pi.tar.gz" -C "$HOME/OfflineMeetingRecorder"
```

## 3. Cài dependencies, Whisper.cpp và model trên Pi

Cài công cụ và kiểm tra FFmpeg trong **Terminal của Pi**.

```bash
sudo apt update
sudo apt install -y ffmpeg alsa-utils git cmake build-essential python3-venv curl
ffmpeg -version
ffprobe -version
```

Build Whisper.cpp v1.9.1 nếu chưa có binary. Nếu đã clone thư mục bên dưới, tiếp tục từ lệnh `cmake` đầu tiên. [Whisper.cpp v1.9.1](https://github.com/ggml-org/whisper.cpp/tree/v1.9.1)

```bash
cd "$HOME"
git clone --depth 1 --branch v1.9.1 https://github.com/ggml-org/whisper.cpp.git whisper.cpp-v1.9.1
cmake -S whisper.cpp-v1.9.1 -B whisper.cpp-v1.9.1/build -DCMAKE_BUILD_TYPE=Release
cmake --build whisper.cpp-v1.9.1/build -j 2
./whisper.cpp-v1.9.1/build/bin/whisper-cli --help
```

Cài Python dependencies trong thư mục dự án. Nếu model đã chép sang, có thể bỏ qua lệnh tải. [Model ggml-base-q5_1.bin](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base-q5_1.bin)

```bash
cd "$HOME/OfflineMeetingRecorder"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
mkdir -p models
curl -fL --remove-on-error 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin' -o models/ggml-base-q5_1.bin
ls -lh models/ggml-base-q5_1.bin
```

Nếu máy tính đã có model và muốn chép qua LAN, chạy `scp models/ggml-base-q5_1.bin khoa@RasberryKhoa:OfflineMeetingRecorder/models/` từ thư mục dự án trên máy tính sau khi đã tạo thư mục `models/` trên Pi.

## 4. Chọn microphone và khởi động trên Pi

Trên Pi, chạy `arecord -l`. Ví dụ `card 3, device 0` tương ứng với `plughw:3,0`. Tạo hoặc cập nhật `config.pi-test.yaml` trong thư mục dự án. Thay thiết bị mic và số người nói theo buổi thu.

```yaml
web:
  host: 127.0.0.1
  port: 5000

recording:
  backend: alsa
  device: 'plughw:3,0'
  channels: 1
  sample_rate: 48000
  bitrate_per_channel: 96000

asr:
  executable: '../whisper.cpp-v1.9.1/build/bin/whisper-cli'
  model: models/ggml-base-q5_1.bin
  language: vi
  threads: 4

diarization:
  num_speakers: 1
```

Đường dẫn tương đối được tính từ gốc dự án; đường dẫn tuyệt đối trên Pi bắt đầu bằng `/`.

**Lệnh khởi động mỗi lần trên Pi**

```bash
cd "$HOME/OfflineMeetingRecorder" && .venv/bin/python main.py --config config.pi-test.yaml serve
```

Lệnh có thể chạy từ bất kỳ thư mục nào và tự gọi đúng Python trong `.venv`. `main.py serve` tự đọc `config.yaml` nếu thiếu `--config`. Đợi dòng `Running on http://127.0.0.1:5000` và giữ terminal mở. Nhấn **Ctrl+C** để dừng.

## 5. Mở web trên Windows hoặc Ubuntu và thử Start/Stop

Để terminal đang chạy Flask trên Pi mở. Trong **một terminal mới trên máy tính**, mở đường chuyển tiếp SSH. Dùng tên hoặc IP đã kết nối thành công ở bước 1.

**Windows — PowerShell**

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:5050:127.0.0.1:5000 khoa@RasberryKhoa
```

**Ubuntu — Terminal**

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:5050:127.0.0.1:5000 khoa@RasberryKhoa.local
```

Giữ terminal SSH mở. Sau khi đăng nhập, terminal đứng yên là bình thường: `-N` chỉ giữ đường chuyển tiếp, không mở shell trên Pi. Mở [127.0.0.1:5050](http://127.0.0.1:5050) bằng trình duyệt **trên máy tính**. Cổng `5050` trên máy tính chuyển đến cổng `5000` trên Pi. Nếu server Pi dùng cổng khác, thay số cuối trong `-L` cho đúng. [Cách OpenSSH chuyển tiếp cổng](https://man.openbsd.org/ssh#L)

```text
Trình duyệt trên máy tính :5050 → SSH → Flask trên Pi :5000
```

Hai cổng có thể khác nhau. README dùng `5050` trên máy tính để tránh xung đột nếu cổng `5000` đã được ứng dụng khác sử dụng. Lệnh SSH chỉ chuyển tiếp kết nối; ứng dụng trên Pi phải được khởi động riêng ở bước 4.

1. Bấm **Bắt đầu ghi** và nói vào mic cắm trên Pi khoảng 15 giây.
2. Bấm **Dừng ghi** và chờ **Transcript đã sẵn sàng**.
3. Chọn phiên vừa thu, bấm **Phát** và kiểm tra âm thanh trên loa hoặc tai nghe của máy tính.
4. Tìm một từ đã nói. Bấm vào từ đó hoặc vào mốc của lượt nói để kiểm tra vị trí tua.

### Kiểm thử offline

Giữ Pi và máy tính trong cùng mạng nội bộ, ngắt đường Internet của mạng. Sau đó kết nối SSH, mở web và thu **một phiên mới**. Lần thử đạt khi Pi tạo transcript, máy tính tìm được từ và bấm tua được audio. Với mạng trường có giới hạn kết nối giữa thiết bị, dùng mạng nội bộ hoặc hotspot được phép sử dụng và kiểm tra cổng SSH trước khi demo.

> **Tùy chọn — Raspberry Pi Connect:** Khi dùng Screen sharing, mở `http://127.0.0.1:5000` bằng trình duyệt **trên Pi** để thao tác. Muốn nghe bản ghi bằng loa máy tính, truy cập qua SSH như trên. [Raspberry Pi Connect cần Internet](https://www.raspberrypi.com/documentation/services/connect.html#prerequisites).

## 6. Chạy ứng dụng trực tiếp trên máy tính

Nếu mic cắm vào Windows hoặc Ubuntu và muốn chạy toàn bộ ứng dụng trên máy đó, xem [hướng dẫn cài đặt và chạy trực tiếp](docs/local-development.md).

## Dữ liệu và cấu trúc mã nguồn

Mỗi phiên lưu tại `data/sessions/<session_id>/`. Sao chép sau khi phiên hoàn tất nếu cần lưu cả bản ghi và transcript.

| File | Nội dung |
| --- | --- |
| `recording.m4a` | Bản thu AAC gốc để phát lại và xử lý lại. |
| `processed.wav` | WAV PCM 16-bit mono 16 kHz dùng cho ASR và phân đoạn. |
| `words.json` | Chữ và mốc từng từ theo mili-giây. |
| `speakers.json` | Khoảng thời gian đã gắn nhãn người nói. |
| `transcript.json` | Các lượt nói cùng các từ có mốc để hiển thị và tua. |
| `metadata.json` | Trạng thái, bước đang chạy hoặc lỗi, thông tin audio và RTF khi có kết quả ASR. |
| `capture.log`, `whisper.log` | Log FFmpeg lúc thu và log Whisper.cpp lúc nhận dạng. |

| Vị trí | Vai trò |
| --- | --- |
| `main.py` | Đọc cấu hình và chạy Flask hoặc xử lý lại một phiên. |
| `pipeline.py` | Điều phối các bước từ bản M4A đã đóng đến transcript hoàn chỉnh. |
| `recorder/`, `preprocessing/` | Thu âm, đọc metadata và chuẩn hóa WAV. |
| `asr/whisper_cpp.py`, `asr/timestamp.py` | Gọi Whisper.cpp và chuẩn hóa mốc từng từ. |
| `diarization/` | Phân đoạn và ghép nhãn người nói với các từ. |
| `web/` | API ghi âm, trạng thái, transcript và audio cùng giao diện trình duyệt. |
| `evaluation/` | Hàm tính WER khi có văn bản tham chiếu do người dùng cung cấp. |

Để chép riêng bản ghi về máy tính qua SSH, chạy lệnh sau trên máy tính tại thư mục muốn nhận file. Thay `SESSION_ID` bằng tên thư mục phiên và dùng tên hoặc IP đã kết nối thành công.

```bash
scp khoa@RasberryKhoa:OfflineMeetingRecorder/data/sessions/SESSION_ID/recording.m4a .
```

## Khắc phục sự cố

| Triệu chứng | Cách kiểm tra |
| --- | --- |
| Bấm Start báo không tìm thấy `whisper-cli` | Kiểm tra đúng file `--config`, chạy trực tiếp binary với `--help` và so lại `asr.executable`. Sau khi lưu cấu hình, khởi động lại server. |
| Đường dẫn binary hoặc model không đúng | Đường dẫn tương đối tính từ gốc dự án. Đường dẫn tuyệt đối phải bắt đầu bằng `/`, ví dụ `/home/khoa/whisper.cpp-v1.9.1/build/bin/whisper-cli`. |
| Không thấy model | Kiểm tra `models/ggml-base-q5_1.bin` và `asr.model`. |
| FFmpeg dừng khi bắt đầu ghi | Xem `capture.log`. Kiểm tra tên mic bằng `arecord -l` trên Linux hoặc danh sách DirectShow trên Windows. |
| Mở `127.0.0.1:5000` trên máy tính không thấy web của Pi | Mở đường chuyển tiếp SSH và truy cập cổng `5050` trên máy tính. Kiểm tra kết nối SSH với IP nếu hostname gặp lỗi. |
| Tunnel báo cổng `5050` đang được dùng | Đổi cổng đầu của `-L`, ví dụ `127.0.0.1:5052:127.0.0.1:5000`, rồi mở `http://127.0.0.1:5052`. |
| `Another recorder process is running` | Dừng tiến trình đang chạy hoặc đang xử lý lại phiên trước khi khởi động một tiến trình khác. |
| Dừng ghi xong nhưng xử lý lỗi | Xem `metadata.json` để biết `stage` và `error`. Nếu lỗi ở ASR, xem thêm `whisper.log`. |

Để xử lý lại bản M4A đã lưu, dừng server trước rồi chạy trên Pi từ thư mục dự án. Thay `SESSION_ID` bằng tên phiên thực tế.

```bash
.venv/bin/python main.py --config config.pi-test.yaml process SESSION_ID
```
