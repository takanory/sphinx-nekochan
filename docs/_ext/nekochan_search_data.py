"""Write the emoji names, aliases and images used by docs/_static/nekochan_search.js.

The image files are the ones that sphinx_nekochan writes for the emoji list.
"""

import json
from pathlib import Path
from urllib.parse import quote

from sphinx.application import Sphinx
from sphinx.util.typing import ExtensionMetadata

from sphinx_nekochan import IMAGE_DIR, IMAGE_SUFFIXES, get_nekochan_emoji_data

OUTPUT = "_static/nekochan_search_data.json"


def write_search_data(app: Sphinx, exception: Exception | None) -> None:
    if exception or app.builder.name != "html":
        return

    nekochan_emoji, _ = get_nekochan_emoji_data()
    emojis = [
        {
            "name": name,
            "aliases": data["aliases"],
            # some names are in Japanese
            "image": f"{IMAGE_DIR}/{quote(name)}.{IMAGE_SUFFIXES[data['mimetype']]}",
        }
        for name, data in nekochan_emoji.items()
    ]
    text = json.dumps(emojis, ensure_ascii=False)
    (Path(app.outdir) / OUTPUT).write_text(text, encoding="utf-8")


def setup(app: Sphinx) -> ExtensionMetadata:
    app.connect("build-finished", write_search_data)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
