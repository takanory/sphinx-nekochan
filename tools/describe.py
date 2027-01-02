# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10.0"]
# ///
"""Generate nekochan emoji descriptions for search with a local LLM (Ollama).

    ollama serve
    ollama pull gemma4:26b-a4b-it-qat     # in another terminal, only once
    uv run tools/describe.py              # describe emojis not described yet
    uv run tools/describe.py kiriri-nya   # describe the given emojis again

Results are saved in tools/descriptions.json:

    "kiriri-nya": {
      "hint": "...",       optional, written by hand to correct the LLM
      "ja": "...",
      "en": "...",
      "phrases": ["..."],  what people would type to find the emoji
      "model": "..."       "manual": edited by hand, never overwritten
    }

To fix a wrong description, add a "hint" and describe the emoji again, or edit
the texts and set "model" to "manual".
"""

import argparse
import base64
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
EMOJI_JSON = ROOT / "sphinx_nekochan" / "data" / "nekochan_emoji.json"
DESCRIPTIONS_JSON = ROOT / "tools" / "descriptions.json"

DEFAULT_MODEL = "gemma4:26b-a4b-it-qat"
DEFAULT_URL = "http://localhost:11434"
MANUAL = "manual"
MAX_FRAMES = 4

SCHEMA = {
    "type": "object",
    "properties": {
        "ja": {"type": "string"},
        "en": {"type": "string"},
        "phrases": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["ja", "en", "phrases"],
}

PROMPT = """\
これはチャットで使う絵文字です。{animation}
名前: {name} / 別名: {aliases}
名前は日本語のローマ字表記か英語です。まず名前の意味を解釈し、画像と合わせて判断してください。
{hint}\
ja: 意味と使う場面を日本語1〜2文。
en: 同じ内容を英語で。
phrases: この絵文字を使いたい人が入力しそうな短い言い回しを日本語5個、英語3個。
phrases には、名前が表す物・動作・言葉そのものを必ず1つ以上入れてください。
その絵文字ならではの気持ち・状況・用途を、普通の話し言葉で書いてください。
動物・食べ物・道具などの絵文字は、それ自体の話題、特徴、鳴き声、慣用句など、\
その名前で検索する人が思い浮かべる言葉にしてください。
「可愛い」「癒やされる」「愛らしい」「cute」など見た目の感想は、どの絵文字にも当てはまるので、\
ja・en・phrases のどこにも書かないでください。
文中で引用するときは「」か ' を使い、" は使わないでください。"""

# Every emoji is a cute cat, so these words say nothing about a particular emoji
COMMON_WORDS = re.compile(
    r"にゃ|ニャ|猫|ネコ|ねこ(?!ろ)|可愛|かわい|愛らし|癒[やし]"
    r"|\b(?:nya\w*|cats?|kitt\w+|meow|cute\w*|adorable)\b",
    re.IGNORECASE,
)
CAT_EMOJIS = ("neko", "nyaan")

# Spaces, quotes and emojis may follow the end of a sentence, but JSON symbols
# mean that the answer is broken
SENTENCE_END = re.compile(r"[.!?][^\w{}\[\]:,]*$")


def load_json(path: Path) -> dict:
    """Read a JSON file"""
    return json.loads(path.read_text(encoding="utf-8"))


def save_descriptions(descriptions: dict) -> None:
    """Save via a temporary file so that an interruption never breaks the JSON"""
    text = json.dumps(descriptions, ensure_ascii=False, indent=2, sort_keys=True)
    tmp = DESCRIPTIONS_JSON.with_suffix(".tmp")
    tmp.write_text(text + "\n", encoding="utf-8")
    tmp.replace(DESCRIPTIONS_JSON)


def extract_frames(data: str) -> list[str]:
    """Convert a base64 image to base64 PNGs, evenly sampling animation frames

    An animation gives up to MAX_FRAMES images, and a still image gives one.
    Transparent parts become white.
    """
    frames = []
    with Image.open(io.BytesIO(base64.b64decode(data))) as image:
        total = getattr(image, "n_frames", 1)
        count = min(MAX_FRAMES, total)
        for i in range(count):
            # from the first to the last frame: 0, 3, 6, 9 for 10 frames
            image.seek(i * (total - 1) // max(count - 1, 1))
            frame = image.convert("RGBA")
            canvas = Image.new("RGBA", frame.size, "white")
            canvas.alpha_composite(frame)
            buffer = io.BytesIO()
            canvas.convert("RGB").save(buffer, "PNG")
            frames.append(base64.b64encode(buffer.getvalue()).decode())
    return frames


def build_prompt(name: str, aliases: list[str], frames: int, hint: str) -> str:
    """Fill in PROMPT for an emoji

    frames is the number of images sent with the prompt. The hint, if any, takes
    priority over what the LLM sees in the images and the name.
    """
    # "-nya" says nothing about the emoji: beer-nya -> beer, bow-nya2 -> bow2
    short_name = re.sub(r"-nya(?=\d*$|-)", "", name.strip())
    return PROMPT.format(
        name=short_name,
        aliases=", ".join(aliases) or "なし",
        animation=f"アニメーションGIFから抜き出した{frames}コマです。"
        if frames > 1
        else "",
        hint=f"正しい意味: {hint}（画像や名前の解釈より、これを優先してください）\n"
        if hint
        else "",
    )


def ask_llm(prompt: str, images: list[str], args: argparse.Namespace) -> dict:
    """Send the prompt and the images to Ollama and return its JSON answer

    The answer has the keys of SCHEMA. Exit if Ollama is not running or does not
    have the model, because every other emoji would fail too.
    """
    payload = {
        "model": args.model,
        "prompt": prompt,
        "images": images,
        "format": SCHEMA,
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 600},
    }
    request = urllib.request.Request(
        f"{args.url}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            return json.loads(json.load(response)["response"])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            sys.exit(f"Model not found, run: ollama pull {args.model}")
        raise
    except urllib.error.URLError as e:
        sys.exit(f"Cannot connect to Ollama at {args.url}: {e.reason}")


def clean_answer(name: str, answer: dict) -> dict:
    """Remove useless phrases, and raise ValueError if the answer is broken

    Useless phrases are duplicates and the ones with COMMON_WORDS, which are kept
    for the emojis in CAT_EMOJIS because they are about cats.
    """
    ja, en = answer["ja"], answer["en"]
    phrases = list(dict.fromkeys(answer["phrases"]))  # without duplicates
    if not any(word in name for word in CAT_EMOJIS):
        phrases = [p for p in phrases if not COMMON_WORDS.search(p)]
    if not (ja and en and phrases):
        raise ValueError("empty description")
    # a stray double quote ends the JSON string early or leaks JSON into the text
    if "}" in ja or not SENTENCE_END.search(en):
        raise ValueError(f"broken description: {answer}")
    return {"ja": ja, "en": en, "phrases": phrases}


def describe(name: str, emoji: dict, hint: str, args: argparse.Namespace) -> dict:
    """Return a new entry of descriptions.json for an emoji

    emoji is an entry of nekochan_emoji.json. The hint is kept in the new entry.
    """
    frames = extract_frames(emoji["base64"])
    prompt = build_prompt(name, emoji["aliases"], len(frames), hint)
    answer = clean_answer(name, ask_llm(prompt, frames, args))
    return ({"hint": hint} if hint else {}) | answer | {"model": args.model}


def select_names(names: list[str], emojis: dict, descriptions: dict) -> list[str]:
    """Return the given names, or the emojis without description

    Exit if a given name is not an emoji.
    """
    if not names:
        return [name for name in emojis if "ja" not in descriptions.get(name, {})]
    if unknown := [name for name in names if name not in emojis]:
        sys.exit(f"Unknown emoji: {', '.join(unknown)}")
    return names


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="emojis to describe again")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="(%(default)s)")
    parser.add_argument("--url", default=DEFAULT_URL, help="(%(default)s)")
    parser.add_argument("--timeout", type=int, default=180, help="seconds per emoji")
    parser.add_argument("--limit", type=int, help="maximum number of emojis")
    parser.add_argument(
        "--dry-run", action="store_true", help="print the results without saving"
    )
    return parser.parse_args()


def main() -> None:
    """Describe the emojis one by one, saving after each of them

    A failed emoji is reported at the end and does not stop the others.
    """
    args = parse_args()
    emojis = load_json(EMOJI_JSON)
    descriptions = load_json(DESCRIPTIONS_JSON) if DESCRIPTIONS_JSON.exists() else {}
    names = select_names(args.names, emojis, descriptions)[: args.limit]

    failed = []
    for i, name in enumerate(names, 1):
        progress = f"[{i}/{len(names)}] {name}"
        entry = descriptions.get(name, {})
        if entry.get("model") == MANUAL:
            print(f"{progress}: skipped (manual)")
            continue
        start = time.monotonic()
        try:
            entry = describe(name, emojis[name], entry.get("hint", ""), args)
        except (OSError, ValueError, KeyError) as e:
            print(f"{progress}: {e}", file=sys.stderr)
            failed.append(name)
            continue
        progress += f": {time.monotonic() - start:.1f}s"
        if args.dry_run:
            print(progress, json.dumps(entry, ensure_ascii=False, indent=2), flush=True)
            continue
        print(progress, entry["ja"], flush=True)
        descriptions[name] = entry
        save_descriptions(descriptions)

    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
