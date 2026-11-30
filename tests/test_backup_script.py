"""A failed backup leaves earlier backups intact and publishes no partial backup."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "operations" / "backup.sh"
ARCHIVE = "airworthiness-20261118T120000Z.dump.age"
OLDER = "airworthiness-20261117T120000Z.dump.age"


def command(path: Path, body: str) -> None:
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(0o700)


@pytest.fixture
def destination(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    command(bin_dir / "date", "echo 20261118T120000Z")
    command(bin_dir / "pg_dump", "echo synthetic-record")
    # Stand in for age's streaming interface, with synthetic input only.
    command(bin_dir / "age", 'cat > "$4"')
    digest = hashlib.sha256(b"synthetic-record\n").hexdigest()
    command(bin_dir / "sha256sum", f'echo "{digest}  $1"')
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    directory = tmp_path / "backup directory"
    directory.mkdir()
    (directory / OLDER).write_bytes(b"previous archive")
    (directory / (OLDER + ".sha256")).write_bytes(b"previous checksum")
    return directory


def assert_failed_backup_preserves_directory(directory: Path, exit_code: int | None = None) -> None:
    expected = {item.name: item.read_bytes() for item in directory.iterdir()}
    result = subprocess.run(  # noqa: S603  fixed script with synthetic inputs in a temporary folder
        [SCRIPT, "sample", "test-recipient", directory], capture_output=True, check=False
    )
    if exit_code is None:
        assert result.returncode != 0, result.stderr
    else:
        assert result.returncode == exit_code, result.stderr
    assert result.stdout == b""
    assert sorted(item.name for item in directory.iterdir()) == sorted(expected)
    for name, content in expected.items():
        assert (directory / name).read_bytes() == content


@pytest.mark.parametrize(
    ("program", "output", "exit_code"),
    [
        ("pg_dump", "echo partial-dump", 11),
        ("age", 'cat > "$4"', 12),
        ("sha256sum", "printf 'partial checksum'", 37),
    ],
)
def test_failure_after_writing_output(
    tmp_path: Path, destination: Path, program: str, output: str, exit_code: int
) -> None:
    command(tmp_path / "bin" / program, f"{output}\nexit {exit_code}")
    assert_failed_backup_preserves_directory(destination, exit_code)


def test_same_timestamp_keeps_previous_backup_and_checksum(destination: Path) -> None:
    (destination / ARCHIVE).write_bytes(b"existing archive")
    (destination / (ARCHIVE + ".sha256")).write_bytes(b"existing checksum")
    assert_failed_backup_preserves_directory(destination)


def test_archive_collision_keeps_the_existing_archive_without_adding_a_checksum(
    destination: Path,
) -> None:
    (destination / ARCHIVE).write_bytes(b"existing archive without a checksum")
    assert_failed_backup_preserves_directory(destination)
