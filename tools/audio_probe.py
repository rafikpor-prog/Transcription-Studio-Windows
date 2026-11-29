"""Local audio diagnostics; requires ffprobe and ffmpeg on PATH."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

def run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)

def probe(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Expected a file")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    metadata = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,sample_rate,channels,bit_rate:format=duration,size", "-of", "json", str(path)]).stdout)
    if not metadata.get("streams"):
        raise ValueError("No audio stream")
    log = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-af", "volumedetect", "-vn", "-f", "null", "-"]).stderr
    levels = {}
    for key in ("mean_volume", "max_volume"):
        match = re.search(key + r":\s*(-?\d+(?:\.\d+)?|-inf) dB", log)
        levels[key + "_dbfs"] = float(match.group(1)) if match and match.group(1) != "-inf" else None
    return {"sha256": digest.hexdigest(), "metadata": metadata, "levels": levels}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    args = parser.parse_args()
    print(json.dumps(probe(args.audio), indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
