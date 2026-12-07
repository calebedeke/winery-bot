// Embeddable chat widget. On a client's site this is one line:
//   <script src="https://YOUR-SERVER/static/widget.js" data-api="https://YOUR-SERVER"></script>
(function () {
  const script = document.currentScript;
  const API = (script && script.dataset.api) || "";
  const BRAND = (script && script.dataset.color) || "#6b1d2f";
  const GREETING =
    "Hi! 🍷 I'm the Escarpment Ridge concierge. Ask me about tastings, hours, our wines, or booking a visit.";

  let sessionId;
  try {
    sessionId = sessionStorage.getItem("wb_session");
  } catch (e) {}
  if (!sessionId) {
    sessionId = (crypto.randomUUID && crypto.randomUUID()) || String(Date.now()) + Math.random();
    try { sessionStorage.setItem("wb_session", sessionId); } catch (e) {}
  }

  const css = `
  .wb-btn{position:fixed;right:20px;bottom:20px;width:60px;height:60px;border-radius:50%;border:none;
    background:${BRAND};color:#fff;font-size:26px;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.25);z-index:99999}
  .wb-panel{position:fixed;right:20px;bottom:92px;width:360px;max-width:calc(100vw - 32px);height:520px;
    max-height:calc(100vh - 120px);background:#fff;border-radius:16px;box-shadow:0 12px 40px rgba(0,0,0,.25);
    display:none;flex-direction:column;overflow:hidden;z-index:99999;font-family:system-ui,-apple-system,sans-serif}
  .wb-panel.open{display:flex}
  .wb-head{background:${BRAND};color:#fff;padding:14px 16px;font-weight:600}
  .wb-head small{display:block;font-weight:400;opacity:.85;font-size:12px}
  .wb-msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:#faf7f5}
  .wb-msg{max-width:85%;padding:9px 12px;border-radius:14px;font-size:14px;line-height:1.45;white-space:pre-wrap}
  .wb-bot{background:#fff;color:#222;border:1px solid #eee;align-self:flex-start;border-bottom-left-radius:4px}
  .wb-user{background:${BRAND};color:#fff;align-self:flex-end;border-bottom-right-radius:4px}
  .wb-typing{opacity:.6;font-style:italic}
  .wb-form{display:flex;border-top:1px solid #eee}
  .wb-form input{flex:1;border:none;padding:14px;font-size:14px;outline:none}
  .wb-form button{border:none;background:none;color:${BRAND};font-weight:600;padding:0 16px;cursor:pointer}
  .wb-chips{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px;background:#faf7f5}
  .wb-chips button{border:1px solid ${BRAND};color:${BRAND};background:#fff;border-radius:999px;
    padding:5px 10px;font-size:12px;cursor:pointer}`;
  const style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  const btn = document.createElement("button");
  btn.className = "wb-btn";
  btn.setAttribute("aria-label", "Open chat");
  btn.textContent = "💬";

  const panel = document.createElement("div");
  panel.className = "wb-panel";
  panel.innerHTML = `
    <div class="wb-head">Escarpment Ridge Concierge<small>Usually replies in a few seconds</small></div>
    <div class="wb-msgs"></div>
    <div class="wb-chips"></div>
    <form class="wb-form"><input placeholder="Ask a question…" maxlength="1000" /><button>Send</button></form>`;
  document.body.append(btn, panel);

  const msgs = panel.querySelector(".wb-msgs");
  const chips = panel.querySelector(".wb-chips");
  const form = panel.querySelector("form");
  const input = form.querySelector("input");

  function add(text, who) {
    const el = document.createElement("div");
    el.className = "wb-msg " + (who === "user" ? "wb-user" : "wb-bot");
    el.textContent = text;
    msgs.appendChild(el);
    msgs.scrollTop = msgs.scrollHeight;
    return el;
  }

  ["Do I need a reservation?", "Are dogs allowed?", "Do you ship to Alberta?", "Book a tasting"].forEach((q) => {
    const c = document.createElement("button");
    c.type = "button";
    c.textContent = q;
    c.onclick = () => send(q);
    chips.appendChild(c);
  });

  let greeted = false;
  btn.onclick = () => {
    panel.classList.toggle("open");
    if (!greeted) { add(GREETING, "bot"); greeted = true; }
    input.focus();
  };

  let busy = false;
  async function send(text) {
    if (busy || !text.trim()) return;
    busy = true;
    chips.style.display = "none";
    add(text, "user");
    input.value = "";
    const typing = add("Typing…", "bot");
    typing.classList.add("wb-typing");
    try {
      const res = await fetch(API + "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: text }),
      });
      const data = await res.json();
      typing.classList.remove("wb-typing");
      typing.textContent = res.ok ? data.reply : data.detail || "Sorry, something went wrong.";
    } catch (e) {
      typing.classList.remove("wb-typing");
      typing.textContent = "Sorry, I couldn't connect. Please call 905-555-0142.";
    }
    busy = false;
    input.focus();
  }
  form.onsubmit = (e) => { e.preventDefault(); send(input.value); };
})();
