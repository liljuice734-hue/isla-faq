import { $, call, el, problem } from "./shared.js";

let lastQuestion = "";
const log = $("#log");

function add(who, ...content) {
  const node = el("div", { className: "message " + who }, el("span", { className: "hidden" }, who === "you" ? "You: " : "Assistant: "), ...content);
  log.append(node);
  log.scrollTop = who === "you" ? log.scrollHeight : Math.min(log.scrollHeight, node.offsetTop - 60);
  return node;
}

function showTopic(topic) {
  const reviewed = new Date(topic.reviewed + "T00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const node = add("them", el("strong", {}, topic.title), el("p", {}, topic.answer), el("small", {}, `From “${topic.document}”, reviewed ${reviewed}`),
    el("div", { className: "actions" }, el("button", { onclick: () => { node.querySelector(".actions").remove(); person("Tell us what you need and a member of staff will phone you."); } }, "This doesn't answer my question")));
}

async function openTopic(id, title) {
  problem();
  add("you", title);
  lastQuestion = title;
  try { showTopic(await call("/topics/" + id)); } catch (error) { problem(error); }
}

const reasons = {
  person: "Of course. Leave your details and a member of staff will phone you.",
  record: "I can't look up orders, deliveries or refunds. Leave your details and a member of staff will check for you.",
  no_match: "I don't have an approved answer to that, so I won't guess. A member of staff can help you.",
};

function person(text) {
  log.querySelectorAll("form").forEach((f) => f.closest(".message").remove());
  const form = el("form", { className: "handover", onsubmit: send },
    el("label", {}, "Your name", el("input", { name: "name", required: true, minLength: 2, maxLength: 80, autocomplete: "name" })),
    el("label", {}, "Mobile number", el("input", { name: "phone", type: "tel", required: true, placeholder: "097 000 0000", autocomplete: "tel" })),
    el("label", {}, "What do you need?", el("textarea", { name: "message", required: true, minLength: 2, maxLength: 1000, rows: 2, value: lastQuestion })),
    el("p", { className: "bad", role: "alert", hidden: true }),
    el("button", { className: "main" }, "Ask staff to phone me"));
  const node = add("them", el("p", {}, text), form);
  async function send(event) {
    event.preventDefault();
    const button = form.querySelector("button"), bad = form.querySelector(".bad");
    button.disabled = true;
    try {
      const { number } = await call("/requests", Object.fromEntries(new FormData(form)));
      node.remove();
      add("them", el("p", {}, `Thank you. Your request is number ${number}. A member of staff will phone you during opening hours.`));
      $("#question").focus();
    } catch (error) { bad.textContent = error.message; bad.hidden = false; button.disabled = false; }
  }
}

$("#ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#question"), question = input.value.trim(), button = $("#ask button");
  if (question.length < 2 || button.disabled) return;
  problem();
  button.disabled = true;
  try {
    const reply = await call("/ask", { question });
    lastQuestion = question;
    input.value = "";
    add("you", question);
    if (reply.kind === "answer") showTopic(reply.topic);
    else if (reply.kind === "choices") {
      const node = add("them", el("p", {}, "I'm not sure which you mean. Is it one of these?"), el("div", { className: "actions" },
        ...reply.choices.map((c) => el("button", { onclick: () => { node.querySelector(".actions").remove(); openTopic(c.id, c.title); } }, c.title)),
        el("button", { onclick: () => { node.querySelector(".actions").remove(); person(reasons.no_match); } }, "None of these")));
    } else person(reasons[reply.reason]);
  } catch (error) { problem(error); } finally { button.disabled = false; input.focus({ preventScroll: true }); }
});

call("/topics").then((topics) => {
  const groups = Map.groupBy(topics, (t) => t.document);
  $("#topics").replaceChildren(...[...groups].map(([name, items], i) => el("details", { open: i === 0 }, el("summary", {}, name),
    ...items.map((t) => el("button", { className: "link", onclick: () => openTopic(t.id, t.title) }, t.title)))));
}).catch(problem);
add("them", el("p", {}, "Hello. What would you like to know?"));
