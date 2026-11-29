"""Vocal isolation with Demucs (port of ``cli_pipeline.py`` step 1).

``demucs`` is imported lazily inside the function.
"""

from __future__ import annotations

from pathlib import Path


def separate_vocals(
    audio_path: str | Path,
    out_dir: str | Path,
    model: str = "htdemucs",
    two_stems: str = "vocals",
) -> Path:
    """Separate ``audio_path`` and return the isolated vocals track.

    Falls back to the original file when separation produces nothing usable.
    """
    import gc

    import torch
    import demucs.separate

    audio_path = Path(audio_path)
    out_dir = Path(out_dir)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    demucs.separate.main(
        [
            "-n",
            model,
            "--two-stems",
            two_stems,
            "-d",
            device,
            str(audio_path),
            "-o",
            str(out_dir),
        ]
    )
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    vocals = out_dir / model / f"{audio_path.stem}" / f"{two_stems}.wav"
    return vocals if vocals.exists() else audio_path
