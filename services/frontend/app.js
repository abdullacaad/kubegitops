const itemsList = document.getElementById("items-list");
const form = document.getElementById("item-form");
const nameInput = document.getElementById("item-name");
const statusEl = document.getElementById("status");
const refreshBtn = document.getElementById("refresh-btn");

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.style.color = isError ? "#f87171" : "#34d399";
}

function renderItems(items) {
  itemsList.innerHTML = "";
  if (!items.length) {
    const empty = document.createElement("li");
    empty.textContent = "No items yet.";
    itemsList.appendChild(empty);
    return;
  }
  for (const item of items) {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = item.name;
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = item.status;
    li.appendChild(name);
    li.appendChild(badge);
    itemsList.appendChild(li);
  }
}

async function fetchItems() {
  try {
    const res = await fetch("/api/items");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderItems(data);
  } catch (err) {
    setStatus(`Failed to load items: ${err.message}`, true);
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = nameInput.value.trim();
  if (!name) return;
  try {
    const res = await fetch("/api/items", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, status: "pending" }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    nameInput.value = "";
    setStatus(`Created "${name}"`);
    await fetchItems();
  } catch (err) {
    setStatus(`Failed to create item: ${err.message}`, true);
  }
});

refreshBtn.addEventListener("click", fetchItems);
fetchItems();
