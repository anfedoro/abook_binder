from pathlib import Path

from abook_binder import cli
from abook_binder.binder import BuildResult


def test_main_passes_encoding_settings(tmp_path, monkeypatch, capsys):
    captured = {}

    def fake_build_audiobook(**kwargs):
        captured.update(kwargs)
        return BuildResult(
            output_path=kwargs["output_path"],
            warnings=[],
            track_count=1,
        )

    monkeypatch.setattr(cli.binder, "build_audiobook", fake_build_audiobook)

    result = cli.main(
        [
            str(tmp_path),
            "--bitrate",
            "64k",
            "--sample-rate",
            "22050",
            "--channels",
            "1",
        ]
    )

    assert result == 0
    settings = captured["settings"]
    assert settings.bitrate == "64k"
    assert settings.sample_rate == 22050
    assert settings.channels == 1
    assert f"Created {tmp_path / f'{tmp_path.name}.m4b'}" in capsys.readouterr().out


def test_main_rejects_non_positive_channels(tmp_path, monkeypatch, capsys):
    build_called = False

    def fake_build_audiobook(**kwargs):
        nonlocal build_called
        build_called = True
        raise AssertionError("build_audiobook should not be called")

    monkeypatch.setattr(cli.binder, "build_audiobook", fake_build_audiobook)

    result = cli.main([str(tmp_path), "--channels", "0"])

    assert result == 1
    assert not build_called
    assert "channels must be > 0" in capsys.readouterr().err


def test_encoding_settings_are_passed_to_ffmpeg(monkeypatch, tmp_path):
    commands = []
    monkeypatch.setattr(
        "abook_binder.ffmpeg_pipeline.run_ffmpeg",
        lambda args: commands.append(list(args)),
    )

    from abook_binder.ffmpeg_pipeline import EncodeSettings, transcode_track

    transcode_track(
        Path("input.mp3"),
        tmp_path / "output.m4a",
        EncodeSettings(bitrate="64k", sample_rate=22050, channels=1),
        "ffmpeg",
    )

    assert commands == [
        [
            "ffmpeg",
            "-y",
            "-i",
            "input.mp3",
            "-vn",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-ar",
            "22050",
            "-ac",
            "1",
            str(tmp_path / "output.m4a"),
        ]
    ]
