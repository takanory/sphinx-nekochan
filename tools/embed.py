# /// script
# requires-python = ">=3.11"
# dependencies = ["sentence-transformers>=5.0"]
# ///
"""Generate the search vectors of nekochan emojis from tools/descriptions.json.

    uv run tools/embed.py

Run this after changing the descriptions. The output is
docs/_static/nekochan_vectors.json, read by JavaScript in the docs:

    {
      "model": "intfloat/multilingual-e5-small",
      "dim": 384,
      "names": ["..."],
      "vectors": "..."     base64 of int8[len(names)][dim], in order of names
    }

The vectors share one scale, so a dot product with a query vector ranks the
emojis but is not a cosine similarity. A query needs the prefix "query: ".
"""

import base64
import json
import sys
from pathlib import Path

from sentence_transformers import SentenceTransformer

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


def embed(passages: dict[str, str]) -> dict:
    """Return the contents of nekochan_vectors.json"""
    model = SentenceTransformer(MODEL, device="cpu")
    vectors = model.encode(list(passages.values()), normalize_embeddings=True)
    quantized = quantize(vectors)
    return {
        "model": MODEL,
        "dim": quantized.shape[1],
        "names": list(passages),
        "vectors": base64.b64encode(quantized.tobytes()).decode(),
    }


def main() -> None:
    """Write the vectors of all emojis"""
    passages = build_passages()
    result = embed(passages)
    VECTORS_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    size = VECTORS_JSON.stat().st_size / 1024
    print(f"{len(passages)} emojis, {size:.0f} KB: {VECTORS_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
