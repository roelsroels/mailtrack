import { DEFAULT_BASE_URL, normalizeBaseUrl } from "./src/lib.js";

const baseInput = document.getElementById("base-url");
const keyInput = document.getElementById("api-key");
const saveBtn = document.getElementById("save");
const status = document.getElementById("status");

async function load() {
  const { baseUrl, apiKey } = await chrome.storage.local.get(["baseUrl", "apiKey"]);
  baseInput.value = baseUrl || DEFAULT_BASE_URL;
  keyInput.value = apiKey || "";
}

function showStatus(text, isError) {
  status.textContent = text;
  status.className = isError ? "err" : "ok";
}

saveBtn.addEventListener("click", async () => {
  let normalized;
  try {
    normalized = normalizeBaseUrl(baseInput.value);
  } catch (err) {
    showStatus(err.message, true);
    return;
  }
  baseInput.value = normalized;
  await chrome.storage.local.set({ baseUrl: normalized, apiKey: keyInput.value.trim() });
  showStatus("Saved.", false);
});

load();
