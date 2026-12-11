#!/usr/bin/env python3
"""Generate Deniska's startup greeting header from an existing audio file.

Input audio is converted by FFmpeg to loudness-normalized, mono 24 kHz IMA
ADPCM WAV using the exact format expected by audio_stream.cpp.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import subprocess
import tempfile

SAMPLE_RATE = 24000
BLOCK_ALIGN = 256


def run(args: list[str]) -> None:
    subprocess.run(
        args,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def wav_chunks(data: bytes):
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Not a RIFF/WAVE file")
    offset = 12
    while offset + 8 <= len(data):
        tag = data[offset:offset + 4]
        size = struct.unpack_from("<I", data, offset + 4)[0]
        yield tag, data[offset + 8:offset + 8 + size]
        offset += 8 + size + (size & 1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Source MP3/WAV audio file")
    parser.add_argument("--output", required=True, help="Output startup_greeting_data.h")
    args = parser.parse_args()

    source = pathlib.Path(args.input)
    if not source.is_file():
        raise FileNotFoundError(f"Input audio not found: {source}")

    ffmpeg = "ffmpeg"
    with tempfile.TemporaryDirectory(prefix="deniska-greeting-") as temp_name:
        temp = pathlib.Path(temp_name)
        normalized = temp / "normalized.wav"
        adpcm = temp / "greeting-adpcm.wav"

        # Decode any FFmpeg-supported source (including MP3), normalize safely,
        # and convert to the firmware's required PCM format.
        run([
            ffmpeg, "-y", "-i", str(source),
            "-vn",
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=7",
            "-ar", str(SAMPLE_RATE),
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(normalized),
        ])
        run([
            ffmpeg, "-y", "-i", str(normalized),
            "-c:a", "adpcm_ima_wav",
            "-block_size", str(BLOCK_ALIGN),
            str(adpcm),
        ])
        wav = adpcm.read_bytes()

    fmt = fact = pcm = None
    for tag, payload in wav_chunks(wav):
        if tag == b"fmt ":
            fmt = payload
        elif tag == b"fact":
            fact = payload
        elif tag == b"data":
            pcm = payload

    if not fmt or not fact or pcm is None:
        raise ValueError("Generated ADPCM WAV is missing fmt/fact/data chunks")

    audio_format, channels, rate, _byte_rate, block_align, bits = struct.unpack_from(
        "<HHIIHH", fmt, 0
    )
    if (audio_format, channels, rate, block_align, bits) != (
        17, 1, SAMPLE_RATE, BLOCK_ALIGN, 4
    ):
        raise ValueError(
            "Unexpected ADPCM format; expected IMA ADPCM mono 24 kHz, "
            "4-bit, 256-byte blocks"
        )
    if len(pcm) % BLOCK_ALIGN:
        raise ValueError("ADPCM data is not a whole number of blocks")

    sample_count = struct.unpack_from("<I", fact, 0)[0]
    output = pathlib.Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "#pragma once",
        "#include <Arduino.h>",
        "",
        "// Generated from the supplied startup audio; do not edit by hand.",
        "// Loudness-normalized IMA ADPCM, mono, 24 kHz, 256-byte blocks.",
        "static const uint8_t DENISKA_STARTUP_GREETING_ADPCM[] PROGMEM = {",
    ]
    for start in range(0, len(pcm), 16):
        lines.append(
            "    " + ", ".join(f"0x{x:02x}" for x in pcm[start:start + 16]) + ","
        )
    lines += [
        "};",
        "static constexpr size_t DENISKA_STARTUP_GREETING_ADPCM_SIZE = "
        "sizeof(DENISKA_STARTUP_GREETING_ADPCM);",
        f"static constexpr uint32_t DENISKA_STARTUP_GREETING_SAMPLE_COUNT = {sample_count}UL;",
        f"static constexpr uint32_t DENISKA_STARTUP_GREETING_SAMPLE_RATE = {SAMPLE_RATE}UL;",
        f"static constexpr uint16_t DENISKA_STARTUP_GREETING_BLOCK_ALIGN = {BLOCK_ALIGN};",
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Generated {output}: {len(pcm)} ADPCM bytes, "
        f"{sample_count} samples ({sample_count / SAMPLE_RATE:.2f}s)"
    )


if __name__ == "__main__":
    main()
