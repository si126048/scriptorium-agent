"""Validate architecture labeling independently of the current build machine."""

import runpy
import struct
from pathlib import Path

import pytest

build = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/build-desktop-bundle.py"))


@pytest.mark.parametrize(("system", "machine", "expected", "code"), [
    ("Windows", "AMD64", "windows-x64", 0x8664),
    ("Windows", "ARM64", "windows-arm64", 0xAA64),
    ("Darwin", "x86_64", "macos-x64", 0x01000007),
    ("Darwin", "arm64", "macos-arm64", 0x0100000C),
    ("Linux", "x86_64", "linux-x64", 62),
    ("Linux", "aarch64", "linux-arm64", 183),
])
def test_native_labels_and_executable_headers(tmp_path, system, machine, expected, code):
    assert build["native_target"](system, machine) == expected
    header = bytearray(72)
    if system == "Windows":
        header[:2] = b"MZ"
        struct.pack_into("<I", header, 60, 64)
        struct.pack_into("<4sH", header, 64, b"PE\0\0", code)
    elif system == "Darwin":
        struct.pack_into("<4sI", header, 0, b"\xcf\xfa\xed\xfe", code)
    else:
        header[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", header, 18, code)
    binary = tmp_path / "test"
    binary.write_bytes(header)
    assert build["binary_target"](binary) == expected


def test_unsupported_cpu_is_not_labeled_x64():
    with pytest.raises(ValueError):
        build["native_target"]("Windows", "x86")


@pytest.mark.parametrize(("magic", "stride"), [(0xCAFEBABE, 20), (0xCAFEBABF, 32)])
def test_universal_python_matches_native_macos_slice(tmp_path, monkeypatch, magic, stride):
    header = bytearray(8 + 2 * stride)
    struct.pack_into(">II", header, 0, magic, 2)
    struct.pack_into(">I", header, 8, 0x01000007)
    struct.pack_into(">I", header, 8 + stride, 0x0100000C)
    binary = tmp_path / "python"
    binary.write_bytes(header)
    for target in ("macos-arm64", "macos-x64"):
        monkeypatch.setitem(build["binary_target"].__globals__, "PLAT", target)
        assert build["binary_target"](binary) == target
