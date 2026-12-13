import argparse
import csv
import hashlib
import json
import re
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


ROOT = Path(__file__).resolve().parent


def normalize(text):
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())
    return " ".join(re.findall(r"[a-z0-9]+", text))


def contains(transcript, *aliases):
    return any(f" {normalize(alias)} " in f" {transcript} " for alias in aliases)


def score(transcript, query):
    transcript = normalize(transcript)
    budget = query["budget"]
    numeric_forms = [str(budget), query["spoken_budget"]]
    if budget % 1000 == 0:
        numeric_forms.append(f"{budget // 1000}k")
    checks = {
        "product": contains(transcript, query["product"]),
        "budget": any(
            contains(transcript, f"{prefix} {currency}{amount}")
            for prefix in ("under", "below", "less than")
            for currency in ("", "inr ", "rs ", "rupees ")
            for amount in numeric_forms
        ),
        "size": None,
    }
    if "size" in query:
        checks["size"] = contains(
            transcript, f"size {query['size']}", f"size {query['spoken_size']}"
        )
    return {**checks, "all_constraints": all(value for value in checks.values() if value is not None)}


def read_wav(path):
    with wave.open(str(path), "rb") as clip:
        if (clip.getframerate(), clip.getnchannels(), clip.getsampwidth()) != (16000, 1, 2):
            raise ValueError(f"Expected 16 kHz mono PCM16: {path}")
        return np.frombuffer(clip.readframes(clip.getnframes()), dtype="<i2").astype(np.float32) / 32768


def add_noise(audio, key, snr_db):
    seed = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")
    noise = np.random.default_rng(seed).standard_normal(audio.size).astype(np.float32)
    scale = np.linalg.norm(audio) / (np.linalg.norm(noise) * 10 ** (snr_db / 20))
    return audio + noise * scale


def main():
    parser = argparse.ArgumentParser(description="Evaluate Whisper on paired shopping queries.")
    parser.add_argument("--model", default="tiny.en", help="Whisper model name or local model directory")
    parser.add_argument("--snr", type=float, default=5, help="Gaussian noise SNR in dB")
    parser.add_argument("--audio", type=Path, default=ROOT / "audio")
    parser.add_argument("--out", type=Path, default=ROOT / "results.csv")
    args = parser.parse_args()
    queries = json.loads((ROOT / "queries.json").read_text(encoding="utf-8"))
    voices = sorted(path for path in args.audio.iterdir() if path.is_dir())
    if not voices:
        parser.error("--audio must contain at least one speaker directory")
    model = WhisperModel(args.model, device="cpu", compute_type="int8", cpu_threads=4)
    rows = []
    for voice in voices:
        for query in queries:
            audio = read_wav(voice / f"{query['id']}.wav")
            noisy = add_noise(audio, f"{voice.name}/{query['id']}", args.snr)
            for condition, samples in [("clean", audio), ("noisy", noisy)]:
                segments, _ = model.transcribe(samples, language="en", beam_size=1)
                transcript = " ".join(segment.text.strip() for segment in segments)
                rows.append({
                    "speaker": voice.name, "query": query["id"], "condition": condition,
                    "reference": query["text"], "transcript": transcript,
                    **score(transcript, query),
                })
    with args.out.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for condition in ("clean", "noisy"):
        condition_rows = [row for row in rows if row["condition"] == condition]
        for field in ("product", "budget", "size", "all_constraints"):
            values = [row[field] for row in condition_rows if row[field] is not None]
            print(f"{condition:5} {field:16} {sum(values)}/{len(values)}")


if __name__ == "__main__":
    main()
