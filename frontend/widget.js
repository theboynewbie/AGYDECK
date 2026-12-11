(() => {
  const scriptEl = document.currentScript;
  if (!scriptEl) return;

  const apiKey = (scriptEl.getAttribute("data-key") || "").trim();
  if (!apiKey) return;

  const baseUrl = new URL(scriptEl.src).origin;
  const title = scriptEl.getAttribute("data-title") || "Asisten OSIRIS";
  const accent = scriptEl.getAttribute("data-color") || "#00a884";
  const greeting = scriptEl.getAttribute("data-greeting") || "Halo! Selamat datang di layanan asisten kami. Ada yang bisa kami bantu hari ini?";

  const host = document.createElement("div");
  host.id = "osiris-chatbot-widget";
  const shadow = host.attachShadow({ mode: "open" });

  const storageKey = `osiris_widget_conv_${apiKey.slice(0, 12)}`;
  let conversationId = sessionStorage.getItem(storageKey) || "";

  shadow.innerHTML = `
    <style>
      :host { all: initial; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
      .wrap { position: fixed; right: 20px; bottom: 20px; z-index: 2147483000; display: flex; flex-direction: column; align-items: flex-end; gap: 12px; }
      .fab { width: 56px; height: 56px; border-radius: 50%; border: 0; background: ${accent}; color: #fff; cursor: pointer; display: grid; place-items: center; box-shadow: 0 8px 24px rgba(0,0,0,.22); transition: transform .15s ease; }
      .fab:hover { transform: scale(1.06); }
      .panel { width: min(360px, calc(100vw - 32px)); height: 480px; max-height: calc(100vh - 104px); background: #fff; color: #111b21; border-radius: 16px; box-shadow: 0 16px 40px rgba(0,0,0,.22); border: 1px solid rgba(0,0,0,.08); display: none; flex-direction: column; overflow: hidden; }
      .panel.is-open { display: flex; }
      .head { background: ${accent}; color: #fff; padding: 14px 16px; display: flex; align-items: center; justify-content: space-between; font-weight: 600; font-size: 15px; }
      .close { background: transparent; border: 0; color: #fff; font-size: 20px; cursor: pointer; line-height: 1; padding: 2px 6px; }
      .msgs { flex: 1; overflow-y: auto; padding: 14px; background: #efeae2; display: flex; flex-direction: column; gap: 8px; }
      .msg { max-width: 84%; padding: 9px 12px; border-radius: 12px; font-size: 13.5px; line-height: 1.45; white-space: pre-wrap; word-break: break-word; box-shadow: 0 1px 1px rgba(0,0,0,.08); }
      .msg.bot { align-self: flex-start; background: #fff; color: #111b21; border-top-left-radius: 2px; }
      .msg.user { align-self: flex-end; background: #d9fdd3; color: #111b21; border-top-right-radius: 2px; }
      .form { display: flex; gap: 8px; padding: 10px; background: #f0f2f5; border-top: 1px solid rgba(0,0,0,.06); }
      .input { flex: 1; border: 1px solid rgba(0,0,0,.12); border-radius: 999px; padding: 9px 14px; font-size: 13.5px; outline: none; background: #fff; color: #111b21; }
      .send { border: 0; border-radius: 999px; background: ${accent}; color: #fff; padding: 0 16px; font-weight: 600; font-size: 13px; cursor: pointer; }
      .send:disabled { opacity: .6; cursor: wait; }
    </style>
    <div class="wrap">
      <div class="panel" id="panel" role="dialog" aria-label="${title}">
        <div class="head">
          <span>${title}</span>
          <button class="close" id="closeBtn" type="button" aria-label="Tutup">&times;</button>
        </div>
        <div class="msgs" id="msgs"></div>
        <form class="form" id="form">
          <input class="input" id="input" type="text" placeholder="Tulis pesan..." autocomplete="off" required />
          <button class="send" id="sendBtn" type="submit">Kirim</button>
        </form>
      </div>
      <button class="fab" id="fab" type="button" aria-label="${title}">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
      </button>
    </div>
  `;

  document.body.appendChild(host);

  const panel = shadow.getElementById("panel");
  const fab = shadow.getElementById("fab");
  const closeBtn = shadow.getElementById("closeBtn");
  const msgs = shadow.getElementById("msgs");
  const form = shadow.getElementById("form");
  const input = shadow.getElementById("input");
  const sendBtn = shadow.getElementById("sendBtn");

  function formatSafeText(text) {
    const escaped = String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
    return escaped
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener noreferrer" style="color:#0284c7;text-decoration:underline;">$1</a>');
  }

  function addMsg(text, who) {
    const div = document.createElement("div");
    div.className = `msg ${who}`;
    if (who === "bot") {
      div.innerHTML = formatSafeText(text);
    } else {
      div.textContent = text;
    }
    msgs.appendChild(div);
    msgs.scrollTop = msgs.scrollHeight;
    return div;
  }

  addMsg(greeting, "bot");

  fab.addEventListener("click", () => {
    panel.classList.toggle("is-open");
    if (panel.classList.contains("is-open")) input.focus();
  });
  closeBtn.addEventListener("click", () => panel.classList.remove("is-open"));

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    addMsg(text, "user");
    const botBubble = addMsg("Mengetik...", "bot");
    sendBtn.disabled = true;
    try {
      const res = await fetch(`${baseUrl}/api/v1/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Key": apiKey,
        },
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.detail || data.error || "Gagal menghubungi chatbot.");
      }
      if (data.conversation_id) {
        conversationId = data.conversation_id;
        sessionStorage.setItem(storageKey, conversationId);
      }
      botBubble.innerHTML = formatSafeText(data.reply || "-");
    } catch (err) {
      botBubble.textContent = `Maaf: ${err.message || "Terjadi kesalahan."}`;
    } finally {
      sendBtn.disabled = false;
      msgs.scrollTop = msgs.scrollHeight;
    }
  });
})();
