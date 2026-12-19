"""Process one finalized M4A and publish its transcript for the web app."""
import json
from pathlib import Path

from diarization.transcript_merge import merge_transcript
from preprocessing.audio_converter import convert_to_wav
from recorder.audio_validation import probe_audio


def read_metadata(session_dir: Path):
    try:
        with (session_dir / "metadata.json").open(encoding="utf-8") as source:
            return json.load(source)
    except FileNotFoundError:
        return {"session_id": session_dir.name, "title": session_dir.name}


def write_metadata(session_dir: Path, **fields):
    metadata = read_metadata(session_dir)
    metadata.update(fields)
    temporary = session_dir / "metadata.partial"
    with temporary.open("w", encoding="utf-8") as output:
        json.dump(metadata, output, ensure_ascii=False, indent=2)
    temporary.replace(session_dir / "metadata.json")
    return metadata


def process_session(session_dir: Path, transcriber, num_speakers: int):
    recording = session_dir / "recording.m4a"
    wav = session_dir / "processed.wav"
    words = session_dir / "words.json"
    speakers = session_dir / "speakers.json"
    temporary = session_dir / "transcript.partial"

    stage = "validating"
    write_metadata(session_dir, status="processing", stage=stage, error=None)
    try:
        audio = probe_audio(recording)
        if audio["codec"] != "aac" or not audio["duration_s"] or audio["duration_s"] <= 0:
            raise ValueError("Bản ghi cần chứa audio AAC có thời lượng hợp lệ.")

        stage = "converting"
        write_metadata(
            session_dir, stage=stage, duration_ms=round(audio["duration_s"] * 1000),
            sample_rate=audio["sample_rate"], channels=audio["channels"], audio=audio,
        )
        convert_to_wav(recording, wav)

        stage = "transcribing"
        write_metadata(session_dir, stage=stage)
        asr_stats = transcriber.transcribe(wav, words, session_dir.name)

        stage = "diarizing"
        write_metadata(session_dir, stage=stage, asr=asr_stats)
        from diarization.speaker_diarization import run_diarization

        run_diarization(str(wav), str(speakers), session_dir.name, num_speakers)

        stage = "merging"
        write_metadata(session_dir, stage=stage)
        merge_transcript(str(words), str(speakers), str(temporary))
        temporary.replace(session_dir / "transcript.json")
        return write_metadata(session_dir, status="ready", stage=None)
    except Exception as exc:
        write_metadata(session_dir, status="error", stage=stage, error=str(exc))
        raise
    finally:
        temporary.unlink(missing_ok=True)
