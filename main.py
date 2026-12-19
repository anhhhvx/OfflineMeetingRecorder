"""Run the meeting recorder or reprocess a saved session."""
import argparse
import logging
from pathlib import Path

import yaml
from filelock import FileLock, Timeout

from asr.whisper_cpp import WhisperCppTranscriber
from pipeline import process_session
from web.recording import RecordingService
from web.server import SESSIONS_DIR, app, session_directory

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("serve", help="Start the recording web app (default)")
    process = commands.add_parser("process", help="Reprocess a saved recording while the web app is stopped")
    process.add_argument("session_id")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        with args.config.open(encoding="utf-8") as source:
            config = yaml.safe_load(source)
        asr_settings = config["asr"].copy()
        executable_name = asr_settings["executable"]
        executable = Path(executable_name)
        if "/" in executable_name or "\\" in executable_name or executable.is_absolute():
            asr_settings["executable"] = str(ROOT / executable)
        asr_settings["model"] = ROOT / asr_settings["model"]
        transcriber = WhisperCppTranscriber(**asr_settings)
        num_speakers = int(config["diarization"]["num_speakers"])
        if min(num_speakers, transcriber.threads) < 1:
            raise ValueError("num_speakers and threads must be positive")
    except (OSError, TypeError, ValueError, KeyError, yaml.YAMLError) as exc:
        parser.error(f"Invalid configuration: {exc}")

    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(SESSIONS_DIR / ".recorder.lock", timeout=0):
            run(args, parser, config, transcriber, num_speakers)
    except Timeout:
        parser.exit(1, "Another recorder process is running. Stop it before starting another command.\n")


def run(args, parser, config, transcriber, num_speakers):
    if args.command == "process":
        session_dir = session_directory(args.session_id)
        if session_dir is None or not (session_dir / "recording.m4a").is_file():
            parser.error("Session must contain recording.m4a")
        try:
            process_session(session_dir, transcriber, num_speakers)
        except Exception as exc:
            parser.exit(1, f"Processing failed: {exc}\n")
        print(session_dir / "transcript.json")
        return

    service = RecordingService(SESSIONS_DIR, config["recording"], transcriber, num_speakers)
    app.config["RECORDING_SERVICE"] = service
    try:
        app.run(**config["web"], debug=False, use_reloader=False, threaded=True)
    finally:
        service.close()


if __name__ == "__main__":
    main()
