"use strict";

/* Everything lives in this one object and disappears when the tab closes. */
let state = {};
let draft = "";                 // what is in the paste box, kept while moving around
let scene = 0;                  // goes up with every screen, so old timers know to stop
let examples = [];
const main = document.getElementById("main");
const STAGES = ["Paste", "Promise", "Prove", "Results"];
const TITLE = document.title;

/* Animations are on until someone turns them off with the switch at the bottom
   of the page. Only that choice is remembered. */
const chosen = () => { try { return localStorage.getItem("motion"); } catch { return null; } };
const calm = { matches: false };
function setCalm() {
  calm.matches = chosen() === "off";
  document.documentElement.classList.toggle("calm", calm.matches);
  document.getElementById("motion").textContent = calm.matches ? "Turn animations on" : "Turn animations off";
}
document.getElementById("motion").addEventListener("click", () => {
  try { localStorage.setItem("motion", calm.matches ? "on" : "off"); } catch { /* storage is blocked */ }
  setCalm();
});
setCalm();

const flows = typeof document.startViewTransition === "function";
document.documentElement.classList.toggle("flows", flows);

/* ---------------------------------------------------------------- helpers */

/* Build an element. Text is always added as text, never as HTML, so nothing
   in a pasted chat can run on the page. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === false || value === undefined || value === null) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

function svg(tag, props = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const delay = (node, seconds) => { node.style.animationDelay = `${seconds}s`; return node; };
const button = (kind, text, onclick, more = {}) => el("button", { class: kind, type: "button", onclick, ...more }, text);
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const say = (text) => { document.getElementById("live").textContent = text; };

/* Change screens. Parts that share a name in styles.css (the problem card, the
   ring, the steps) move to their new place; everything else fades.
   move: forward, back, step (next question) or still (redraw in place).
   after: runs once the new screen is on the page.
   stage: 0 to 3 during a check, -1 when a check stops, null for the welcome
   page or "about". */
function show(stage, children, { move = "forward", after } = {}) {
  scene += 1;
  const update = () => {
    const page = document.documentElement;
    const hadSheet = main.querySelector(".sheet");
    main.replaceChildren(...children.filter(Boolean));
    main.inert = false;
    page.dataset.move = move;
    page.toggleAttribute("data-morph", Boolean(hadSheet && main.querySelector(".sheet")));
    page.toggleAttribute("data-intro", stage === null);
    page.toggleAttribute("data-about", stage === "about");
    document.title = stage === "about" ? "About Cognition" : TITLE;
    const nav = document.getElementById("nav");
    nav.hidden = stage >= 1;                // a stray click can't lose a student's answers
    nav.querySelector(".go").hidden = stage === 0;     // already on that screen
    nav.querySelectorAll("a:not(.go)").forEach((a) => {
      if (a.dataset.place === (stage === null ? "intro" : stage)) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const stages = document.getElementById("stages");
    stages.hidden = !STAGES[stage];
    stages.replaceChildren(...STAGES.map((name, i) =>
      el("li", { class: i === stage ? "now" : i < stage ? "past" : "", "aria-current": i === stage && "step" },
        el("i", { "aria-hidden": "true" }, i < stage ? icon(TICK) : String(i + 1)),
        el("span", {}, name, i < stage && el("span", { class: "sr" }, " (done)")))));
    if (move === "forward" || move === "back") window.scrollTo(0, 0);
    const heading = main.querySelector("h1, h2");
    if (heading && move !== "still") { heading.tabIndex = -1; heading.focus({ preventScroll: true }); }
    if (after) after();
  };
  if (!flows || calm.matches || move === "still") return update();
  main.inert = true;                        // a double click can't act twice
  const change = document.startViewTransition(update);
  change.ready.catch(() => {});             // skipped by a newer screen: fine
  change.finished.catch(() => {});
}

/* Move the page along, so nobody has to scroll to reach the next thing. */
const follow = (node, block = "nearest") => node.scrollIntoView({ block, behavior: calm.matches ? "auto" : "smooth" });

/* Run a callback the first time a part of the page scrolls into view. */
function whenSeen(node, callback) {
  const watch = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) { watch.disconnect(); callback(); }
  }, { threshold: .3 });
  watch.observe(node);
}

const riseIn = () => main.querySelectorAll(".rise").forEach((n) => whenSeen(n, () => n.classList.add("seen")));

async function post(path, body, seconds = 60) {
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), seconds * 1000);
  try {
    const reply = await fetch(path, {
      method: "POST", signal: abort.signal,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (reply.status === 429) return { ok: false, reason: "busy" };
    if (reply.status === 504) return { ok: false, reason: "slow" };
    return await reply.json();
  } catch {
    if (abort.signal.aborted) return { ok: false, reason: "slow" };
    return { ok: false, reason: navigator.onLine ? "unavailable" : "offline" };
  } finally {
    clearTimeout(timer);
  }
}

const withUnit = (text, step) => {
  if (step.kind === "money") return text.startsWith("-") ? `-$${text.slice(1)}` : `$${text}`;
  if (step.kind === "percent") return `${text}%`;
  return step.unit ? `${text} ${step.unit}` : text;
};

/* The problem as text. With `from`, each new number rolls over from its old one. */
const problemText = (pieces, highlight, from) => el("p", { class: "question" }, pieces.map((p, i) => {
  if (!p.number || !highlight) return p.text;
  const old = from && from[i] && from[i].text !== p.text && !calm.matches ? from[i].text : null;
  if (!old) return el("span", { class: "new" }, p.text);
  const was = el("span", { class: "was", "aria-hidden": "true", onanimationend: () => was.remove() }, old);
  return el("span", { class: "new roll" }, was, el("span", { class: "now" }, p.text));
}));

/* ------------------------------------------------------------ 0. welcome */

// Steps and numbers from a real run of the first example. The score is made up.
const SAMPLE = [
  ["Find how many times the culture must multiply its starting size", true], ["Find how many doublings give that growth factor", false], ["Find the time in hours for those doublings", true],
].map(([title, right], i) => ({ i, title, right, promised: true, flagged: false }));

const sketch = (...parts) => svg("svg", { viewBox: "0 0 120 72", fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" },
  ...parts.map(([d, kind = ""]) => svg("path", { d, class: kind, pathLength: 1 })));

/* The big logo. Leaving this screen, it shrinks into the corner of the page. */
const logo = () => el("h1", { class: "logo" },
  svg("svg", { viewBox: "0 0 32 32", fill: "none", stroke: "currentColor", "stroke-width": 5, "stroke-linecap": "round", "aria-hidden": "true" },
    ...["M18.5 4.7a11.5 11.5 0 0 1 8.8 8.8", "M27.3 18.5a11.5 11.5 0 0 1-8.8 8.8", "M13.5 27.3a11.5 11.5 0 0 1-8.8-8.8", "M4.7 13.5a11.5 11.5 0 0 1 8.8-8.8"]
      .map((d, i) => delay(svg("path", { d, pathLength: 1, class: i === 3 ? "brand-gap" : "" }), .15 + i * .16))),
  "Cognition");

function introScreen(move) {
  state = {};
  const start = () => button("go", "Analyze a chat", () => visit("check"));
  const demo = el("section", { class: "card pad demo", "aria-label": "Example result" },
    el("div", { class: "demo-top" }, el("span", { class: "tag" }, "Example"),
      el("p", { class: "soft" }, "A culture starts with 320 bacteria and doubles every 3 hours. How long until there are 16,640 bacteria?")),
    el("div", { class: "demo-body" }, ring(SAMPLE, true), tracks(SAMPLE, { flags: false, wait: true })),
    el("p", { class: "demo-end" }, "This person thought they could do all 3 steps. They got 2 right, so doublings are what to practice."));
  const how = [
    [sketch(["M14 12h52a5 5 0 0 1 5 5v14a5 5 0 0 1-5 5H28l-9 8v-8h-5a5 5 0 0 1-5-5V17a5 5 0 0 1 5-5z"], ["M20 21h38M20 28h24", "faint"], ["M84 32h20a5 5 0 0 1 5 5v14a5 5 0 0 1-5 5h-2v7l-8-7H62a5 5 0 0 1-5-5v-6"]),
      "Paste", "Copy in a chat where a chatbot helped you with a math problem."],
    [sketch(["M22 10h76a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4H22a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z"], ["M22 42h76a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4H22a4 4 0 0 1-4-4V46a4 4 0 0 1 4-4z"], ["M30 20h34M30 52h26", "faint"], ["M82 20l4 4 7-8M82 52l4 4 7-8"]),
      "Promise", "Pick the steps you think you can do on your own."],
    [sketch(["M60 8a28 28 0 0 1 24.2 14"], ["M86.8 28.500a28 28 0 0 1-14.900 32.900"], ["M66 63.300a28 28 0 0 1-32.800-19.700"], ["M32 35.500a28 28 0 0 1 21-26.600", "faint"], ["M49 36l8 8 14-16"]),
      "Prove", "Solve the problem again with new numbers."],
  ];
  show(null, [
    el("section", { class: "hero" },
      logo(),
      delay(el("p", { class: "tagline in" }, "Know it, or just followed it?"), .12),
      delay(el("p", { class: "in" }, "Did ChatGPT or another chatbot help you solve a math problem? Paste the chat and find out which steps you can do yourself."), .2),
      delay(el("div", { class: "row in" }, start(), button("quiet", "See an example", () => {
        if (examples[0]) draft = examples[0].chat;
        visit("check");
      })), .28)),
    delay(el("div", { class: "in" }, demo), .36),
    el("section", { class: "part" }, el("h2", {}, "How it works"),
      el("ol", { class: "how" }, how.map(([drawing, title, text]) =>
        el("li", { class: "rise" }, drawing, el("h3", {}, title), el("p", { class: "soft" }, text))))),
    el("section", { class: "part closing rise" }, el("h2", {}, "Try it with your own chat"), start()),
  ], {
    move,
    after() {
      const mine = scene;
      riseIn();
      whenSeen(demo.querySelector(".ring"), async () => {
        if (!calm.matches) await pause(500);
        play(demo, SAMPLE, calm.matches ? 0 : 520, () => mine === scene);
      });
    },
  });
}

/* -------------------------------------------------------------- 0. about */

const MISSION = "It's easy to read a chatbot's answer and think you could do it yourself. Cognition helps you find out.";

const FLOW = [
  ["You", "Paste a chat where an SI helped you solve a math problem."],
  ["SI", "Finds each step in the chat."],
  ["Code", "Redoes the math. If the answers don't match, it stops there."],
  ["You", "Pick the steps you think you can do alone."],
  ["You", "Solve the problem again with new numbers."],
];

const ETHICS = [
  ["Privacy", "Emails and phone numbers are hidden, and you see the text before it's sent. We don't save your chat."],
  ["Where it goes", "Through Vercel to Anthropic, whose SI reads it. Anthropic usually deletes it within 30 days and doesn't train on it by default. ",
    el("a", { href: "https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data", rel: "noreferrer", target: "_blank" }, "Anthropic's policy")],
  ["Mistakes", "The SI can misread a chat. You can mark any step that looks wrong."],
  ["Safety", "If a chat suggests someone is in danger, we show help lines instead of a quiz. This check can miss things."],
  ["Limits", "It works on math problems with one number as the answer. You must be 13 or older."],
];

const STACK = [
  ["Claude Haiku 5.5", "Reads the chat"],
  ["Python and Flask", "Run the server and do the math"],
  ["Pydantic", "Checks the format of the SI's reply"],
  ["HTML, CSS and JavaScript", "Make the page"],
  ["Vercel", "Hosts the site"],
];

function aboutScreen(move) {
  state = {};
  const part = (title, ...body) => el("section", { class: "part" }, el("h2", {}, title), ...body);
  const facts = (list) => el("dl", { class: "facts" }, list.map(([title, ...text]) =>
    el("div", { class: "rise" }, el("dt", {}, title), el("dd", { class: "soft" }, text))));
  show("about", [
    el("div", { class: "about-top in" }, el("h1", {}, "About Cognition"),
      el("p", { class: "soft" }, "Made for the Presidential SI Challenge ", el("span", { class: "years" }, "2026 - 2027"))),
    part("Mission Statement", el("p", { class: "mission rise" }, MISSION)),
    part("How it works", el("ol", { class: "flow" }, FLOW.map(([who, text]) =>
      el("li", { class: "rise" }, el("span", { class: `by ${who.toLowerCase()}` }, who), el("p", {}, text))))),
    part("Ethics and Transparency", facts(ETHICS)),
    part("Technology Stack", facts(STACK)),
  ], { move, after: riseIn });
}

/* --------------------------------------------------------------- 1. paste */

function pasteScreen(text = draft, move) {
  state = {};
  draft = text;
  const box = el("textarea", {
    id: "chat", spellcheck: "false", maxlength: 30000, "aria-label": "Your chat",
    placeholder: "Paste the whole chat here, from your question to the final answer.",
  });
  box.value = text;
  const next = button("go", "Check my steps", () => previewScreen(box.value), { disabled: !text.trim() });
  const changed = () => { draft = box.value; next.disabled = !draft.trim(); };
  box.addEventListener("input", changed);

  show(0, [
    el("div", { class: "head in" },
      el("h2", {}, "Paste your chat"),
      el("p", {}, "One math problem, from your question to the final answer.")),
    el("section", { class: "card paste sheet" }, box,
      el("div", { class: "row between" },
        el("span", { class: "small soft" }, "An SI reads your chat and can make mistakes."), next)),
    examples.length > 0 && delay(el("section", { class: "examples in" },
      el("p", { class: "small soft" }, "No chat handy? Try an example."),
      el("div", { class: "chips" }, examples.map((e) => button("chip", e.name, () => {
        box.value = e.chat; changed(); next.focus();
        box.classList.remove("filled"); void box.offsetWidth; box.classList.add("filled");
        box.scrollIntoView({ block: "nearest" });
      })))), .12),
  ], { move });
}

function previewScreen(text, move) {
  const masked = maskText(text.trim());
  const parts = masked.split(/(\[(?:email|link|phone|handle) hidden\])/);
  const hidden = (parts.length - 1) / 2;
  show(0, [
    el("div", { class: "head in" },
      el("h2", {}, "This is exactly what gets sent"),
      el("p", {}, hidden
        ? `We hid ${count(hidden, "contact detail")}. If you see a name or anything else private, go back and remove it.`
        : "If you see a name or anything else private, go back and remove it.")),
    el("section", { class: "card paste sheet" },
      el("div", { class: "sending", tabindex: 0, role: "region", "aria-label": "Text to be sent" },
        parts.map((p, i) => (i % 2 ? el("mark", {}, p) : p))),
      el("div", { class: "row between" },
        button("link", "Go back and edit", () => pasteScreen(text, "back")),
        button("go", "Send it", () => read(masked)))),
  ], { move });
}

async function read(chat) {
  state = { chat };
  const note = el("p", {}, "Finding the steps, then checking the math. This can take up to a minute.");
  show(0, [
    el("div", { class: "head in" }, el("h2", {}, "Reading your chat"), note),
    el("section", { class: "card sheet scan", "aria-hidden": "true" }, el("div", { class: "scan-text" }, chat)),
    el("div", { class: "steps", "aria-hidden": "true" }, [0, 1, 2].map((i) =>
      el("div", { class: "card step ghost" }, delay(el("i"), i * .18), delay(el("i"), i * .18)))),
  ]);
  say("Reading your chat.");
  const mine = state;
  const notes = [
    [15, "Still reading. This one is taking a little longer."],
    [35, "Still working on it. Longer problems can take a minute or two, so keep this page open."],
  ].map(([seconds, text]) => setTimeout(() => { note.textContent = text; say(text); }, seconds * 1000));
  // Saved examples answer at once, so give this screen time to settle first.
  const [data] = await Promise.all([post("/api/split", { chat }, 260), pause(calm.matches ? 0 : 900)]);
  notes.forEach(clearTimeout);
  if (mine !== state) return;               // the student started again
  if (!data.ok) return stoppedScreen(data.reason, data);
  Object.assign(state, data, { promised: data.steps.map(() => null), flagged: data.steps.map(() => false), round: 0 });
  promiseScreen();
}

/* ------------------------------------------------------------- 2. promise */

function promiseScreen() {
  const next = button("go win", "Prove it", () => startRound(), { disabled: true });
  const left = el("p", { class: "small soft" });
  const update = () => {
    const waiting = state.steps.filter((_, i) => state.promised[i] === null && !state.flagged[i]).length;
    const usable = state.flagged.some((f) => !f);
    next.disabled = waiting > 0 || !usable;
    left.classList.toggle("ready", usable && !waiting);
    left.textContent = !usable ? "Every step is marked wrong, so there is nothing to test."
      : waiting ? `${count(waiting, "step")} left to choose` : "Ready when you are.";
  };
  const chosen = (i) => state.promised[i] !== null || state.flagged[i];
  const onward = (i) => {                    // to the next step still waiting, then the button
    const waiting = state.steps.map((_, n) => n).filter((n) => !chosen(n));
    const to = waiting.find((n) => n > i) ?? waiting[0];
    follow(to === undefined ? next : cards[to], "center");
  };
  const cards = state.steps.map((step, i) => {
    const pick = (value, text, kind) => el("label", { class: kind },
      el("input", { type: "radio", name: `step${i}`, onchange: () => { const first = !chosen(i); state.promised[i] = value; update(); if (first) onward(i); } }),
      el("span", {}, text));
    const card = el("li", { class: "card step" },
      el("h3", {}, step.title),
      el("div", { class: "choice", role: "radiogroup", "aria-label": step.title },
        pick(true, "I could do this alone", "yes"), pick(false, "Not sure", "no")),
      flagButton(i, () => { card.classList.toggle("flagged", state.flagged[i]); update(); if (state.flagged[i] && state.promised[i] === null) onward(i); }));
    return card;
  });
  update();
  show(1, [
    el("div", { class: "head in" },
      el("h2", {}, "Which steps could you do alone?"),
      el("p", {}, "Be honest. No chat, no notes, just you.")),
    el("section", { class: "card pad sheet" }, el("span", { class: "label" }, "Your problem"), problemText(state.original)),
    el("ol", { class: "steps" }, cards),
    delay(el("div", { class: "row between in" }, left, next), .3),
  ]);
  say(`Found ${count(state.steps.length, "step")}.`);
}

function flagButton(i, onchange) {
  const words = () => (state.flagged[i] ? "Put this step back" : "This looks wrong");
  const b = button("link", words(), () => {
    state.flagged[i] = !state.flagged[i];
    b.textContent = words();
    b.setAttribute("aria-label", `${words()}: ${state.steps[i].title}`);
    onchange();
  }, { "aria-label": `${words()}: ${state.steps[i].title}` });
  return b;
}

/* --------------------------------------------------------------- 3. prove */

function startRound() {
  state.before = state.round ? state.twins[state.round - 1].text : state.original;
  state.twin = state.twins[state.round];
  state.steps = state.steps.map((s, i) => ({ ...s, title: state.twin.titles[i] }));   // a few mention a number
  state.results = [];
  proveScreen();
}

function proveScreen() {
  const i = state.results.length;
  const step = state.steps[i];
  const input = el("input", { id: "answer", autocomplete: "off", autocapitalize: "off", spellcheck: "false", maxlength: 40, "aria-describedby": "hint" });
  const hint = el("p", { class: "hint", id: "hint" }, step.kind === "count" ? "Type a whole number."
    : step.kind === "money" ? "Round to the nearest cent if you need to."
      : "Fractions are fine. For long decimals, give at least three digits.");
  const submit = el("button", { class: "go", type: "submit" }, "Check");
  const skip = button("link", "I don't know this one", () => send("0", true));
  const form = el("form", { class: "answer", onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) send(input.value.trim()); } },
    el("div", { class: "box" }, step.kind === "money" && el("span", {}, "$"), input,
      (step.kind === "percent" || step.unit) && el("span", {}, step.kind === "percent" ? "%" : step.unit)),
    submit);
  const area = el("div", {}, form, el("div", { class: "row between" }, hint, skip));

  async function send(answer, skipped = false) {
    submit.disabled = skip.disabled = true;
    const mine = state;
    const got = await post("/api/check", { steps: state.steps, values: state.twin.values, index: i, answer });
    if (mine !== state) return;
    if (!got.ok) {
      submit.disabled = skip.disabled = false;
      hint.className = "hint bad";
      hint.textContent = got.reason === "not_a_number" ? "Type just a number, such as 12.5 or 3/4."
        : "That didn't go through. Please try again.";
      say(hint.textContent);
      input.focus();
      return;
    }
    const right = got.right && !skipped;
    state.results.push({ right, value: got.value, typed: skipped ? null : answer });
    const last = state.results.length === state.steps.length;
    const next = button(right || last ? "go win" : "go", last ? "See my results" : "Next step", last ? revealScreen : proveScreen);
    const value = `${got.exact ? "" : "about "}${withUnit(got.value, step)}`;
    area.replaceChildren(el("div", { class: `verdict in${right ? "" : " miss"}` },
      el("div", {}, el("strong", {}, right ? "You did it" : "Not yet"),
        right ? `It's ${value}.` : last ? `It's ${value}.` : `It's ${value}. Use that for the next steps.`), next));
    rail.children[i].className = right ? "done" : "miss";
    say(`${right ? "You did it." : "Not yet."} It's ${value}.`);
    next.focus({ preventScroll: true });
    follow(ask);
  }

  const rail = el("div", { class: "rail", "aria-hidden": "true" }, state.steps.map((_, n) =>
    el("i", { class: n < i ? (state.results[n].right ? "done" : "miss") : n === i ? "now" : "" })));

  /* Keep the question in the same spot, midway between the pinned problem and the
     bottom of the window, as the list of answers above it grows. */
  const glide = () => {
    const sheet = main.querySelector(".sheet");
    const pinned = getComputedStyle(sheet).position === "sticky" ? sheet.offsetHeight + 24 : 24;
    ask.style.scrollMarginTop = `${pinned}px`;
    follow(ask, pinned + ask.offsetHeight + 24 > innerHeight ? "end" : "center");
  };

  const ask = el("section", { class: "card pad ask" },
    el("span", { class: "label" }, `Step ${i + 1} of ${state.steps.length}`),
    el("h2", {}, el("label", { for: "answer" }, step.title)), area);
  show(2, [
    el("section", { class: "card pad sheet stay" },
      el("span", { class: "label" }, "Same problem, new numbers"),
      problemText(state.twin.text, true, i === 0 && state.before)),
    rail,
    i > 0 && el("ul", { class: "so-far", "aria-label": "Your solution so far" }, state.results.map((r, n) =>
      el("li", { class: n === i - 1 ? "drop" : "" }, el("span", {}, state.steps[n].title), el("b", {}, withUnit(r.value, state.steps[n]))))),
    ask,
  ], {
    move: i ? "step" : "forward",
    after() {
      input.focus({ preventScroll: true });
      if (i) glide();
      else ask.scrollIntoView({ block: "nearest" });    // leave the problem in view to read first
    },
  });
}

/* ------------------------------------------------------------- 4. results */

const TICK = "M4 12.5l5 5L20 6.5";
const icon = (d) => svg("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 3.2, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, svg("path", { d }));

const outcome = () => state.steps.map((step, i) => ({
  ...step, i, promised: state.promised[i], flagged: state.flagged[i], ...state.results[i],
}));

/* Fill in a waiting ring and table, one step at a time. */
async function play(root, steps, every, alive) {
  const rows = root.querySelectorAll("tbody tr");
  const total = root.querySelector(".tally");
  let proven = 0;
  for (const [n, step] of steps.entries()) {
    const nodes = rows[n].querySelectorAll(".node");
    rows[n].classList.add("lit");
    if (nodes[0]) nodes[0].classList.remove("wait");
    if (every) await pause(every * .45);
    if (!alive()) return;
    if (nodes[1]) nodes[1].classList.remove("wait");
    const arc = root.querySelector(`.mark[data-step="${step.i}"]`);
    if (arc) arc.classList.add("on");
    if (step.right && !step.flagged) total.textContent = String(proven += 1);
    if (every) await pause(every * .55);
    if (!alive()) return;
  }
}

/* The results are known by now. This shows them step by step, and any click
   or key moves straight on. */
function revealScreen() {
  if (calm.matches) return resultsScreen();
  const steps = outcome();
  const used = steps.filter((s) => !s.flagged);
  if (!used.length) return resultsScreen();
  const stage = el("div", { class: "reveal" },
    el("h2", { class: "in" }, "Putting it together"),
    ring(used, true),
    el("section", { class: "card pad board" }, tracks(steps, { flags: false, wait: true })),
    el("p", { class: "small soft" }, "Click or press any key to skip"));
  show(3, [stage], {
    async after() {
      const mine = scene;
      const alive = () => mine === scene;
      const leaving = new AbortController();
      const finish = () => { leaving.abort(); if (alive()) resultsScreen(); };
      const key = (e) => {
        if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || ["Tab", "Shift"].includes(e.key)) return;
        e.preventDefault();
        finish();
      };
      await pause(450);
      if (!alive()) return;
      document.addEventListener("keydown", key, { signal: leaving.signal });
      main.addEventListener("click", finish, { signal: leaving.signal });
      await play(stage, steps, 1600 / steps.length, alive);
      await pause(450);
      finish();
    },
  });
}

function resultsScreen(redraw) {
  const steps = outcome();
  const used = steps.filter((s) => !s.flagged);
  const proven = used.filter((s) => s.right);
  const promised = used.filter((s) => s.promised);
  const broken = promised.filter((s) => !s.right);
  const surprise = used.filter((s) => s.right && !s.promised);
  const practice = broken[0] || used.find((s) => !s.right);

  const headline = !used.length ? "Nothing left to count"
    : !practice ? "You proved every step"
      : broken.length ? `${broken.length === 1 ? "One step" : `${broken.length} steps`} you only thought you knew`
        : "You knew what you didn't know";
  const more = surprise.length ? ` You also proved ${count(surprise.length, "step")} you weren't sure about.` : "";

  show(3, [
    el("div", { class: "stack results" },
      el("section", { class: `card pad overview${used.length && !practice ? " won" : ""}` }, ring(used),
        delay(el("div", { class: "summary in" }, el("h2", {}, headline),
          el("p", {}, `You promised ${promised.length} and proved ${proven.length} of ${used.length}.${more}`)), .12)),
      practice && practiceCard(practice),
      el("section", { class: "card pad board" }, el("h3", {}, "Promised and proven"), tracks(steps),
        el("p", { class: "legend small soft" }, "A dashed circle means not yet. A question mark means you weren't sure.")),
      whoCard(used),
      delay(el("div", { class: "row in" },
        state.round + 1 < state.twins.length
          && button("go", "Try new numbers", () => { state.round += 1; startRound(); }),
        button("quiet", "Check another chat", () => pasteScreen("", "back"))), .4),
      el("p", { class: "small soft" }, "Practice only, not for real doses, measurements or building work.")),
  ], { move: redraw === true ? "still" : "forward" });
  say(`${headline}. You proved ${proven.length} of ${used.length} steps.`);
}

/* One arc per step: thick when proven, thin and red when not yet.
   With `wait`, the arcs stay empty until play() fills them. */
function ring(steps, wait = false) {
  const drawing = svg("svg", { viewBox: "0 0 200 200", "aria-hidden": "true" });
  const slot = (Math.PI * 2) / Math.max(steps.length, 1);
  const point = (a) => `${(100 + 86 * Math.cos(a)).toFixed(2)} ${(100 + 86 * Math.sin(a)).toFixed(2)}`;
  steps.forEach((step, n) => {
    const from = n * slot + .11;
    const to = (n + 1) * slot - .11;
    const d = `M${point(from)}A86 86 0 ${to - from > Math.PI ? 1 : 0} 1 ${point(to)}`;
    drawing.append(svg("path", { d, class: "bed" }),
      svg("path", { d, class: `mark ${step.right ? "fill" : "gap"}${wait ? "" : " on"}`, pathLength: 1, "data-step": step.i }));
  });
  const total = wait ? 0 : steps.filter((s) => s.right).length;
  return el("div", { class: "ring" }, drawing,
    el("div", {}, el("span", { class: "big" }, el("span", { class: "tally" }, String(total)), " ", el("small", {}, `of ${steps.length}`)),
      el("span", { class: "soft" }, "steps proven")));
}

function tracks(steps, { flags = true, wait = false } = {}) {
  const node = (kind, words, mark) => el("span", { class: `node ${kind}${wait ? " wait" : ""}` }, mark, el("span", { class: "sr" }, words));
  const redraw = (i) => {
    resultsScreen(true);
    main.querySelectorAll("tbody .link")[i].focus({ preventScroll: true });
  };
  return el("table", {},
    el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Step"), el("th", { scope: "col" }, "Promised"), el("th", { scope: "col" }, "Proven"))),
    el("tbody", {}, steps.map((s, i) =>
      el("tr", { class: `${wait ? "" : "lit "}${s.flagged ? "flagged" : s.promised && !s.right ? "mismatch" : ""}` },
        el("th", { scope: "row" }, el("span", { class: "name" }, s.title), flags && flagButton(s.i, () => redraw(i))),
        el("td", {}, s.flagged ? "Left out" : s.promised ? node("promise", "Promised", icon(TICK)) : node("unsure", "Not sure", el("span", { "aria-hidden": "true" }, "?"))),
        el("td", {}, s.flagged ? "Left out" : s.right ? node("yes", "Proven", icon(TICK)) : node("miss", "Not yet"))))));
}

function practiceCard(step) {
  const who = { si: "Where the SI did it in your chat", student: "What you wrote in your chat", unclear: "From your chat" }[step.done_by];
  return delay(el("section", { class: "card pad next in" },
    el("span", { class: "label" }, "Practice this next"), el("h2", {}, step.title),
    el("div", { class: "pair" },
      step.typed !== null && el("div", {}, el("span", { class: "small soft" }, "You wrote"), el("b", { class: "off" }, withUnit(step.typed.replace(/^\$|%$/g, ""), step))),
      el("div", {}, el("span", { class: "small soft" }, "It should be"), el("b", { class: "true" }, withUnit(step.value, step)))),
    step.evidence && el("blockquote", {}, el("span", {}, who), `“${step.evidence}”`)), .15);
}

function whoCard(steps) {
  const names = { student: "You", si: "The SI", unclear: "Unclear" };
  const groups = Object.keys(names).map((k) => [k, steps.filter((s) => s.done_by === k).length]).filter(([, n]) => n);
  if (!groups.length) return null;
  return delay(el("section", { class: "card pad in" }, el("h3", {}, "Who did each step in the chat"),
    el("ol", { class: "who" }, steps.map((s, n) => delay(el("li", { class: s.done_by, title: s.title },
      el("span", { "aria-hidden": "true" }, String(s.i + 1)), el("span", { class: "sr" }, `${s.title}: ${names[s.done_by]}`)), .35 + n * .07))),
    el("ul", { class: "key" }, groups.map(([k, n]) => el("li", {}, el("i", { class: k }), `${names[k]}: ${count(n, "step")}`)))), .32);
}

/* ------------------------------------------------------------- 5. stopped */

const REASONS = {
  not_math: ["This doesn't look like a math problem we can check", "Cognition works on problems with one number as the answer. It can't check essays, reading questions, or answers that are an expression or a graph."],
  no_clear_answer: ["We couldn't find one final answer", "Paste one problem at a time, with the chat's final number. If the question has a figure or table, describe it in words."],
  answer: ["This chat's answer looks wrong", "We could have misread it, so work it out another way before you trust either number. We won't quiz you until they match."],
  numbers: ["We may have misread the numbers", "Some numbers we found weren't in your chat, so we stopped. Try pasting the whole chat again."],
  steps: ["This problem doesn't split into steps well", "Cognition needs 2 to 8 steps. Try a problem with a little more, or a little less, to it."],
  formula: ["We couldn't follow the math", "We weren't sure enough about the steps to test you on them. Try another problem."],
  no_twin: ["We couldn't make a fair version of this problem", "New numbers kept breaking the story. Try another problem."],
  too_big: ["That chat is too long", "Paste only the part about one problem."],
  busy: ["Lots of people are checking steps right now", "Wait a minute, then try again."],
  offline: ["You're offline", "Reconnect, then try again. Your chat is still here."],
  setup: ["Cognition isn't connected to its SI yet", "The site's owner needs to check the API key. The examples work without it."],
  slow: ["This one took too long", "Your chat is still here, so you can try again. Pasting only the part about one problem can help."],
  unavailable: ["That didn't work", "Something went wrong on our side. Your chat is still here, so you can try again."],
};
REASONS.template = REASONS.unreadable = REASONS.bad_request = REASONS.empty = REASONS.formula;
const CAN_RETRY = ["busy", "offline", "slow", "unavailable", "unreadable", "formula", "template"];

function stoppedScreen(reason, data = {}) {
  if (reason === "needs_support") return supportScreen();
  const [title, text] = REASONS[reason] || REASONS.unavailable;
  const chat = state.chat;
  const [theirs, ours] = [data.theirs, data.ours].map((n) => n && withUnit(n, data));
  const different = reason === "answer" && theirs && ours && theirs !== ours;
  show(-1, [el("section", { class: "card pad stop in" }, el("h2", {}, title),
    different && el("div", { class: "pair versus" },
      el("div", {}, el("span", { class: "small soft" }, "The chat ends with"), el("b", {}, theirs)),
      el("div", {}, el("span", { class: "small soft" }, "We got"), el("b", {}, ours))),
    el("p", {}, text),
    el("div", { class: "row" },
      CAN_RETRY.includes(reason) && button("go", "Try again", () => read(chat)),
      button(CAN_RETRY.includes(reason) ? "quiet" : "go", "Edit my chat", () => pasteScreen(chat, "back"))))]);
  say(different ? `${title}. The chat ends with ${theirs}. We got ${ours}.` : title);
}

function supportScreen() {
  show(-1, [el("section", { class: "card pad stop in" },
    el("h2", {}, "The math can wait"),
    el("p", {}, "Something in your chat made us think you might be having a hard time or might not be safe. You deserve help from a person. Please talk to an adult you trust, such as a parent, teacher or school counselor."),
    el("ul", { class: "help" },
      el("li", {}, "In the U.S., call or text ", el("a", { href: "tel:988" }, "988"), " for the Suicide & Crisis Lifeline. It's free and open all day and night."),
      el("li", {}, "Somewhere else? ", el("a", { href: "https://findahelpline.com", rel: "noreferrer", target: "_blank" }, "findahelpline.com"), " lists free lines by country."),
      el("li", {}, "If you're in danger right now, call your local emergency number.")),
    el("div", { class: "row" }, button("quiet", "Back to the start", () => pasteScreen("", "back"))))]);
}

/* ------------------------------------------------------------------ start */

/* Three addresses: / is the welcome page, /#about explains it, /#check is the app. */
const route = (move) => (location.hash === "#check" ? pasteScreen(draft, move)
  : location.hash === "#about" ? aboutScreen(move) : introScreen(move));

function visit(place) {
  const to = place === "intro" ? "" : `#${place}`;
  if (location.hash === to && place !== "check") {   // already here
    return window.scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" });
  }
  history.pushState(null, "", to || location.pathname);
  route(to ? "forward" : "back");
}

history.scrollRestoration = "manual";
window.addEventListener("popstate", () => route(location.hash ? "forward" : "back"));
document.getElementById("home").addEventListener("click", () => visit("intro"));
document.getElementById("nav").addEventListener("click", (e) => {
  const link = e.target.closest("a");
  if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;   // let it open a new tab
  e.preventDefault();
  visit(link.dataset.place);
});
fetch("/examples.json").then((r) => r.json()).then((list) => { examples = list; }).catch(() => {}).finally(() => route("still"));
