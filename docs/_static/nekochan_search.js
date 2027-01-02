// Search nekochan emojis by meaning, in the browser.
//
// nekochan_vectors.json: made by tools/embed.py
// nekochan-search/:      made by docs/_ext/nekochan_search_data.py

const TRANSFORMERS_URL =
  "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.4.0";
// ONNX version of the model in tools/embed.py
const MODEL = "Xenova/multilingual-e5-small";
const MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78";

const MAX_RESULTS = 12;
const MAX_NAME_MATCHES = 6;
const MIN_PREFIX_LENGTH = 3;
const TYPING_DELAY_MS = 200;

const form = document.querySelector("#nekochan-search");
const input = form.querySelector("input[type=search]");
const progress = form.querySelector("progress");
const status = form.querySelector(".nekochan-search-status");
const results = form.querySelector(".nekochan-search-results");

const fetchJson = async (path) => {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
};

// Run an async function once, but again after a failure
const once = (load) => {
  let promise;
  return () =>
    (promise ??= load().catch((error) => {
      promise = undefined;
      throw error;
    }));
};

const loadEmojis = once(() => fetchJson("nekochan-search/emojis.json"));

const loadVectors = once(async () => {
  const { names, dim, vectors } = await fetchJson("nekochan_vectors.json");
  const values = Int8Array.from(atob(vectors), (c) => c.charCodeAt(0));
  return names.map((name, i) => ({
    name,
    vector: values.subarray(i * dim, (i + 1) * dim),
  }));
});

const loadModel = once(async () => {
  const { pipeline } = await import(TRANSFORMERS_URL);
  const showProgress = ({ status, loaded, total }) => {
    if (status !== "progress_total" || !total) return;
    progress.max = total;
    progress.value = loaded;
  };
  return pipeline("feature-extraction", MODEL, {
    revision: MODEL_REVISION,
    dtype: "q8",
    progress_callback: showProgress,
  });
});

// --- search ---

const normalize = (text) =>
  text.trim().toLowerCase().replace(/[\s_]+/g, "-").replace(/-nya(?=\d*$)/, "");

// 2: the whole name or alias, 1: a word of it, 0: no match
const scoreName = (query, emoji) => {
  const names = [emoji.name, ...emoji.aliases].map(normalize);
  if (names.includes(query)) return 2;
  const words = names.flatMap((name) => name.split("-"));
  const matches = (word) =>
    word === query ||
    (query.length >= MIN_PREFIX_LENGTH && word.startsWith(query));
  return words.some(matches) ? 1 : 0;
};

const searchByName = (text, emojis) => {
  const query = normalize(text);
  return emojis
    .map((emoji) => ({ emoji, score: scoreName(query, emoji) }))
    .filter(({ score }) => score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, MAX_NAME_MATCHES)
    .map(({ emoji }) => emoji);
};

const searchByMeaning = async (text, emojis) => {
  const [model, vectors] = await Promise.all([loadModel(), loadVectors()]);
  const output = await model(`query: ${text}`, {
    pooling: "mean",
    normalize: true,
  });
  const query = output.data;
  const byName = new Map(emojis.map((emoji) => [emoji.name, emoji]));
  return vectors
    .map(({ name, vector }) => ({
      emoji: byName.get(name),
      score: vector.reduce((sum, value, i) => sum + value * query[i], 0),
    }))
    .filter(({ emoji }) => emoji)
    .sort((a, b) => b.score - a.score)
    .slice(0, MAX_RESULTS)
    .map(({ emoji }) => emoji);
};

// --- display ---

const getMarkup = ({ name, aliases }) => {
  // a name with surrounding spaces does not work in a role
  const usable = name === name.trim() ? name : aliases[0];
  const syntax = form.querySelector("input[name=syntax]:checked").value;
  return syntax === "rst"
    ? `:nekochan:\`${usable}\``
    : `{nekochan}\`${usable}\``;
};

const showMarkup = (message, markup) => {
  const code = document.createElement("code");
  code.className = "literal";
  code.textContent = markup;
  status.replaceChildren(message, code);
};

const copyMarkup = async (emoji) => {
  const markup = getMarkup(emoji);
  try {
    await navigator.clipboard.writeText(markup);
    showMarkup("Copied: ", markup);
  } catch {
    showMarkup("Could not copy. Please copy this: ", markup);
  }
};

const createResult = (emoji) => {
  const image = document.createElement("img");
  image.src = new URL(`nekochan-search/${emoji.image}`, import.meta.url);
  image.alt = "";
  const name = document.createElement("span");
  name.textContent = emoji.name;
  const button = document.createElement("button");
  button.type = "button";
  button.title = `Copy (alias: ${emoji.aliases.join(", ") || "none"})`;
  button.append(image, name);
  button.addEventListener("click", () => copyMarkup(emoji));
  const item = document.createElement("li");
  item.append(button);
  return item;
};

const show = (emojis, message) => {
  results.replaceChildren(...emojis.map(createResult));
  status.textContent = message;
};

let latestSearch = 0;

const search = async () => {
  const current = ++latestSearch;
  const isOutdated = () => current !== latestSearch;
  const text = input.value.trim();
  if (!text) {
    show([], "");
    return;
  }

  let nameMatches = [];
  try {
    const emojis = await loadEmojis();
    if (isOutdated()) return;
    nameMatches = searchByName(text, emojis);
    // the model takes time only at first, so do not flicker after that
    const timer = setTimeout(() => {
      if (isOutdated()) return;
      progress.hidden = false;
      show(nameMatches, "Loading the search model (only the first time)…");
    }, TYPING_DELAY_MS);
    let similar;
    try {
      similar = await searchByMeaning(text, emojis);
    } finally {
      clearTimeout(timer);
    }
    progress.hidden = true;
    if (isOutdated()) return;
    const found = [...new Set([...nameMatches, ...similar])];
    show(found.slice(0, MAX_RESULTS), "Click an emoji to copy it.");
  } catch (error) {
    console.error(error);
    if (isOutdated()) return;
    progress.hidden = true;
    show(
      nameMatches,
      "Could not load the search model. Only names and aliases are searched.",
    );
  }
};

let typingTimer;
const searchLater = (event) => {
  // wait until the Japanese input is converted
  if (event.isComposing) return;
  clearTimeout(typingTimer);
  typingTimer = setTimeout(search, TYPING_DELAY_MS);
};

input.addEventListener("input", searchLater);
input.addEventListener("compositionend", searchLater);
form.addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(typingTimer);
  search();
});
