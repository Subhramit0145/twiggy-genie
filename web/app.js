const $ = (id) => document.getElementById(id),
  el = (tag, cls = "", text = "") =>
    Object.assign(document.createElement(tag), {
      className: cls,
      textContent: text,
    });
const icons = {
  spark: "M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3 M19 2V8M16 5H22",
  shop: "M4 12V21H20V12M2 9L5 3H19L22 9Q20 14 17 10Q14 14 12 10Q9 14 7 10Q4 14 2 9M9 21V15H15V21",
  clock: "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 7V12L16 14",
  bag: "M5 7H19L21 21H3ZM9 9V5A3 3 0 0 1 15 5V9",
  users:
    "M11 8A4 4 0 1 1 3 8A4 4 0 1 1 11 8M1 20Q1 14 7 14T14 20M16 4Q22 8 16 12M17 15Q22 15 22 20",
  pin: "M12 22Q4 14 4 9A8 8 0 0 1 20 9Q20 14 12 22M15 9A3 3 0 1 1 9 9A3 3 0 1 1 15 9",
  arrow: "M12 20V4M5 11L12 4L19 11",
  mic: "M9 5A3 3 0 0 1 15 5V12A3 3 0 0 1 9 12ZM5 11A7 7 0 0 0 19 11M12 19V22",
  sound: "M3 9H7L12 5V19L7 15H3ZM16 9Q19 12 16 15M19 5Q25 12 19 19",
  shield: "M12 2L21 6Q21 18 12 22Q3 18 3 6ZM8 12L11 15L16 9",
};
for (const i of document.querySelectorAll("i"))
  i.innerHTML =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"><path d="' +
    icons[i.dataset.i] +
    '"/></svg>';
const svg = (box, s, w = 3) =>
  '<svg viewBox="' +
  box +
  '" stroke="#251c3d" stroke-width="' +
  w +
  '" stroke-linecap="round" stroke-linejoin="round" fill="none">' +
  s +
  "</svg>";
const star = (x, y, z = 1) =>
  '<path transform="translate(' +
  x +
  " " +
  y +
  ") scale(" +
  z +
  ')" fill="#ffcf48" d="M0 -16Q1 -2 13 0Q1 2 0 16Q-2 2 -13 0Q-2 -2 0 -16Z"/>';
const face =
  '<g fill="#251c3d"><ellipse cx="85" cy="82" rx="3" ry="6"/><ellipse cx="126" cy="82" rx="3" ry="6"/></g><path d="M96 89Q105 102 115 89"/><g fill="#ff9d82" stroke="none"><ellipse cx="74" cy="92" rx="8" ry="4"/><ellipse cx="136" cy="92" rx="8" ry="4"/></g>';
const genie =
  '<g transform="rotate(-6 105 85)"><path fill="#ffbf38" d="M50 109Q11 68 52 89M157 96Q193 56 176 101L161 114"/><path fill="#ffda62" d="M48 108Q34 63 77 45Q104 34 100 12Q125 19 127 43Q169 54 160 109Z"/><path stroke="#fff4b7" stroke-width="6" d="M58 73Q62 64 74 59"/>' +
  face +
  '<path fill="#6941ea" d="M45 109H165Q152 156 105 156Q58 156 45 109Z"/><rect x="39" y="103" width="132" height="13" rx="6" fill="#a68aff"/><path d="M78 151H132L127 160H83Z" fill="#9877ff"/>' +
  star(106, 134, 0.73) +
  "</g>";
$("logo").innerHTML = svg("28 8 156 162", genie, 6);
$("hero").innerHTML = svg(
  "-32 0 275 178",
  '<ellipse fill="#e8e2f7" stroke="none" cx="106" cy="166" rx="68" ry="6"/>' +
    star(21, 57) +
    star(183, 28, 0.82) +
    star(201, 118, 0.68) +
    '<path d="M16 114l-10 5M22 122l-5 9M152 27l5 -10M161 35l8 -6" stroke="#7954e8" stroke-width="4"/>' +
    genie,
  3.8,
);
const bag = svg(
  "0 0 210 170",
  '<ellipse stroke="none" fill="#f1eef9" cx="104" cy="145" rx="77" ry="8"/>' +
    star(31, 83, 0.7) +
    star(174, 42, 0.85) +
    '<g transform="rotate(6 105 85)"><path fill="#cab9ff" d="M60 46H153L169 140H56Z"/><path fill="#e6deff" d="M57 46H142L150 140H44Z"/><path d="M81 54V35A19 19 0 0 1 119 35V54"/><g transform="translate(-7 7)">' +
    face +
    "</g></g>",
  3.6,
);
const art = [
  '<path fill="#ff6544" d="M8 49Q31 43 36 18C39 4 61 15 54 30Q40 57 8 49Z"/><path fill="#68c283" d="M35 18Q36 9 43 10L41 3L46 2L48 11Q56 10 56 23L46 18L42 22Z"/><path stroke="#ffd7ae" d="M43 26L38 33"/>',
  '<circle fill="#65c49c" cx="32" cy="35" r="24"/><circle fill="#fffcee" cx="32" cy="35" r="18"/><path d="M32 22V35L43 39M32 11V5M25 4H39M51 18L56 13M53 10L59 16"/>',
  '<path fill="#ffcf71" d="M5 32H59Q54 57 32 57Q10 57 5 32Z"/><path fill="#fff9e5" d="M8 32Q7 22 17 21Q21 10 32 16Q46 6 50 22Q58 21 57 32Z"/><path d="M21 25l3 -2M35 21l4 2M38 30L55 3M44 30L62 10"/>',
];
let token = localStorage.twiggy,
  profile,
  email,
  busy = false,
  reading = false,
  revision = "",
  seen = {},
  latest,
  invite = location.hash.slice(1),
  timer;
function notify(s) {
  let box = $("toast");
  ($("modal").open ? $("modal") : document.body).append(box);
  box.textContent = s;
  clearTimeout(timer);
  timer = setTimeout(() => (box.textContent = ""), 4200);
}
window.onunhandledrejection = (e) => notify(e.reason.message);
async function request(path, body, method = body ? "POST" : "GET", signal) {
  const r = await fetch("/api/" + path, {
    method,
    signal,
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const content = r.headers.get("Content-Type") || "";
  const expected = ["live", "chat"].includes(path) ? "text/event-stream" : "application/json";
  if ([502, 503, 504].includes(r.status) || (r.ok && !content.includes(expected))) {
    const msg = method === "GET"
      ? "Genie is reconnecting. Please try again shortly."
      : "The server didn’t confirm this request. Check your cart and Orders before trying again.";
    throw Object.assign(new Error(msg), { status: r.status, temporary: true });
  }
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw Object.assign(new Error(
      typeof err.detail === "string"
        ? err.detail
        : err.detail?.[0]?.msg || "Check the details and try again.",
    ), {status: r.status});
  }
  return r;
}
const api = async (...args) => (await request(...args)).json();
const tool = (name, args = {}) => api("tools/" + name, args);
function button(label, fn, cls = "") {
  let b = el("button", cls, label);
  b.onclick = fn;
  return b;
}
function modal(title) {
  $("title").textContent = title;
  $("body").replaceChildren();
  $("modal").showModal();
  return $("body");
}
$("close").onclick = () => $("modal").close();
function settings(mode = "profile") {
  const login = mode === "login",
    account = mode !== "profile";
  const box = modal(
    login ? "Welcome back" : account ? "Create account" : "Your profile",
  );
  const form = el("form");
  box.append(form);
  function field(name, title, value, type = "text", choices) {
    const label = el("label", "", title),
      input = el(choices ? "select" : "input");
    if (choices) for (let v of choices) input.add(new Option(v, v));
    else input.type = type;
    input.name = name;
    input.value = value ?? "";
    input.required = !["allergens", "lat", "lng"].includes(name);
    if (type === "password") input.minLength = 8;
    if (type === "number") input.step = name === "budget" ? 1 : "any";
    label.append(input);
    form.append(label);
  }
  if (account) {
    field("email", "Email", "", "email");
    field("password", "Password · 8+ characters", "", "password");
  }
  if (!login) {
    field("city", "City", profile.city, "", [
      "Bengaluru",
      "Mumbai",
      "Delhi",
      "Chennai",
      "Pune",
      "Hyderabad",
    ]);
    field("address", "Delivery address", profile.address);
    field("diet", "Diet", profile.diet, "", [
      "veg",
      "jain",
      "eggetarian",
      "nonveg",
    ]);
    field(
      "allergens",
      "Allergens, comma separated · peanut, tree_nut, soy, egg, gluten, dairy, shellfish, fish",
      profile.allergens.join(", "),
    );
    field("budget", "Order limit (₹)", profile.budget, "number");
    field(
      "lat",
      "Latitude · optional, defaults to city centre",
      profile.lat,
      "number",
    );
    field("lng", "Longitude · optional", profile.lng, "number");
  }
  form.append(
    el(
      "button",
      "primary",
      login ? "Sign in" : account ? "Sign up" : "Save preferences",
    ),
  );
  form.onsubmit = async (e) => {
    e.preventDefault();
    const { email, password, ...p } = Object.fromEntries(new FormData(form));
    if (!login) {
      p.allergens = p.allergens
        .split(",")
        .map((v) => v.trim())
        .filter(Boolean);
      p.budget = +p.budget;
      for (let k of ["lat", "lng"]) p[k] = p[k] === "" ? null : +p[k];
    }
    if (account) {
      const result = await api(mode, {
        email,
        password,
        ...(login ? {} : { profile: p }),
      });
      await api("logout", {});
      localStorage.twiggy = result.token;
    } else await api("profile", p, "PUT");
    location.reload();
  };
  if (!account)
    box.append(
      el(
        "p",
        "",
        email || "Guest session · signing in starts a separate cart.",
      ),
    );
  if (!email)
    box.append(
      button(login ? "Create an account" : "Sign in", () =>
        settings(login ? "signup" : "login"),
      ),
      ...(account
        ? []
        : [button("Create an account", () => settings("signup"))]),
    );
  else
    box.append(
      button("Sign out", async () => {
        await api("logout", {});
        localStorage.removeItem("twiggy");
        location.reload();
      }),
    );
}
$("edit").onclick = $("profile").onclick = () => settings();
$("mobile").onclick = () =>
  document.querySelector("aside").classList.toggle("open");
function tab(id) {
  document.querySelector("aside").classList.remove("open");
  for (let b of document.querySelectorAll("[data-tab]")) {
    const match = b.dataset.tab === id;
    b.classList.toggle("active", match);
    $(b.dataset.tab).hidden = !match;
  }
  if (id === "explore") browse();
}
for (let b of document.querySelectorAll("[data-tab]"))
  b.onclick = () => tab(b.dataset.tab);
function render(q) {
  latest = q;
  let count = q.items.reduce((s, i) => s + i.quantity, 0);
  $("count").textContent = count;
  $("mobile").textContent = "Cart · " + count;
  const c = $("cart");
  c.replaceChildren();
  if (!count) {
    let blank = el("div", "empty");
    blank.innerHTML =
      bag +
      "<h3>Your cart is empty</h3><p>Ask Genie for a suggestion or explore nearby kitchens.</p>";
    c.append(blank);
    return;
  }
  c.append(el("h3", "", q.restaurant));
  for (let i of q.items) {
    const row = el("div", "item"),
      col = el("div");
    col.append(
      el("b", "", i.name),
      el(
        "div",
        "meta",
        i.veg_type +
          " · Spice " +
          i.spice_level +
          "/5 · " +
          (i.allergens.join(", ") || "No listed allergens"),
      ),
    );
    const controls = el("div", "row");
    const set = async (n) =>
      render(
        await tool("add_to_cart", {
          dish_id: i.id,
          quantity: n,
          action: n ? "set" : "remove",
        }),
      );
    controls.append(
      button("−", () => set(i.quantity - 1)),
      el("b", "", String(i.quantity)),
      button("+", () => set(i.quantity + 1)),
    );
    col.append(controls);
    row.append(col, el("b", "", "₹" + i.quantity * i.price));
    c.append(row);
  }
  c.append(
    el("h3", "", "Total · ₹" + q.total),
    el(
      "p",
      "",
      q.eta_minutes +
        " min delivery · ₹" +
        (q.budget - q.total) +
        " left in budget",
    ),
    button("Review with Genie", () => ask("Review cart"), "primary"),
    button("Clear cart", () => ask("Clear cart")),
  );
}
function historyRows(rows) {
  const h = $("history");
  h.replaceChildren();
  if (!rows.length) h.append(el("p", "", "Your orders will appear here."));
  for (let o of rows) {
    const a = el("article");
    a.append(
      el("b", "", o.status.replaceAll("_", " ") + " · ₹" + o.cart.total),
      el(
        "p",
        "",
        o.cart.items.map((i) => i.quantity + " × " + i.name).join(", "),
      ),
      el(
        "div",
        "meta",
        o.order_id + " · " + new Date(o.created * 1000).toLocaleString(),
      ),
    );
    if (["PLACED", "ACCEPTED"].includes(o.status))
      a.append(
        button("Cancel order", async () => {
          await tool("cancel_order", { order_id: o.order_id });
          historyRows(await api("orders"));
        }),
      );
    h.append(a);
    if (seen[o.order_id] && seen[o.order_id] !== o.status)
      bubble(o.cart.restaurant + " · " + o.status.replaceAll("_", " "));
    seen[o.order_id] = o.status;
  }
}
async function stream(res, cb) {
  let buffer = "";
  for await (const chunk of res.body.pipeThrough(new TextDecoderStream())) {
    buffer += chunk;
    let lines = buffer.split("\n");
    buffer = lines.pop();
    for (let l of lines) if (l.startsWith("data: ")) cb(JSON.parse(l.slice(6)));
  }
}
async function listen() {
  try {
    await stream(await request("live"), ({ data }) => {
      render(data.cart);
      historyRows(data.orders);
    });
  } catch (e) {
    if (e.status === 401) {
      connection("Session expired. Reload to start a fresh session.", true);
      return;
    }
    notify("Reconnecting live updates…");
  }
  setTimeout(listen, 3500);
}
function comparison(data) {
  const panel = el("div", "comparison");
  data.cards.forEach((card, index) => {
    const select = button("", () => ask("Option " + (index + 1)), "meal");
    select.append(
      el("b", "", card.label),
      el("strong", "", card.name),
      el("span", "", card.restaurant + " · ★ " + card.rating),
      el("span", "", "Spice " + card.spice + "/5 · " + (card.allergens.join(", ") || "No listed allergens")),
      el("strong", "price", "₹" + card.price + " · " + card.eta + " min"),
      el("b", "", "Select " + (index + 1) + " →"),
    );
    panel.append(select);
  });
  return panel;
}
function bubble(text, cls = "reply") {
  $("welcome").hidden = true;
  const div = el("div", cls, text);
  $("thread").append(div);
  scrollChat();
  return div;
}
function scrollChat() {
  $("thread").scrollTop = $("thread").scrollHeight;
}
async function ask(text) {
  if (busy || !text.trim()) return;
  busy = true;
  $("send").disabled = true;
  tab("chat");
  $("message").value = "";
  for (let a of document.querySelectorAll(".actions")) a.remove();
  for (let option of document.querySelectorAll(".meal")) option.disabled = true;
  bubble(text, "me");
  const b = bubble(""),
    reply = el("p", "", "Checking…"),
    details = el("details"),
    summary = el("summary");
  details.append(summary);
  details.hidden = true;
  b.append(el("b", "", "✦ Genie"), details, reply);
  let comparisonData, n = 0,
    msg = "";
  try {
    const turn = { text, revision };
    revision = "";
    await stream(await request("chat", turn), ({ type, data }) => {
      if (type === "revision") revision = data;
      if (type === "comparison") comparisonData = data;
      if (type === "tool") {
        details.hidden = false;
        summary.textContent = ++n + " tool call" + (n === 1 ? "" : "s");
        details.append(
          el(
            "div",
            "",
            data.name +
              " " +
              Object.values(data.args)
                .filter((x) => x != null)
                .join(" ") +
              " → " +
              data.result,
          ),
        );
      }
      if (type === "match") {
        const proof = el("div", "proof");
        proof.append(
          el("b", "", "Why it fits"),
          el(
            "div",
            "",
            "₹" +
              (data.budget - data.total) +
              " below limit · Spice " +
              data.spice +
              "/5",
          ),
          el(
            "div",
            "",
            data.prep + " min prep + " + (data.eta - data.prep) + " min travel",
          ),
          el(
            "div",
            "",
            "✓ " +
              data.diet +
              " profile" +
              (data.allergens.length
                ? " · Excludes " + data.allergens.join(", ")
                : ""),
          ),
        );
        b.append(proof);
      }
      if (type === "text") {
        msg += data;
        reply.textContent = comparisonData
          ? comparisonData.prefix + (comparisonData.quantity === 1 ? "Which dish should I add?" : "Prices cover all " + comparisonData.quantity + " portions. Which dish should I add?")
          : msg;
      }
      if (type === "done") {
        const buttons = el("div", "actions");
        if (["preview", "reconfirm"].includes(data))
          buttons.append(
            button(
              data === "preview" ? "Yes, place order" : "Confirm again",
              () => ask("Yes"),
              "primary",
            ),
            button("No", () => ask("No")),
          );
        if (data === "preview")
          buttons.append(
            button("Milder", () => ask("Something less spicy")),
            button("Cheaper", () => ask("Something cheaper")),
          );
        if (data === "options" && comparisonData) b.append(comparison(comparisonData));
        if (data === "placed")
          buttons.append(button("Track order", () => tab("orders")));
        b.append(buttons);
        if (reading) speechSynthesis.speak(new SpeechSynthesisUtterance(msg));
      }
      scrollChat();
    });
    render(await tool("view_cart"));
  } catch (e) {
    reply.textContent = e.message;
  } finally {
    busy = false;
    $("send").disabled = false;
    scrollChat();
  }
}
$("compare").onclick = () => ask("Compare meal options");
$("composer").onsubmit = (e) => {
  e.preventDefault();
  ask($("message").value);
};
$("mic").onclick = () => {
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Speech)
    return notify(
      "Speech recognition requires a supported browser and HTTPS or localhost.",
    );
  const rec = new Speech();
  rec.lang = "en-IN";
  rec.onresult = (e) => {
    $("message").value = e.results[0][0].transcript;
    $("message").focus();
  };
  rec.onerror = (e) => notify(e.error);
  rec.onend = () => $("mic").classList.remove("on");
  rec.start();
  $("mic").classList.add("on");
};
$("sound").onclick = () => {
  if (!window.speechSynthesis) return notify("Speech unavailable");
  reading = !reading;
  $("sound").classList.toggle("on", reading);
  notify(reading ? "Voice replies on" : "Voice replies off");
  if (!reading) speechSynthesis.cancel();
};
async function browse() {
  let result = invite
    ? await api("group", { key: invite })
    : await tool("search_restaurants", { query: $("query").value });
  let rows = invite ? result.menu.restaurants : result.restaurants,
    list = $("list");
  list.replaceChildren();
  if (invite)
    $("explore").querySelector("h2").textContent =
      "Group cart · ₹" + result.cart.total;
  if (!rows.length) list.append(el("p", "", "No compatible dishes found."));
  for (let r of rows) {
    let a = el("article"),
      d = el("details");
    a.append(
      el("b", "", r.name + " · ★ " + r.rating),
      el(
        "p",
        "",
        r.cuisine +
          " · from ₹" +
          r.min_price +
          " · fastest " +
          r.eta_minutes +
          " min",
      ),
    );
    d.append(el("summary", "", r.dishes.length + " dishes"));
    for (let i of r.dishes) {
      const row = el("div", "item"),
        info = el("div");
      info.append(
        el("b", "", i.name + " · ₹" + i.price),
        el(
          "div",
          "meta",
          i.veg_type +
            " · " +
            i.eta_minutes +
            " min · Spice " +
            i.spice_level +
            "/5 · " +
            (i.allergens.join(", ") || "No listed allergens"),
        ),
      );
      row.append(
        info,
        button("+ Add", async () => {
          if (invite) {
            await api("group", { key: invite, dish_id: i.id });
            await browse();
          } else render(await tool("add_to_cart", { dish_id: i.id }));
          notify("Added " + i.name);
        }),
      );
      d.append(row);
    }
    a.append(d);
    list.append(a);
  }
}
$("find").onsubmit = (e) => {
  e.preventDefault();
  browse();
};
$("share").onclick = async () => {
  let box = modal("Order together"),
    key = (await api("invite", {})).key,
    input = el("input");
  input.readOnly = true;
  input.value = location.origin + "/#" + key;
  box.append(
    el(
      "p",
      "",
      "Anyone with this link can add to your cart for 30 minutes. Your filters apply. Only you can check out. Creating a new link revokes the old one.",
    ),
    input,
    button(
      "Copy link",
      async () => {
        input.select();
        await navigator.clipboard.writeText(input.value);
        notify("Copied");
      },
      "primary",
    ),
    button("Revoke link", async () => {
      await api("invite", null, "DELETE");
      $("modal").close();
    }),
  );
};
function connection(message, retry = false) {
  $("connectionText").textContent = message;
  $("connection").hidden = false;
  $("retry").hidden = !retry;
}
$("retry").onclick = () => location.reload();

// Retry only reads. Never automatically repeat cart changes, signups or checkout.
async function startupRead(path) {
  const deadline = Date.now() + 90000;
  let delay = 700;
  for (;;) {
    try {
      const signal = typeof AbortSignal.timeout === "function" ? AbortSignal.timeout(12000) : undefined;
      if (path === "healthz") {
        const health = await fetch("/healthz", { cache: "no-store", signal });
        const data = await health.json().catch(() => null);
        if (health.ok && data?.status === "ok") return data;
        throw Object.assign(new Error("Service not ready"), { temporary: true });
      }
      return await api(path, undefined, "GET", signal);
    } catch (err) {
      if (!err.temporary && !(err instanceof TypeError) && err.name !== "TimeoutError") throw err;
      if (Date.now() >= deadline) throw new Error("Genie is still unavailable. Check your connection and retry.");
      connection("Genie is waking up. Reconnecting automatically…");
      await new Promise((resolve) => setTimeout(resolve, delay));
      delay = Math.min(6000, delay * 2);
    }
  }
}

async function start() {
  if (invite || !token) await startupRead("healthz");
  if (invite) {
    document
      .querySelectorAll("header nav,aside,#profile,#mobile,#find")
      .forEach((e) => (e.hidden = true));
    document.querySelector("main").style.display = "block";
    $("chat").hidden = true;
    $("explore").hidden = false;
    await browse();
    return;
  }
  if (token)
    try {
      ({ profile, email } = await startupRead("profile"));
    } catch (err) {
      if (err.status !== 401) throw err;
      token = null;
    }
  if (!token) {
    token = localStorage.twiggy = (await api("eval/token", {})).token;
    ({ profile, email } = await startupRead("profile"));
  }
  $("city").textContent = profile.city;
  $("avatar").textContent = email ? email[0].toUpperCase() : "G";
  for (let label of [
    profile.diet === "veg" ? "Vegetarian" : profile.diet,
    "₹" + profile.budget + " limit",
    ...profile.allergens.map((a) => "No " + a),
  ]) {
    let chip = el("span", "chip", label);
    if (!$("chips").children.length) chip.prepend(el("span", "dot"));
    $("chips").append(chip);
  }
  const hour =
    ((new Date().getUTCHours() * 60 + new Date().getUTCMinutes() + 330) %
      1440) /
    60;
  const meal = hour < 11 ? "breakfast" : hour < 16 ? "lunch" : "dinner";
  const cards = [
    ["Something spicy", "Under ₹300", "Something spicy under ₹300"],
    ["In a hurry", "Within 30 min", "Quick meal within 30 minutes"],
    ["Pick my " + meal, "A light meal", "Light " + meal],
  ];
  if ((await startupRead("orders")).some((o) => o.status !== "CANCELLED"))
    cards[2] = ["My usual", "Repeat last order", "My usual"];
  cards.forEach(([name, desc, text], j) => {
    let b = button("", () => ask(text), "pick");
    b.innerHTML = svg("0 0 66 64", art[j]);
    b.append(el("b", "", name), el("span", "", desc));
    $("picks").append(b);
  });
  listen();
}
window.onhashchange = () => location.reload();
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}
const surfaces = document.querySelectorAll("header,main,#mobile");
surfaces.forEach((surface) => (surface.inert = true));
const slow = setTimeout(() => connection("Connecting to Genie…"), 1400);
start().then(() => {
  $("connection").hidden = true;
  surfaces.forEach((surface) => (surface.inert = false));
}).catch((err) => connection(err.message, true)).finally(() => clearTimeout(slow));
