# /// script
# requires-python = ">=3.11"
# dependencies = ["sentence-transformers>=5.0"]
# ///
"""Generate the search vectors of nekochan emojis from tools/descriptions.json.

    uv run tools/embed.py             # write docs/_static/nekochan_vectors.json
    python tools/embed.py --check     # fail if the vectors are out of date

Run this after changing the descriptions. --check needs no extra packages.

The output is read by JavaScript in the docs:

    {
      "model": "intfloat/multilingual-e5-small",
      "dim": 384,
      "digest": "...",     of everything that affects the vectors, for --check
      "names": ["..."],
      "vectors": "..."     base64 of int8[len(names)][dim], in order of names
    }

The vectors share one scale, so a dot product with a query vector ranks the
emojis but is not a cosine similarity. A query needs the prefix "query: ".
"""

import argparse
import base64
import hashlib
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMOJI_JSON = ROOT / "sphinx_nekochan" / "data" / "nekochan_emoji.json"
DESCRIPTIONS_JSON = ROOT / "tools" / "descriptions.json"
VECTORS_JSON = ROOT / "docs" / "_static" / "nekochan_vectors.json"

MODEL = "intfloat/multilingual-e5-small"


def load_json(path: Path) -> dict:
    """Read a JSON file"""
    return json.loads(path.read_text(encoding="utf-8"))


def build_passages() -> dict[str, str]:
    """Return the text to embed for each emoji

    The text joins ja, en and phrases after "passage: ", the prefix that the model
    expects for the texts to be searched. Exit if an emoji has no description.
    """
    descriptions = load_json(DESCRIPTIONS_JSON)
    names = list(load_json(EMOJI_JSON))
    missing = [name for name in names if not descriptions.get(name, {}).get("ja")]
    if missing:
        sys.exit(f"not described yet, run tools/describe.py: {', '.join(missing)}")
    return {
        name: " ".join(
            [
                "passage:",
                descriptions[name]["ja"],
                descriptions[name]["en"],
                *descriptions[name]["phrases"],
            ]
        )
        for name in names
    }


def quantize(vectors):
    """Convert float32 to int8, a quarter of the size

    The largest absolute value becomes 127, to use the whole range of int8.
    """
    scale = 127 / abs(vectors).max()
    return (vectors * scale).round().astype("int8")


def get_digest(passages: dict[str, str]) -> str:
    """Return a hash of everything that affects the vectors

    It covers the model name, the texts and the source of quantize(), so changing
    any of them makes --check fail until the vectors are generated again.
    """
    source = json.dumps(
        [MODEL, inspect.getsource(quantize), passages], ensure_ascii=False
    )
    return hashlib.sha256(source.encode()).hexdigest()


def embed(passages: dict[str, str]) -> dict:
    """Return the contents of nekochan_vectors.json"""
    # imported here because --check runs without it
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL, device="cpu")
    vectors = model.encode(list(passages.values()), normalize_embeddings=True)
    quantized = quantize(vectors)
    return {
        "model": MODEL,
        "dim": quantized.shape[1],
        "digest": get_digest(passages),
        "names": list(passages),
        "vectors": base64.b64encode(quantized.tobytes()).decode(),
    }


def main() -> None:
    """Write the vectors, or only check them with --check"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="only check if the vectors are up to date"
    )
    args = parser.parse_args()

    passages = build_passages()
    if args.check:
        digest = load_json(VECTORS_JSON)["digest"] if VECTORS_JSON.exists() else None
        if digest != get_digest(passages):
            sys.exit("vectors are out of date, run: uv run tools/embed.py")
        print("vectors are up to date")
        return

    result = embed(passages)
    VECTORS_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    size = VECTORS_JSON.stat().st_size / 1024
    print(f"{len(passages)} emojis, {size:.0f} KB: {VECTORS_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
