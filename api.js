const BASE = "/api";

async function json(res) {
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json();
}

export async function analyzeCode(code, language, filename = "untitled") {
  const res = await fetch(`${BASE}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, language, filename }),
  });
  return json(res);
}

export async function analyzeBatch(files) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  const res = await fetch(`${BASE}/analyze/batch`, { method: "POST", body: form });
  return json(res);
}

export async function getHistory() {
  const res = await fetch(`${BASE}/history`);
  return json(res);
}

export async function getHistoryDetail(id) {
  const res = await fetch(`${BASE}/history/${id}`);
  return json(res);
}

export async function clearHistory() {
  const res = await fetch(`${BASE}/history`, { method: "DELETE" });
  return json(res);
}

export function exportJsonUrl(id) {
  return `${BASE}/export/${id}/json`;
}

export function exportCsvUrl(id) {
  return `${BASE}/export/${id}/csv`;
}

export async function checkHealth() {
  try {
    const res = await fetch(`${BASE}/health`);
    return res.ok;
  } catch {
    return false;
  }
}
