"use strict";

const byId = (id) => document.getElementById(id);
const data = window.orderEditReplay;
const icon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M5 3h14v18l-3-2-4 2-4-2-3 2V3Z"/><path d="M8 8h8m-8 4h6"/></svg>';
const scenarios = byId("scenarios");
const comparison = byId("compare");
const followUp = byId("follow-up");
const replayNote = "Replay of recorded model outputs. Receipts are calculated from the model’s decisions.";
let selected = 0;
let turn = 0;
let liveMessages = [];
let viewVersion = 0;
let liveAvailable = false;

function receipt(order, after = order, header = true) {
  const block = document.createElement("div");
  block.className = "receipt";
  if (header) {
    const title = document.createElement("div");
    title.className = "receipt-heading";
    title.innerHTML = icon + "Receipt";
    block.append(title);
  }
  const lines = document.createElement("dl");
  const before = new Map(order.lines.map((line) => [line.id, line]));
  const result = new Map(after.lines.map((line) => [line.id, line]));
  for (const id of new Set([...before.keys(), ...result.keys()])) {
    const row = document.createElement("div");
    const name = document.createElement("dt");
    const quantity = document.createElement("dd");
    name.textContent = (result.get(id) || before.get(id)).name;
    const count = result.get(id)?.quantity ?? 0;
    quantity.textContent = count;
    if (count !== (before.get(id)?.quantity ?? 0)) row.className = "changed";
    row.append(name, quantity);
    lines.append(row);
  }
  const total = document.createElement("div");
  total.className = "total";
  const label = document.createElement("dt");
  label.textContent = "Total";
  const value = document.createElement("dd");
  value.textContent = "PKR " + after.total_pkr.toLocaleString("en-PK");
  total.append(label, value);
  lines.append(total);
  block.append(lines);
  return block;
}

function renderOutcome(wrapper, record) {
  const note = document.createElement("p");
  note.className = "outcome";
  if (record.action === "ask") {
    note.textContent = "Asks which item: " + record.choices.join(" or ");
    if (record.grade && record.grade !== "correct") note.classList.add("warn");
  } else if (record.grade === "wrong_edit") {
    note.textContent = "Edited before clarification";
    note.classList.add("warn");
  } else if (record.grade && record.grade !== "correct") {
    note.textContent = "Decision differs from the expected edit";
    note.classList.add("warn");
  } else {
    if (record.action === "invalid") {
      note.textContent = "Invalid decision. Draft kept.";
      note.classList.add("warn");
    } else {
      note.textContent = record.action === "edit" ? "Updates the draft" : "Keeps the draft";
    }
  }
  wrapper.replaceChildren(receipt(record.before, record.receipt), note);
}

function show() {
  viewVersion += 1;
  const scenario = data.scenarios[selected];
  const next = turn - 1;
  const nextMessage = scenario.base[turn]?.message;
  for (const [index, button] of [...scenarios.children].entries()) {
    button.setAttribute("aria-pressed", String(index === selected));
  }
  byId("message").textContent = scenario.message;
  byId("reply").hidden = turn < 2;
  byId("reply").textContent = scenario.base.slice(1, turn).map((record) => record.message).join(" · ");
  byId("tuned-heading").textContent = scenario.modelLabel || "Order Edit";
  byId("starting-order").replaceChildren(receipt(scenario.start, scenario.start, false));
  const base = byId("base-result");
  const tuned = byId("tuned-result");
  if (turn === 0) {
    base.replaceChildren(receipt(scenario.start));
    tuned.replaceChildren(receipt(scenario.start));
  } else {
    renderOutcome(base, scenario.base[next]);
    renderOutcome(tuned, scenario.tuned[next]);
  }
  comparison.textContent = turn > 0 ? "Reset comparison" : "Run comparison";
  followUp.hidden = turn === 0 || !nextMessage;
  followUp.textContent = nextMessage ? "Next: " + nextMessage : "";
  byId("live").hidden = !liveAvailable || !!scenario.modelLabel;
  liveMessages = [];
  byId("status").textContent = scenario.note || replayNote;
}

if (data?.scenarios?.length) {
  data.scenarios.forEach((scenario, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = scenario.label;
    button.addEventListener("click", () => { selected = index; turn = 1; show(); });
    scenarios.append(button);
  });
  comparison.addEventListener("click", () => { turn = turn > 0 ? 0 : 1; show(); });
  followUp.addEventListener("click", () => { turn += 1; show(); });
  if (data.dialogueSummary) byId("dialogue-results").textContent = data.dialogueSummary;
  if (data.challengeSummary) byId("challenge-results").textContent = data.challengeSummary;
  turn = 1;
  show();
} else {
  comparison.disabled = true;
  byId("status").textContent = "The recorded evaluation file is unavailable.";
}

const nav = [...document.querySelectorAll("nav a")];
function updateNavigation() {
  for (const link of nav) link.classList.toggle("current", link.hash === (location.hash || "#demo"));
}
window.addEventListener("hashchange", updateNavigation);
updateNavigation();

if (location.protocol !== "file:") {
  fetch("/api/config").then((result) => result.ok ? result.json() : null).then((settings) => {
    liveAvailable = !!settings?.live;
    byId("live").hidden = !liveAvailable || !!data?.scenarios[selected]?.modelLabel;
  }).catch(() => {});
}

byId("live-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = byId("live-message");
  const message = input.value.trim();
  if (!message) return;
  const messages = [...liveMessages, message].slice(0, 2);
  const scenario = selected;
  const version = viewVersion;
  const button = event.submitter;
  button.disabled = true;
  byId("status").textContent = "Waiting for both models…";
  try {
    const response = await fetch("/api/compare", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({scenario, messages}),
    });
    if (!response.ok) throw new Error("Model request failed");
    const result = await response.json();
    if (version !== viewVersion) return;
    liveMessages = messages.length === 2 ? [] : messages;
    byId("message").textContent = messages[0];
    byId("reply").hidden = messages.length < 2;
    byId("reply").textContent = messages[1] || "";
    renderOutcome(byId("base-result"), result.base);
    renderOutcome(byId("tuned-result"), result.tuned);
    followUp.hidden = true;
    input.value = "";
    byId("status").textContent = messages.length === 1
      ? "Live model outputs. Enter a second message to continue this order."
      : "Live model outputs. The next message starts a new order.";
  } catch {
    if (version === viewVersion) {
      byId("status").textContent = "The live model endpoint did not respond. Recorded comparison remains available.";
    }
  } finally {
    button.disabled = false;
  }
});
