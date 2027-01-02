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
from dataclasses import asdict, dataclass, field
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
絵文字はすべて猫の絵なので、猫であることや「〜の絵文字」「キャラクター」という説明は\
区別に役立ちません。ja と en には書かず、表している気持ち・動作・物と、使う場面だけを\
書いてください（名前が猫を表すときは除きます）。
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


@dataclass
class Description:
    """An entry of descriptions.json"""

    ja: str = ""
    en: str = ""
    phrases: list[str] = field(default_factory=list)
    model: str = ""
    hint: str = ""  # only for the emojis that the LLM misunderstood

    def to_dict(self) -> dict:
        """Return the values to save, without empty ones"""
        return {key: value for key, value in asdict(self).items() if value}


def load_json(path: Path) -> dict:
    """Read a JSON file"""
    return json.loads(path.read_text(encoding="utf-8"))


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


def describe(
    name: str, emoji: dict, hint: str, args: argparse.Namespace
) -> Description:
    """Return a new description of an emoji

    emoji is an entry of nekochan_emoji.json. The hint is kept in the description.
    """
    frames = extract_frames(emoji["base64"])
    prompt = build_prompt(name, emoji["aliases"], len(frames), hint)
    answer = clean_answer(name, ask_llm(prompt, frames, args))
    return Description(**answer, model=args.model, hint=hint)


def update_description(
    name: str,
    emoji: dict,
    descriptions: dict[str, Description],
    args: argparse.Namespace,
) -> bool:
    """Describe an emoji and save the result, and return False if it failed

    An entry edited by hand is skipped. Nothing is saved with --dry-run.
    """
    # a new emoji has no entry yet
    old = descriptions.get(name, Description())
    if old.model == MANUAL:
        print("skipped (manual)")
        return True

    start = time.monotonic()
    try:
        new = describe(name, emoji, old.hint, args)
    except (OSError, ValueError, KeyError) as e:
        print(f"failed: {e}")
        return False
    print(f"{time.monotonic() - start:.1f}s", end=" ")

    if args.dry_run:
        print(json.dumps(new.to_dict(), ensure_ascii=False, indent=2))
        return True
    print(new.ja)
    descriptions[name] = new
    data = {name: entry.to_dict() for name, entry in descriptions.items()}
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
    DESCRIPTIONS_JSON.write_text(text + "\n", encoding="utf-8")
    return True


def select_names(
    names: list[str], emojis: dict, descriptions: dict[str, Description]
) -> list[str]:
    """Return the names of the emojis to describe

    names are the ones given in the command line. Exit if one is not an emoji.
    """
    # without names, choose the emojis that have no description yet
    # an entry may have only a hint, written before the emoji is described
    if not names:
        return [
            name
            for name in emojis
            if name not in descriptions or not descriptions[name].ja
        ]

    # with names, describe them even if they already have a description
    unknown = [name for name in names if name not in emojis]
    if unknown:
        sys.exit(f"Unknown emoji: {', '.join(unknown)}")
    return names


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="emojis to describe again")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="(%(default)s)")
    parser.add_argument("--url", default=DEFAULT_URL, help="(%(default)s)")
    parser.add_argument("--timeout", type=int, default=180, help="seconds per emoji")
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
    descriptions = {}
    if DESCRIPTIONS_JSON.exists():
        entries = load_json(DESCRIPTIONS_JSON)
        descriptions = {name: Description(**entry) for name, entry in entries.items()}
    names = select_names(args.names, emojis, descriptions)

    failed = []
    for i, name in enumerate(names, 1):
        print(f"[{i}/{len(names)}] {name}: ", end="", flush=True)
        if not update_description(name, emojis[name], descriptions, args):
            failed.append(name)

    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
