"""Write the emoji images and names used by docs/_static/nekochan_search.js.

The images are separate files because the search page shows only a few emojis,
and embedding all of them would take more than 10 MB.
"""

import base64
import json
from pathlib import Path

from sphinx.application import Sphinx
from sphinx.util.typing import ExtensionMetadata

from sphinx_nekochan import get_nekochan_emoji_data

OUTPUT_DIR = "nekochan-search"
SUFFIXES = {"image/png": "png", "image/gif": "gif"}


def write_search_data(app: Sphinx, exception: Exception | None) -> None:
    if exception or app.builder.name != "html":
        return

    output = Path(app.outdir) / "_static" / OUTPUT_DIR
    output.mkdir(parents=True, exist_ok=True)

    nekochan_emoji, _ = get_nekochan_emoji_data()
    emojis = []
    for i, (name, data) in enumerate(nekochan_emoji.items()):
        # numbered because some names are not safe as a file name
        image = f"{i}.{SUFFIXES[data['mimetype']]}"
        (output / image).write_bytes(base64.b64decode(data["base64"]))
        emojis.append({"name": name, "aliases": data["aliases"], "image": image})

    text = json.dumps(emojis, ensure_ascii=False)
    (output / "emojis.json").write_text(text, encoding="utf-8")


def setup(app: Sphinx) -> ExtensionMetadata:
    app.connect("build-finished", write_search_data)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
