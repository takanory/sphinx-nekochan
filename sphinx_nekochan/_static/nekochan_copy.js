// Copy text to the clipboard. Returns false if it could not be copied.
export const copyText = async (text) => {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
};

// Buttons made by create_copy_button() in sphinx_nekochan/__init__.py
const MESSAGE_MS = 1500;

const copyName = async (button) => {
  const { name } = button.dataset;
  const copied = await copyText(name);
  // show the result in the tooltip for a while
  button.dataset.label ??= button.dataset.tooltip;
  button.dataset.tooltip = `${copied ? "Copied" : "Could not copy"}: ${name}`;
  clearTimeout(button.timer);
  button.timer = setTimeout(() => {
    button.dataset.tooltip = button.dataset.label;
  }, MESSAGE_MS);
};

document.addEventListener("click", (event) => {
  const button = event.target.closest(".nekochan-copy");
  if (button) copyName(button);
});
