"""Fetch model files. Usage: python -m scripts.fetch_models --embed | --stt | --tts | --piper

--stt, --tts and --piper need the matching owner approval gate (G-DL-STT, G-DL-TTS, G-DL-PIPER).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.providers.embeddings import FastEmbedder
from app.providers.stt import FasterWhisperSTT

HASHES_PATH = Path(__file__).resolve().parent / "model_hashes.json"

KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
KOKORO_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium"
PIPER_FILES = ("en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json")


def _load_hashes() -> dict:
    return json.loads(HASHES_PATH.read_text(encoding="utf-8")) if HASHES_PATH.exists() else {}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _head_ok(client: httpx.Client, url: str) -> bool:
    return client.head(url, follow_redirects=True).status_code == 200


def _download(client: httpx.Client, url: str, dest: Path) -> None:
    part = dest.with_suffix(dest.suffix + ".part")
    with client.stream("GET", url, follow_redirects=True) as resp:
        resp.raise_for_status()
        with part.open("wb") as fh:
            for block in resp.iter_bytes(1 << 20):
                fh.write(block)
    part.replace(dest)


def _fetch_files(base: str, names: tuple[str, ...], dest_dir: Path, hash_prefix: str) -> list[str] | None:
    """HEAD every URL first (stop if any is not 200), download, verify or record SHA-256."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    hashes = _load_hashes()
    digests: list[str] = []
    with httpx.Client(timeout=httpx.Timeout(60.0, read=600.0)) as client:
        for name in names:
            if not _head_ok(client, f"{base}/{name}"):
                print(f"HEAD did not answer 200 for {base}/{name}; stopping", file=sys.stderr)
                return None
        for name in names:
            dest = dest_dir / name
            _download(client, f"{base}/{name}", dest)
            digest = _sha256(dest)
            key = f"{hash_prefix}/{name}"
            if key in hashes and hashes[key] != digest:
                print(f"SHA-256 mismatch for {name}; aborting", file=sys.stderr)
                dest.unlink(missing_ok=True)
                return None
            hashes[key] = digest
            digests.append(digest)
    HASHES_PATH.write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return digests


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--embed", action="store_true", help="download the fastembed model")
    parser.add_argument("--stt", action="store_true", help="download faster-whisper (G-DL-STT)")
    parser.add_argument("--tts", action="store_true", help="download Kokoro int8 + voices (G-DL-TTS)")
    parser.add_argument("--piper", action="store_true", help="download the Piper voice (G-DL-PIPER)")
    args = parser.parse_args(argv)
    if not (args.embed or args.stt or args.tts or args.piper):
        parser.print_help()
        return 2
    s = get_settings()
    if args.embed:
        emb = FastEmbedder(s.EMBED_MODEL, s.MODELS_DIR, threads=s.EMBED_THREADS, allow_download=True)
        vecs = emb.embed(["hello world"])
        print(f"fastembed ok dim={vecs.shape[1]} dir={emb.cache_dir}")
    if args.stt:
        stt = FasterWhisperSTT(s.STT_MODEL, s.MODELS_DIR, compute_type=s.STT_COMPUTE_TYPE,
                               threads=s.STT_THREADS, allow_download=True)
        stt.load()
        print(f"whisper ok model={s.STT_MODEL} dir={stt.download_root}")
    if args.tts:
        digests = _fetch_files(KOKORO_BASE, KOKORO_FILES, s.MODELS_DIR / "kokoro", "kokoro")
        if digests is None:
            return 1
        print("kokoro ok sha256=" + ",".join(d[:12] for d in digests))
    if args.piper:
        digests = _fetch_files(PIPER_BASE, PIPER_FILES, s.MODELS_DIR / "piper", "piper")
        if digests is None:
            return 1
        print("piper ok sha256=" + ",".join(d[:12] for d in digests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
