# Tools for suggesting emojis by meaning

These scripts make the data to suggest Nekochan emojis whose meaning is close to a sentence.
They are only for the documentation, and are not included in the `sphinx-nekochan` package.

```
sphinx_nekochan/data/nekochan_emoji.json    images and names of the emojis
        │  describe.py   a local LLM describes each emoji
        ▼
tools/descriptions.json                     descriptions, can be edited by hand
        │  embed.py      an embedding model converts them to vectors
        ▼
docs/_static/nekochan_vectors.json          read by the documentation
```

## Files

| File | Description |
| --- | --- |
| `describe.py` | Generates descriptions of the emojis from their images and names with [Ollama](https://ollama.com/) |
| `descriptions.json` | Descriptions of the emojis, made by `describe.py` and corrected by hand |
| `embed.py` | Generates the search vectors from `descriptions.json` |

## Models

| Used by | Default model | Official pages |
| --- | --- | --- |
| `describe.py` | `gemma4:26b-a4b-it-qat` (about 16 GB) | [Gemma 4](https://deepmind.google/models/gemma/gemma-4/), [Ollama](https://ollama.com/library/gemma4:26b-a4b-it-qat) |
| `embed.py` | `intfloat/multilingual-e5-small` | [Hugging Face](https://huggingface.co/intfloat/multilingual-e5-small) |

* The model of `describe.py` must support images. Use `--model` to try another one.
* The model of `embed.py` is the embedding model, and is downloaded automatically.
  It is set by `MODEL` in the script. The text to search for must be embedded with the same model.

## Requirements

* [uv](https://docs.astral.sh/uv/), which installs the Python packages that the scripts need
* [Ollama](https://ollama.com/) and the model of `describe.py`, only to run `describe.py`

## When emojis are added

Do this after updating `nekochan_emoji.json` with `sphinx_nekochan/make_nekochan_json.py`.

1. Start Ollama.

   ```bash
   ollama serve
   ```

   Only the first time, download the model in another terminal.

   ```bash
   ollama pull gemma4:26b-a4b-it-qat
   ```

2. Describe the emojis that are not described yet, and check the results in `descriptions.json`.

   ```bash
   uv run tools/describe.py
   ```

3. Generate the vectors.

   ```bash
   uv run tools/embed.py
   ```

4. Commit `tools/descriptions.json` and `docs/_static/nekochan_vectors.json`.

## Correct a description

An entry of `descriptions.json` looks like this:

```json
"tasikani-nya": {
  "en": "Used to express strong agreement or showing that you understand and accept what someone has said.",
  "hint": "「確かに」（カニとのダジャレ）。同意、納得",
  "ja": "相手の意見に対して「確かに」と強く同意したり、納得したりする時に使います。",
  "model": "gemma4:26b-a4b-it-qat",
  "phrases": [
    "確かに！",
    "それは確かにそうだね",
    "確かにその通り",
    "確かにね",
    "Definitely!",
    "That's true",
    "Indeed"
  ]
}
```

| Key | Description |
| --- | --- |
| `ja`, `en` | Meaning of the emoji in Japanese and English |
| `phrases` | What people would type to find the emoji |
| `model` | Model that made the description, or `manual` |
| `hint` | Correct meaning of the emoji, written by hand (optional) |

There are two ways to correct it. Run `uv run tools/embed.py` after either of them.

* **Describe it again with a hint**: add `hint` to the entry, and run `describe.py` with the name of the emoji.

  ```bash
  uv run tools/describe.py tasikani-nya
  ```

* **Edit it by hand**: edit `ja`, `en` and `phrases`, and set `model` to `manual`.
  `describe.py` never overwrites this entry.

## Options

### `describe.py`

| Option | Description |
| --- | --- |
| `names` | Emojis to describe again. Without names, only emojis without a description are described |
| `--dry-run` | Print the results without saving them |
| `--limit N` | Describe up to N emojis |
| `--model MODEL` | Use another Ollama model |
| `--url URL` | URL of Ollama (default: `http://localhost:11434`) |
| `--timeout N` | Seconds to wait for each emoji (default: 180) |

Each result is saved immediately, so you can stop the script and run it again to continue.

### `embed.py`

| Option | Description |
| --- | --- |
| `--check` | Only check that the vectors are up to date, and fail if they are not |

`--check` needs no extra packages, so it also runs without uv:

```bash
python tools/embed.py --check
```
