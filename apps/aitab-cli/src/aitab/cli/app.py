"""The `aitab` CLI. Thin by design: it maps flags to EngineConfig and calls the engine."""
from __future__ import annotations

from pathlib import Path

import typer

from aitab.core import TimeSignature
from aitab.engine import Engine, EngineConfig, ManualTempoSpec, resolve_tuning
from aitab.export import available_formats

app = typer.Typer(add_completion=False, help="AI Tablature Builder")


def _parse_time_sig(value: str) -> TimeSignature:
    try:
        num, den = value.split("/")
        return TimeSignature(int(num), int(den))
    except Exception as e:  # noqa: BLE001
        raise typer.BadParameter(f"time signature must look like '4/4', got {value!r}") from e


@app.command()
def tab(
    audio: Path = typer.Argument(..., exists=True, dir_okay=False,
                                 help="Isolated guitar audio file (wav/flac/mp3)."),
    out_dir: Path = typer.Option(Path("out"), "--out", "-o", help="Output directory."),
    tuning: str | None = typer.Option(
        None, "--tuning",
        help="Inline tuning, LOW to HIGH, e.g. \"E2 A2 D3 G3 B3 E4\"."),
    tuning_file: Path | None = typer.Option(
        None, "--tuning-file", exists=True, dir_okay=False,
        help="Tuning TOML file (alternative to --tuning; exactly one required)."),
    bpm: float = typer.Option(..., "--bpm", help="Fixed tempo in BPM (recorded to a click)."),
    time_sig: str = typer.Option("4/4", "--time-sig", help="Time signature, e.g. 4/4."),
    offset: float = typer.Option(0.0, "--offset",
                                 help="Seconds into the audio where bar 1 begins."),
    formats: str = typer.Option("gp5", "--formats",
                                help=f"Comma-separated: {', '.join(available_formats())}."),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable the artifact cache."),
) -> None:
    """Transcribe an isolated guitar recording to tablature (milestone 1)."""
    try:
        resolved_tuning = resolve_tuning(tuning, tuning_file)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e

    fmts = tuple(f.strip() for f in formats.split(",") if f.strip())
    spec = ManualTempoSpec(bpm=bpm, time_signature=_parse_time_sig(time_sig),
                           start_offset_sec=offset)
    config = EngineConfig(use_cache=not no_cache)

    def progress(stage: str, fraction: float, message: str) -> None:
        typer.echo(f"  [{stage}] {message}")

    typer.echo(f"Transcribing {audio.name} "
               f"(tuning: {resolved_tuning.describe()}, {bpm:g} BPM {time_sig})")
    result = Engine(config).transcribe(
        audio, out_dir=out_dir, tuning=resolved_tuning, tempo=spec,
        formats=fmts, on_progress=progress)

    typer.echo(f"\n{result.report.note_count} notes; timings: "
               + ", ".join(f"{s}={t}s" for s, t in result.report.timings))
    for w in result.report.warnings:
        typer.echo(f"  ! {w}")
    typer.echo("\nWrote:")
    for fmt, path in result.outputs.items():
        typer.echo(f"  {fmt}: {path}")


@app.command()
def formats() -> None:
    """List available export formats."""
    for f in available_formats():
        typer.echo(f)


if __name__ == "__main__":
    app()
