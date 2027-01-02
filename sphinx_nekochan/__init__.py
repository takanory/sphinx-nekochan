"""sphinx-nekochan emoji extension"""

__version__ = "0.5.0"

from base64 import b64decode
from functools import cache
from hashlib import sha256
from importlib import resources
from pathlib import Path

import json
from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.application import Sphinx
from sphinx.directives import SphinxDirective
from sphinx.util.docutils import SphinxRole
from sphinx.util.typing import ExtensionMetadata

NEKOCHAN_EMOJI_JSON = "nekochan_emoji.json"

# image files used by the directives that show all emojis
IMAGE_DIR = "_static/nekochan-emojis"
IMAGE_SUFFIXES = {"image/png": "png", "image/gif": "gif"}
# key of env.metadata for the documents that need the image files
IMAGE_METADATA = "nekochan_emoji_images"

TRANSFORMS = (
    "rotate-90",
    "rotate-180",
    "rotate-270",
    "flip-horizontal",
    "flip-vertical",
    "flip-both",
)

# copy the emoji name when a button made by create_copy_button() is clicked
COPY_SCRIPT = '<script type="module" src="_static/nekochan_copy.js"></script>'


@cache
def get_nekochan_emoji_data() -> tuple[dict[str : dict[str:str]], dict[str:str]]:
    """create Nekochan emoji and aliases dict from json

    nekochan_emoji = {
        "akeome-nya": {
            "aliases" ["akeome"],
            "base64": "R0lGODlhgACA...",
            "mimetype": "image/gif",
        },
        "ame-nya": {
            "aliases" ["ame", "rain"],
            "base64": "iVBORw0KGgo...",
            "mimetype": "image/png",
        },
        :
    }

    aliases = {
        "akeome-nya": "akeome-nya",
        "akeome": "akeome-nya",
        "ame-nya": "ame-nya",
        "ame": "ame-nya",
        "rain": "ame-nya",
    }
    """
    content = (
        resources.files(__name__)
        .joinpath("data")
        .joinpath(NEKOCHAN_EMOJI_JSON)
        .read_text(encoding="utf-8")
    )
    nekochan_emoji = json.loads(content)

    aliases = {}
    for name, value in nekochan_emoji.items():
        aliases[name] = name
        for alias in value["aliases"]:
            aliases[alias] = name

    return nekochan_emoji, aliases


def create_nekochan_img_tag(
    name: str, height: str = "1em", alt: str = None, transform: str = None
) -> str:
    """Create Nekochan emoji img tag"""
    if alt is None or alt == "":
        alt = name

    nekochan_emoji, aliases = get_nekochan_emoji_data()

    original_name = aliases[name]
    data = nekochan_emoji[original_name]
    mime = data["mimetype"]
    b64 = data["base64"]
    style = f"height: {height}"

    class_ = "nekochan"
    if transform in TRANSFORMS:  # add transform style
        class_ = f"nekochan nekochan-{transform}"

    return f'<img alt="{alt}" class="{class_}" style="{style}" src="data:{mime};base64,{b64}"/>'


def get_image_filename(name: str) -> str:
    """Get the file name of Nekochan emoji image

    It is a hash of the image, because some names are not safe as a file name,
    and browsers must not show an old image for a different emoji.
    """
    nekochan_emoji, _ = get_nekochan_emoji_data()
    data = nekochan_emoji[name]
    digest = sha256(data["base64"].encode()).hexdigest()[:16]
    return f"{digest}.{IMAGE_SUFFIXES[data['mimetype']]}"


def write_emoji_images(app: Sphinx, exception: Exception | None) -> None:
    """Write all Nekochan emoji images if any document needs them"""
    if exception or app.builder.format != "html":
        return
    if not any(IMAGE_METADATA in data for data in app.env.metadata.values()):
        return

    output = Path(app.outdir) / IMAGE_DIR
    output.mkdir(parents=True, exist_ok=True)
    nekochan_emoji, _ = get_nekochan_emoji_data()
    for name, data in nekochan_emoji.items():
        image = output / get_image_filename(name)
        image.write_bytes(b64decode(data["base64"]))


def create_copy_button(name: str, tooltip: str, flow: str) -> str:
    """Create Nekochan emoji button to copy the name

    The image is a separate file, because embedding all images makes the page
    more than 10 MB. The document has to set IMAGE_METADATA to get the files.
    """
    img_tag = (
        f'<img alt="{name}" class="nekochan" style="height: 64px"'
        f' width="64" height="64" loading="lazy"'
        f' src="{IMAGE_DIR}/{get_image_filename(name)}"/>'
    )
    return (
        f'<button type="button" class="nekochan-copy" data-name="{name}"'
        f' data-tooltip="{tooltip}" data-flow="{flow}">{img_tag}</button>'
    )


class NekochanRole(SphinxRole):
    """Role to display Nekochan emoji"""

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Run Nekochan role

        Additional height(ex: 2em, 128px) and alt text can be added to the
        element after a semicolon.

        * markdown: {nekochan}`ame-nya;2em;rain`
        * reST: :nekochan:`ame-nya;2em;rain`
        """
        try:
            match self.text.split(";", 3):
                case [name]:
                    img_tag = create_nekochan_img_tag(name)
                case [name, height]:
                    img_tag = create_nekochan_img_tag(name, height)
                case [name, height, alt]:
                    img_tag = create_nekochan_img_tag(name, height, alt)
                case [name, height, alt, transform]:
                    img_tag = create_nekochan_img_tag(name, height, alt, transform)
        except Exception as e:
            msg = self.inliner.reporter.error(
                f"Invalid nekochan emoji name: {e}",
                line=self.lineno,
            )
            prb = self.inliner.problematic(self.rawtext, self.rawtext, msg)
            return [prb], [msg]

        node = nodes.raw("", nodes.Text(img_tag), format="html")
        return [node], []


class NekochanDirective(SphinxDirective):
    """Role to display Nekochan emoji"""

    required_arguments = 1
    option_spec = {
        "alt": directives.unchanged,
        "height": directives.unchanged,
        "transform": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        name = self.arguments[0]
        img_tag = create_nekochan_img_tag(name, **self.options)
        node = nodes.raw("", nodes.Text(img_tag), format="html")
        return [node]


class AllNekochanDirective(SphinxDirective):
    """Directive to generate all Nekochan emoji list

    see: https://sphinx-nekochan.readthedocs.io/nekochan_emojis.html
    """

    def run(self) -> list[nodes.Node]:
        node_list = []
        self.env.metadata[self.env.docname][IMAGE_METADATA] = True

        nekochan_emoji, _ = get_nekochan_emoji_data()

        text = f"Number of Nekochan emojis: {len(nekochan_emoji)}"
        paragraph = nodes.paragraph()
        paragraph.append(nodes.Text(text))
        node_list.append(paragraph)

        # add div
        container = nodes.container()
        container.attributes["ids"] = ["nekochan"]
        search_text = '<input class="search" placeholder="Search" />'
        search = nodes.raw("", nodes.Text(search_text), format="html")
        container.append(search)

        # create table and header
        table, tgroup = self.create_table_header()
        tbody = nodes.tbody()
        tbody["classes"].append("list")
        tgroup += tbody

        container.append(table)
        node_list.append(container)

        for name, data in nekochan_emoji.items():
            # add row to table
            tbody += self.create_row(name, nekochan_emoji[name]["aliases"])

        # add javascript for list.js
        js = """<script src="https://cdnjs.cloudflare.com/ajax/libs/list.js/2.3.1/list.min.js"></script>
<script>
var options = {valueNames: ['name', 'aliases']};
var userList = new List('nekochan', options);
</script>"""
        search_text = '<input class="search" placeholder="Search" />'
        js_node = nodes.raw("", nodes.Text(js), format="html")
        container.append(js_node)
        container.append(nodes.raw("", nodes.Text(COPY_SCRIPT), format="html"))

        return node_list

    def create_table_header(self) -> nodes.Node:
        """create table and table header node"""
        table = nodes.table()

        tgroup = nodes.tgroup(cols=3)
        table += tgroup
        tgroup.extend(
            (
                nodes.colspec(colwidth=1),
                nodes.colspec(colwidth=1),
                nodes.colspec(colwidth=1),
            )
        )

        thead = nodes.thead()
        row = nodes.row()
        thead += row
        cell = nodes.entry()
        # add class for setting emoji width
        cell["classes"].append("width-64px")
        row += cell
        cell += nodes.Text("Emoji", "Emoji")
        cell = nodes.entry()
        row += cell
        cell += nodes.Text("Name", "Name")
        cell = nodes.entry()
        row += cell
        cell += nodes.Text("Alias", "Alias")
        tgroup += thead

        return table, tgroup

    def create_row(self, name: str, aliases) -> nodes.Node:
        """create a row for a Nekochan emoji"""
        row = nodes.row()

        cell = nodes.entry()
        row += cell
        button = create_copy_button(name, "Click to copy", "right")
        cell += nodes.raw("", nodes.Text(button), format="html")
        cell = nodes.entry()
        row += cell
        cell += nodes.literal(name, name)
        cell["classes"].append("name")
        cell = nodes.entry()
        row += cell
        for idx, alias in enumerate(aliases):
            if idx > 0:
                cell += nodes.Text(", ")
            cell += nodes.literal(alias, alias)
        cell["classes"].append("aliases")

        return row


class AllNekochanNoTextDirective(SphinxDirective):
    """Directive to generate all Nekochan emoji list without text

    see: https://sphinx-nekochan.readthedocs.io/nekochan_emojis.html
    """

    def run(self) -> list[nodes.Node]:
        node_list = []
        self.env.metadata[self.env.docname][IMAGE_METADATA] = True

        nekochan_emoji, _ = get_nekochan_emoji_data()

        text = f"Number of Nekochan emojis: {len(nekochan_emoji)}"
        node_list.append(nodes.Text(text))
        p = nodes.paragraph()
        node_list.append(p)

        for name, data in nekochan_emoji.items():
            # add tooltip for emoji name
            button = create_copy_button(name, name, "bottom")
            node_list.append(nodes.raw("", nodes.Text(f"{button} "), format="html"))

        node_list.append(nodes.raw("", nodes.Text(COPY_SCRIPT), format="html"))

        return node_list


def setup(app: Sphinx) -> ExtensionMetadata:
    app.config.html_static_path.append(
        str(Path(__file__).parent.joinpath("_static").absolute())
    )
    app.add_css_file("sphinx_nekochan.css")
    app.add_role("nekochan", NekochanRole())
    app.add_directive("nekochan", NekochanDirective)
    app.add_directive("_all_nekochan", AllNekochanDirective)
    app.add_directive("_all_nekochan_without_text", AllNekochanNoTextDirective)
    app.connect("build-finished", write_emoji_images)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
