import { $, call, el, problem } from "./shared.js";

const when = (iso) => new Date(iso + "Z").toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });

async function load() {
  try {
    const data = await call("/staff/inbox"), waiting = data.requests.filter((r) => !r.done).length;
    problem();
    $("#login").hidden = true;
    $("#inbox").hidden = false;
    $("#count").textContent = waiting === 1 ? "1 customer to phone" : `${waiting} customers to phone`;
    $("#requests").replaceChildren(...(data.requests.length ? data.requests.map((r) => el("article", { className: r.done ? "request done" : "request" },
      el("div", {}, el("strong", {}, r.name), " ", el("a", { href: "tel:" + r.phone }, r.phone), el("p", {}, r.message),
        el("small", {}, `Request ${r.id}, ${when(r.created)}${r.done ? `. Done ${when(r.done)}` : ""}`)),
      r.done ? null : el("button", { "aria-label": `Mark request ${r.id} from ${r.name} as done`, onclick: () => act(() => call(`/staff/requests/${r.id}/done`, {})) }, "Mark as done")))
      : [el("p", { className: "lead" }, "No requests yet.")]));
    $("#gaps").replaceChildren(...(data.gaps.length ? data.gaps.map((g) => el("li", {}, el("span", {}, g.question, el("small", {}, g.times > 1 ? ` asked ${g.times} times` : "")),
      el("button", { className: "link", "aria-label": `Remove: ${g.question}`, onclick: () => act(() => call("/staff/gaps?question=" + encodeURIComponent(g.question), undefined, "DELETE")) }, "Remove")))
      : [el("li", {}, "None yet.")]));
    $("#documents").replaceChildren(...data.documents.map(([name, reviewed]) => el("li", {}, name, el("small", {}, ` reviewed ${reviewed}`))));
  } catch (error) {
    if (error.status === 401) { $("#inbox").hidden = true; $("#login").hidden = false; } else problem(error);
  }
}
async function act(action) { try { await action(); await load(); } catch (error) { problem(error); if (error.status === 401) load(); } }

$("#login").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.target;
  act(async () => { await call("/staff/login", { password: form.password.value }); form.reset(); });
});
$("#logout").addEventListener("click", () => act(() => call("/staff/logout", {})));
setInterval(() => { if (!document.hidden && !$("#inbox").hidden) load(); }, 30000);
load();
