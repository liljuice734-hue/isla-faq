export const $ = (selector) => document.querySelector(selector);

// Everything people type is added as text, never as HTML.
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name in node) node[name] = value;
    else node.setAttribute(name, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== ""));
  return node;
}

export async function call(path, body, method = body === undefined ? "GET" : "POST") {
  let reply;
  try {
    reply = await fetch("/api" + path, body === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The assistant is not answering. Check your connection and try again."); }
  if (reply.status === 204) return null;
  const data = await reply.json().catch(() => null);
  if (!reply.ok) {
    const detail = data?.detail;
    throw Object.assign(new Error(Array.isArray(detail) ? String(detail[0]?.msg).replace("Value error, ", "") : detail || "Something went wrong. Please try again."), { status: reply.status });
  }
  return data;
}

export function problem(error) {
  $("#problem").textContent = error?.message ?? "";
  $("#problem").hidden = !error;
}
