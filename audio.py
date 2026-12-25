"""Voice clips and music bed for Claude Wrapped 2026 via the ElevenLabs API. Key comes from the environment."""
import json
import os
import pathlib
import subprocess
import urllib.request

KEY = os.environ["ELEVENLABS_API_KEY"]
HERE = pathlib.Path(__file__).parent
OUT = HERE / "audio"
OUT.mkdir(exist_ok=True)
API = "https://api.elevenlabs.io/v1"


def post(path: str, body: dict) -> bytes:
    req = urllib.request.Request(API + path, json.dumps(body).encode(),
                                 {"xi-api-key": KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


def loudnorm(raw: pathlib.Path, dst: pathlib.Path, lufs: int) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", f"loudnorm=I={lufs}:TP=-1.5",
                    "-ar", "44100", "-b:a", "128k", str(dst)], check=True)
    raw.unlink()


def main() -> None:
    script = json.loads((HERE / "script.json").read_text())
    for card in script["cards"]:
        dst = OUT / f"{card['id']}.mp3"
        if dst.exists():
            continue
        raw = OUT / f"{card['id']}.raw.mp3"
        raw.write_bytes(post(f"/text-to-speech/{card['voice_id']}?output_format=mp3_44100_128",
                             {"text": card.get("tts", card["narration"]), "model_id": "eleven_multilingual_v2"}))
        loudnorm(raw, dst, -16)
    dst = OUT / "music.mp3"
    if not dst.exists():
        raw = OUT / "music.raw.mp3"
        m = script["music"]
        raw.write_bytes(post("/music?output_format=mp3_44100_128",
                             {"prompt": m["prompt"], "music_length_ms": m["length_ms"], "force_instrumental": True}))
        loudnorm(raw, dst, -20)


if __name__ == "__main__":
    main()
