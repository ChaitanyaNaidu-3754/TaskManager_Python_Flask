"use strict";
const $ = (id) => document.getElementById(id);
const statuses = { pending: "Pending", in_progress: "In progress", completed: "Completed" };
let tasks = [], filter = "all", busy = false, loaded = false;

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body ? {"Content-Type": "application/json"} : {}), ...options.headers },
  });
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
function notify(message, isError = false) {
  $("notice").textContent = message;
  $("notice").classList.toggle("error", isError);
  $("notice").hidden = !message;
}
function render() {
  $("total").textContent = loaded ? tasks.length : "—";
  Object.keys(statuses).forEach(s => {
    $(s).textContent = loaded ? tasks.filter(t => t.status === s).length : "—";
  });
  const query = $("search").value.trim().toLowerCase();
  const visible = tasks.filter(t => (filter === "all" || t.status === filter) && t.title.toLowerCase().includes(query));
  $("count").textContent = loaded ? "(" + visible.length + ")" : "";
  $("task-list").replaceChildren();
  $("table-wrap").hidden = visible.length === 0;
  $("empty").hidden = visible.length !== 0;
  $("empty-title").textContent = !loaded ? "Tasks unavailable" : tasks.length === 0 ? "No tasks yet" : "No matching tasks";
  $("empty-description").textContent = !loaded ? "Try refreshing the dashboard." : tasks.length === 0 ? "Create your first task using the form above." : "Try a different filter or search.";
  for (const task of visible) {
    const row = document.createElement("tr");
    const titleCell = document.createElement("td");
    const title = document.createElement("span");
    title.className = "task-title";
    title.textContent = task.title;
    const id = document.createElement("span");
    id.className = "task-id";
    id.textContent = "#" + task.id;
    titleCell.append(title, id);
    const statusCell = document.createElement("td");
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Status for task " + task.id);
    for (const [value,label] of Object.entries(statuses)) {
      const option = document.createElement("option");
      option.value = value; option.textContent = label; select.append(option);
    }
    select.value = task.status;
    select.disabled = busy;
    select.addEventListener("change", () => mutate(
      () => api("/tasks/" + task.id, {method:"PATCH", body: JSON.stringify({status: select.value})}),
      "Task status updated."
    ));
    statusCell.append(select);
    const actionCell = document.createElement("td");
    const remove = document.createElement("button");
    remove.type = "button"; remove.className = "delete"; remove.textContent = "Delete";
    remove.setAttribute("aria-label", "Delete task " + task.id);
    remove.disabled = busy;
    remove.addEventListener("click", () => {
      if (window.confirm("Delete task #" + task.id + "?")) {
        mutate(() => api("/tasks/" + task.id, {method:"DELETE"}), "Task deleted.");
      }
    });
    actionCell.append(remove);
    row.append(titleCell,statusCell,actionCell); $("task-list").append(row);
  }
}
function setBusy(value) {
  busy = value;
  $("create-button").disabled = value;
  $("refresh").disabled = value;
  document.querySelectorAll("#task-list button,#task-list select").forEach(el => el.disabled = value);
}
async function load() {
  tasks = await api("/tasks");
  loaded = true;
  render();
}
async function mutate(operation, message, after) {
  if (busy) return;
  setBusy(true); notify("");
  try {
    await operation();
    if (after) after();
    try { await load(); notify(message); }
    catch (e) { loaded = false; tasks = []; render(); notify(message + " Refresh failed: " + e.message, true); }
  } catch (e) { notify(e.message, true); render(); }
  finally { setBusy(false); }
}
async function refresh() {
  if (busy) return;
  setBusy(true); notify("");
  try { await load(); }
  catch (e) { loaded = false; tasks = []; render(); notify(e.message, true); }
  finally { setBusy(false); }
}
$("create-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const title = $("title").value.trim();
  if (!title) { notify("Enter a task title.", true); $("title").focus(); return; }
  mutate(() => api("/tasks", {method:"POST",body:JSON.stringify({title})}), "Task created.", () => {
    $("title").value = ""; $("title").focus();
  });
});
$("refresh").addEventListener("click", refresh);
$("search").addEventListener("input", render);
document.querySelectorAll("[data-filter]").forEach(button => {
  button.addEventListener("click", () => {
    filter = button.dataset.filter;
    document.querySelectorAll("[data-filter]").forEach(b => b.setAttribute("aria-pressed", String(b === button)));
    render();
  });
});
refresh();
