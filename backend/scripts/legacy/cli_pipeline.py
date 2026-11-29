import argparse
from asyncio import events
import gc
import os
import subprocess
from pathlib import Path
import torch
import demucs.separate
from faster_whisper import WhisperModel
import whisperx
import librosa


def generate_ass_subtitles(word_segments: list, output_ass_path: Path, start_time: float = 0.0, duration: float = 15.0):
    """Generates an ASS subtitle file with relative timestamps and word karaoke highlights."""
    header = """[Script Info]
    ScriptType: v4.00+
    PlayResX: 1080
    PlayResY: 1920
    ScaledBorderAndShadow: yes

    [V4+ Styles]
    Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
    Style: Default,Arial,72,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,0,5,50,50,960,1

    [Events]
    Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
    """
    events = []
    end_time = start_time + duration

    def format_time(seconds: float) -> str:
        seconds = max(0.0, seconds)
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centis = int(round((seconds - int(seconds)) * 100))
        return f"{hours:01d}:{minutes:02d}:{secs:02d}.{centis:02d}"

    # Filter words strictly inside the selected snippet window
    snippet_words = [
        w for w in word_segments
        if "start" in w and "end" in w and w["end"] > start_time and w["start"] < end_time
    ]

    # Group words into lines of 3-4 words
    chunk_size = 4
    for i in range(0, len(snippet_words), chunk_size):
        chunk = snippet_words[i:i + chunk_size]
        if not chunk:
            continue

        # Convert absolute song timestamps to relative snippet timestamps (0.0s - 15.0s)
        line_start = max(0.0, chunk[0]["start"] - start_time)
        line_end = min(duration, chunk[-1]["end"] - start_time)

        line_text = ""
        for w in chunk:
            rel_w_start = max(0.0, w["start"] - start_time)
            rel_w_end = min(duration, w["end"] - start_time)
            duration_cs = max(1, int(round((rel_w_end - rel_w_start) * 100)))
            line_text += f"{{\\k{duration_cs}}}{w['word']} "

        events.append(
            f"Dialogue: 0,{format_time(line_start)},{format_time(line_end)},Default,,0,0,0,,{line_text.strip()}"
        )

    output_ass_path.write_text(header + "\n".join(events), encoding="utf-8")

def render_test_video(
    audio_path: Path,
    video_path: Path,
    ass_path: Path,
    start_time: float,
    duration: float,
    output_path: Path,
):
    """Cuts a video snippet starting at start_time for duration seconds with synced ASS lyrics."""
    print(
        f"\n[5/5] Compiling test video from {start_time}s to {start_time + duration}s..."
    )

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")

    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        str(start_time),
        "-t",
        str(duration),
        "-i",
        str(video_path),
        "-ss",
        str(start_time),
        "-t",
        str(duration),
        "-i",
        str(audio_path),
        "-filter_complex",
        f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,subtitles='{ass_escaped}'[v]",
        "-map",
        "[v]",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "22",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(output_path),
    ]

    subprocess.run(cmd, check=True)
    print(f"\nRender complete: {output_path.resolve()}")


def run_phase_0(
    audio_path: str,
    video_path: str = None,
    start_time: float = 0.0,
    duration: float = 15.0,
):
    audio_file = Path(audio_path).resolve()
    if not audio_file.exists():
        print(f"Error: Audio file not found at '{audio_file}'")
        return

    output_dir = Path(__file__).parent.parent / "storage" / "temp"
    output_dir.mkdir(parents=True, exist_ok=True)
    final_dir = Path(__file__).parent.parent / "storage" / "outputs"
    final_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 50)
    print(f"Starting Phase 0 Test on: {audio_file.name}")
    print("=" * 50)

    # 1. Demucs Vocal Isolation
    print("\n[1/4] Isolating vocals with Demucs (GPU)...")
    demucs.separate.main(
        [
            "-n",
            "htdemucs",
            "--two-stems=vocals",
            "-d",
            "cuda" if torch.cuda.is_available() else "cpu",
            str(audio_file),
            "-o",
            str(output_dir),
        ]
    )

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    vocal_track = output_dir / "htdemucs" / audio_file.stem / "vocals.wav"
    if not vocal_track.exists():
        vocal_track = audio_file

    # 2. Faster-Whisper Base Transcription
    print("\n[2/4] Transcribing vocals with faster-whisper (int8)...")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    whisper_model = WhisperModel("small.en", device=device, compute_type="int8")

    segments, info = whisper_model.transcribe(str(vocal_track), word_timestamps=True)
    raw_segments = list(segments)

    del whisper_model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # 3. WhisperX Alignment
    print("\n[3/4] Aligning lyric timestamps with WhisperX...")
    align_model, align_metadata = whisperx.load_align_model(
        language_code=info.language, device=device
    )

    formatted_transcript = [
        {"start": s.start, "end": s.end, "text": s.text} for s in raw_segments
    ]
    aligned_result = whisperx.align(
        formatted_transcript,
        align_model,
        align_metadata,
        str(vocal_track),
        device,
        return_char_alignments=False,
    )

    del align_model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # 4. Librosa Beat Tracking
    print("\n[4/4] Extracting beat grid with librosa (CPU)...")
    y, sr = librosa.load(str(audio_file))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    bpm = float(tempo[0]) if hasattr(tempo, "__len__") else float(tempo)

    print(f"Track BPM: {bpm:.2f} | Beats: {len(beat_times)}")

    # 5. Generate Subtitles & Render
    ass_file = output_dir / f"{audio_file.stem}_lyrics.ass"
    generate_ass_subtitles(
        aligned_result.get("word_segments", []),
        ass_file,
        start_time=start_time,
        duration=duration
    )
    print(f"Generated ASS subtitle: {ass_file}")

    if video_path and Path(video_path).exists():
        output_video = final_dir / f"{audio_file.stem}_onbeat_test.mp4"
        render_test_video(audio_file, Path(video_path), ass_file, start_time, duration, output_video)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test Onbeat Phase 0 Audio & Render Pipeline"
    )
    parser.add_argument(
        "audio", nargs="?", default="Aliens.mp3", help="Path to audio file"
    )
    parser.add_argument(
        "--video", default="test_video.mp4", help="Path to raw video footage"
    )
    parser.add_argument(
        "--start", type=float, default=13.5, help="Start offset in seconds"
    )
    parser.add_argument(
        "--duration", type=float, default=15.0, help="Snippet duration in seconds"
    )
    args = parser.parse_args()

    run_phase_0(args.audio, args.video, args.start, args.duration)
