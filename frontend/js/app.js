(() => {
  const state = {
    token: localStorage.getItem("agydeck_auth_token") || "",
    user: null,
    googleEnabled: false,
    theme: localStorage.getItem("agydeck_theme") || "dark",
    view: "chat",
    models: [],
    defaultModel: "swift",
    sessions: [],
    activeSessionId: null,
    activeSession: null,
    sandbox: true,
    streaming: false,
    uploadingCount: 0,
    pendingAttachments: [],
    abortController: null,
    quotaEventSource: null,
    renameTargetId: null,
    editUserTargetId: null,
    resetPwdTargetId: null,
    lastGeneratedPwd: "",
  };

  const el = {
    sidebar: document.getElementById("sidebar"),
    sidebarBackdrop: document.getElementById("sidebarBackdrop"),
    collapseSidebarBtn: document.getElementById("collapseSidebarBtn"),
    closeMobileSidebarBtn: document.getElementById("closeMobileSidebarBtn"),
    mobileMenuBtn: document.getElementById("mobileMenuBtn"),
    newSessionBtn: document.getElementById("newSessionBtn"),
    sessionSearch: document.getElementById("sessionSearch"),
    sessionList: document.getElementById("sessionList"),
    cliStatusPill: document.getElementById("cliStatusPill"),
    cliStatusText: document.getElementById("cliStatusText"),
    openAccountBtn: document.getElementById("openAccountBtn"),
    userNameText: document.getElementById("userNameText"),
    userHandleText: document.getElementById("userHandleText"),
    userRoleBadge: document.getElementById("userRoleBadge"),
    apiKeyForm: document.getElementById("apiKeyForm"),
    apiKeyName: document.getElementById("apiKeyName"),
    apiKeyModel: document.getElementById("apiKeyModel"),
    apiKeyLimit: document.getElementById("apiKeyLimit"),
    apiKeyOrigins: document.getElementById("apiKeyOrigins"),
    apiKeySystemPrompt: document.getElementById("apiKeySystemPrompt"),
    createApiKeyBtn: document.getElementById("createApiKeyBtn"),
    refreshApiKeysBtn: document.getElementById("refreshApiKeysBtn"),
    apiKeysList: document.getElementById("apiKeysList"),
    apiKeySecretBox: document.getElementById("apiKeySecretBox"),
    apiCreatedKeyInput: document.getElementById("apiCreatedKeyInput"),
    copyCreatedKeyBtn: document.getElementById("copyCreatedKeyBtn"),
    apiEmbedSnippet: document.getElementById("apiEmbedSnippet"),
    copyEmbedBtn: document.getElementById("copyEmbedBtn"),
    apiCurlSnippet: document.getElementById("apiCurlSnippet"),
    logoutBtn: document.getElementById("logoutBtn"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),
    themeIconDark: document.getElementById("themeIconDark"),
    themeIconLight: document.getElementById("themeIconLight"),

    pageTitle: document.getElementById("pageTitle"),
    pageSubtitle: document.getElementById("pageSubtitle"),
    chatToolbar: document.getElementById("chatToolbar"),
    modelSelect: document.getElementById("modelSelect"),
    effortSelect: document.getElementById("effortSelect"),
    sandboxToggleBtn: document.getElementById("sandboxToggleBtn"),
    exportBtn: document.getElementById("exportBtn"),

    views: {
      chat: document.getElementById("view-chat"),
      runtime: document.getElementById("view-runtime"),
      settings: document.getElementById("view-settings"),
      account: document.getElementById("view-account"),
      api: document.getElementById("view-api"),
      users: document.getElementById("view-users"),
    },

    chatScroll: document.getElementById("chatScroll"),
    scrollBottomBtn: document.getElementById("scrollBottomBtn"),
    messageList: document.getElementById("messageList"),
    chatForm: document.getElementById("chatForm"),
    composerBox: document.getElementById("composerBox"),
    attachmentBar: document.getElementById("attachmentBar"),
    fileInput: document.getElementById("fileInput"),
    attachBtn: document.getElementById("attachBtn"),
    cameraInput: document.getElementById("cameraInput"),
    cameraBtn: document.getElementById("cameraBtn"),
    promptInput: document.getElementById("promptInput"),
    sendBtn: document.getElementById("sendBtn"),
    stopBtn: document.getElementById("stopBtn"),
    activeSessionMeta: document.getElementById("activeSessionMeta"),

    refreshStatusBtn: document.getElementById("refreshStatusBtn"),
    cleanupUploadsBtn: document.getElementById("cleanupUploadsBtn"),
    healthcheckBtn: document.getElementById("healthcheckBtn"),
    offlineBanner: document.getElementById("offlineBanner"),
    healthcheckBanner: document.getElementById("healthcheckBanner"),
    quotaUpdatedText: document.getElementById("quotaUpdatedText"),
    quotaLiveBadge: document.getElementById("quotaLiveBadge"),
    quotaPoolsGrid: document.getElementById("quotaPoolsGrid"),
    quotaModelsBody: document.getElementById("quotaModelsBody"),

    settingsForm: document.getElementById("settingsForm"),
    setModel: document.getElementById("setModel"),
    setModelHint: document.getElementById("setModelHint"),
    setEffort: document.getElementById("setEffort"),
    setWorkspace: document.getElementById("setWorkspace"),
    setTimeout: document.getElementById("setTimeout"),
    setDailyLimit: document.getElementById("setDailyLimit"),
    setSandbox: document.getElementById("setSandbox"),
    settingsFeedback: document.getElementById("settingsFeedback"),

    refreshUsersBtn: document.getElementById("refreshUsersBtn"),
    usersTableBody: document.getElementById("usersTableBody"),

    profileForm: document.getElementById("profileForm"),
    accName: document.getElementById("accName"),
    accUsername: document.getElementById("accUsername"),
    accEmail: document.getElementById("accEmail"),
    profileFeedback: document.getElementById("profileFeedback"),

    passwordForm: document.getElementById("passwordForm"),
    currentPasswordField: document.getElementById("currentPasswordField"),
    accCurrentPwd: document.getElementById("accCurrentPwd"),
    accNewPwd: document.getElementById("accNewPwd"),
    accConfirmPwd: document.getElementById("accConfirmPwd"),
    passwordError: document.getElementById("passwordError"),
    passwordFeedback: document.getElementById("passwordFeedback"),

    editUserModal: document.getElementById("editUserModal"),
    editUserForm: document.getElementById("editUserForm"),
    editUserName: document.getElementById("editUserName"),
    editUserUsername: document.getElementById("editUserUsername"),
    editUserEmail: document.getElementById("editUserEmail"),
    editUserRole: document.getElementById("editUserRole"),
    editUserActive: document.getElementById("editUserActive"),
    editUserError: document.getElementById("editUserError"),
    cancelEditUserBtn: document.getElementById("cancelEditUserBtn"),

    resetPwdModal: document.getElementById("resetPwdModal"),
    resetPwdForm: document.getElementById("resetPwdForm"),
    resetPwdSubtitle: document.getElementById("resetPwdSubtitle"),
    resetPwdInput: document.getElementById("resetPwdInput"),
    resetPwdResult: document.getElementById("resetPwdResult"),
    resetPwdError: document.getElementById("resetPwdError"),
    cancelResetPwdBtn: document.getElementById("cancelResetPwdBtn"),
    copyResetPwdBtn: document.getElementById("copyResetPwdBtn"),
    submitResetPwdBtn: document.getElementById("submitResetPwdBtn"),

    renameModal: document.getElementById("renameModal"),
    renameForm: document.getElementById("renameForm"),
    renameInput: document.getElementById("renameInput"),
    cancelRenameBtn: document.getElementById("cancelRenameBtn"),

    previewModal: document.getElementById("previewModal"),
    previewIframe: document.getElementById("previewIframe"),
    closePreviewBtn: document.getElementById("closePreviewBtn"),
    previewNewTabBtn: document.getElementById("previewNewTabBtn"),

    toast: document.getElementById("toast"),
  };

  let toastTimer = null;
  function showToast(msg) {
    el.toast.textContent = msg;
    el.toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.toast.hidden = true;
    }, 3000);
  }

  function applyTheme(theme) {
    state.theme = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", state.theme);
    localStorage.setItem("agydeck_theme", state.theme);
    const isLight = state.theme === "light";
    if (el.themeIconDark) {
      el.themeIconDark.toggleAttribute("hidden", isLight);
      el.themeIconDark.style.display = isLight ? "none" : "block";
    }
    if (el.themeIconLight) {
      el.themeIconLight.toggleAttribute("hidden", !isLight);
      el.themeIconLight.style.display = isLight ? "block" : "none";
    }
  }

  function authHeaders(extra = {}) {
    const headers = { ...extra };
    if (state.token) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }
    return headers;
  }

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, {
      ...options,
      headers: authHeaders(options.headers || {}),
    });
    if (res.status === 401) {
      handleUnauthorized();
      throw new Error("Silakan masuk terlebih dahulu.");
    }
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const j = await res.json();
        if (j.detail) detail = j.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res;
  }

  function handleUnauthorized() {
    state.token = "";
    state.user = null;
    localStorage.removeItem("agydeck_auth_token");
    window.location.replace("/login");
  }

  function applyRoleUI(user) {
    state.user = user;
    const isAdmin = Boolean(user && user.role === "admin");
    el.userNameText.textContent = user ? user.name : "-";
    el.userHandleText.textContent = user && user.username ? `@${user.username}` : "";
    el.userRoleBadge.textContent = isAdmin ? "Admin" : "User";
    el.userRoleBadge.classList.toggle("is-admin", isAdmin);
    document.querySelectorAll(".admin-only").forEach((node) => {
      node.hidden = !isAdmin;
    });
    if (!isAdmin && !["chat", "account"].includes(state.view)) {
      switchView("chat");
    }
  }

  function populateAccountForm() {
    if (!state.user) return;
    el.accName.value = state.user.name || "";
    el.accUsername.value = state.user.username || "";
    el.accEmail.value = state.user.email || "";
    el.currentPasswordField.hidden = state.user.has_password === false;
    el.accCurrentPwd.required = state.user.has_password !== false;
    el.accCurrentPwd.value = "";
    el.accNewPwd.value = "";
    el.accConfirmPwd.value = "";
    el.passwordError.hidden = true;
    el.profileFeedback.textContent = "";
    el.passwordFeedback.textContent = "";
  }

  function closeMobileDrawer() {
    el.sidebar.classList.remove("is-open");
    el.sidebarBackdrop.hidden = true;
    el.mobileMenuBtn.setAttribute("aria-expanded", "false");
  }

  function switchView(viewName) {
    const allowedForUser = ["chat", "account", "api"];
    if (!allowedForUser.includes(viewName) && (!state.user || state.user.role !== "admin")) {
      showToast("Fitur ini khusus Admin.");
      viewName = "chat";
    }
    state.view = viewName;
    document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.view === viewName);
    });
    Object.entries(el.views).forEach(([name, panel]) => {
      panel.hidden = name !== viewName;
    });
    el.chatToolbar.hidden = viewName !== "chat";

    if (viewName !== "runtime") {
      stopQuotaStream();
    }

    if (viewName === "chat") {
      el.pageTitle.textContent = state.activeSession ? state.activeSession.title : "Chat Console";
      el.pageSubtitle.textContent = "OSIRIS Neural Workspace";
    } else if (viewName === "runtime") {
      el.pageTitle.textContent = "Server & Runtime";
      el.pageSubtitle.textContent = "Telemetri host dan monitoring kuota real-time";
      loadSystemStatus();
      startQuotaStream();
    } else if (viewName === "settings") {
      el.pageTitle.textContent = "Pengaturan Model";
      el.pageSubtitle.textContent = "Default model OSIRIS, effort, sandbox, dan workspace";
      loadSettings();
    } else if (viewName === "account") {
      el.pageTitle.textContent = "Akun Saya";
      el.pageSubtitle.textContent = "Kelola nama, username, email, dan kata sandi Anda";
      populateAccountForm();
    } else if (viewName === "api") {
      el.pageTitle.textContent = "API & Chatbot";
      el.pageSubtitle.textContent = "API Key & widget chatbot untuk website eksternal";
      loadApiKeys();
    } else if (viewName === "users") {
      el.pageTitle.textContent = "Kelola Pengguna";
      el.pageSubtitle.textContent = "Atur profil, role, status, dan reset kata sandi pengguna";
      loadUsers();
    }
    closeMobileDrawer();
  }

  function renderMarkdown(rawText) {
    if (typeof window.marked === "undefined") {
      const div = document.createElement("div");
      div.textContent = rawText;
      return div.innerHTML.replace(/\n/g, "<br>");
    }
    const html = window.marked.parse(rawText || "", { breaks: true, gfm: true });
    const clean =
      typeof window.DOMPurify !== "undefined"
        ? window.DOMPurify.sanitize(html, {
            ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto|tel|file):|[^a-z]|[a-z+.-]+(?:[^a-z+.-:]|$))/i,
          })
        : html;
    return clean;
  }

  let currentPreviewHtml = "";

  function openPreview(htmlDoc, langLabel = "") {
    currentPreviewHtml = htmlDoc;
    const titleEl = document.getElementById("previewTitle");
    if (titleEl) {
      titleEl.textContent = langLabel && !["html", "htm"].includes(langLabel)
        ? `Live Preview · ${langLabel.toUpperCase()}`
        : "Live Preview";
    }
    el.previewIframe.style.width = "100%";
    document.querySelectorAll(".preview-vp-btn").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.vp === "100%");
    });
    el.previewIframe.srcdoc = htmlDoc;
    el.previewModal.hidden = false;
  }

  function hasHtmlMarkup(code) {
    return /<(?:!doctype\s+html|html|head|body|div|section|header|main|footer|nav|form|table|ul|ol|h[1-3]|p|button|input|template|svg)\b/i.test(code || "");
  }

  function isPreviewableCode(rawCode, lang) {
    const trimmed = (rawCode || "").trim().toLowerCase();
    if (
      lang === "html" ||
      lang === "htm" ||
      lang === "svg" ||
      trimmed.startsWith("<!doctype html") ||
      trimmed.startsWith("<html") ||
      trimmed.startsWith("<svg")
    ) {
      return true;
    }
    const templateLangs = new Set([
      "php", "blade", "phtml", "svelte", "vue", "ejs", "hbs", "handlebars",
      "jinja", "jinja2", "django", "twig", "erb", "astro", "jsx", "tsx", "xml",
    ]);
    if (templateLangs.has(lang)) {
      return hasHtmlMarkup(rawCode);
    }
    const appLangs = new Set([
      "python", "py", "go", "golang", "rust", "rs", "js", "javascript", "ts", "typescript",
    ]);
    if (appLangs.has(lang)) {
      const tagMatches = (rawCode || "").match(/<(?:!doctype\s+html|html|body|div|section|header|main|footer|nav|form|table|h[1-3])\b/gi);
      return Boolean(tagMatches && tagMatches.length >= 2);
    }
    return false;
  }

  function normalizeFrameworkPreview(rawCode, lang) {
    let code = rawCode || "";
    let extractedCss = "";

    // Extract full HTML document if embedded inside Python/Go/Rust/Node string literals
    if (["python", "py", "go", "golang", "rust", "rs", "js", "javascript", "ts", "typescript"].includes(lang)) {
      const docMatch = code.match(/(<!doctype\s+html[\s\S]*?<\/html>|<html[\s\S]*?<\/html>)/i);
      if (docMatch) {
        return { html: docMatch[1], css: "" };
      }
      const fragMatch = code.match(/(<(?:section|main|div|header|form|table|body)[\s\S]*<\/(?:section|main|div|header|form|table|body)>)/i);
      if (fragMatch) {
        code = fragMatch[1];
      }
    }

    // Svelte / Vue: pull <style> blocks and strip <script> blocks
    if (lang === "svelte" || lang === "vue" || lang === "astro") {
      code = code.replace(/<style\b[^>]*>([\s\S]*?)<\/style>/gi, (_, cssBody) => {
        extractedCss += "\n" + cssBody;
        return "";
      });
      code = code.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "");
      code = code.replace(/^---[\s\S]*?---\s*/m, "");
      const tplMatch = code.match(/<template\b[^>]*>([\s\S]*?)<\/template>/i);
      if (tplMatch) code = tplMatch[1];
      code = code
        .replace(/\{[#:/@][^}]*\}/g, "")
        .replace(/\s(?:on:[a-z]+|bind:[a-z]+|@[a-z.-]+|v-[a-z-]+)=\{[^}]*\}/gi, "")
        .replace(/\s(?:@[a-z.-]+|v-[a-z-]+)="[^"]*"/gi, "")
        .replace(/\{\{\s*([^}]{1,40})\s*\}\}/g, (_, expr) => expr.trim())
        .replace(/\{([a-zA-Z0-9_$.]{1,32})\}/g, (_, expr) => expr.trim());
    }

    // PHP / Laravel Blade
    if (lang === "php" || lang === "blade" || lang === "phtml") {
      code = code
        .replace(/<\?=\s*([^?]+?)\s*\?>/g, (_, expr) => `[${expr.trim().slice(0, 24)}]`)
        .replace(/<\?(?:php)?[\s\S]*?\?>/gi, "")
        .replace(/\{\{--\s*[\s\S]*?\s*--\}\}/g, "")
        .replace(/\{!!\s*([^}]+?)\s*!!\}/g, (_, expr) => `[${expr.trim().slice(0, 24)}]`)
        .replace(/\{\{\s*([^}]+?)\s*\}\}/g, (_, expr) => `[${expr.trim().slice(0, 24)}]`)
        .replace(/^\s*@(?:extends|section|endsection|yield|include|csrf|method|if|elseif|else|endif|foreach|endforeach|forelse|empty|endforelse|auth|endauth|guest|endguest|push|endpush|stack|props|vite)\b[^\n]*/gim, "");
    }

    // Jinja2 / Django / Twig / EJS / Handlebars / ERB
    if (["jinja", "jinja2", "django", "twig", "ejs", "hbs", "handlebars", "erb"].includes(lang)) {
      code = code
        .replace(/\{#[\s\S]*?#\}/g, "")
        .replace(/\{%[\s\S]*?%\}/g, "")
        .replace(/<%[=-]?\s*([\s\S]*?)\s*%>/g, (_, expr) => (expr.length <= 30 ? `[${expr.trim()}]` : ""))
        .replace(/\{\{[#/!>][\s\S]*?\}\}/g, "")
        .replace(/\{\{\s*([^}]+?)\s*\}\}/g, (_, expr) => `[${expr.trim().slice(0, 24)}]`);
    }

    // JSX / TSX
    if (lang === "jsx" || lang === "tsx") {
      const retMatch = code.match(/return\s*\(\s*([\s\S]*?)\s*\)\s*;?/);
      if (retMatch) code = retMatch[1];
      code = code
        .replace(/\{\/\*[\s\S]*?\*\/\}/g, "")
        .replace(/\bclassName=/g, "class=")
        .replace(/\bhtmlFor=/g, "for=")
        .replace(/<>|<\/>/g, "")
        .replace(/\{([a-zA-Z0-9_$.]{1,32})\}/g, (_, expr) => expr.trim());
    }

    return { html: code.trim(), css: extractedCss };
  }

  function buildPreviewDocument(rawCode, lang, container) {
    if (lang === "svg" || (rawCode.trim().startsWith("<svg") && !rawCode.includes("<html"))) {
      return `<!DOCTYPE html><html><body style="margin:0;display:grid;place-items:center;min-height:100vh;background:#f8fafc;">${rawCode}</body></html>`;
    }
    const normalized = normalizeFrameworkPreview(rawCode, lang);
    const bodyHtml = normalized.html;
    const lower = bodyHtml.toLowerCase();
    if (lower.includes("<html") || lower.includes("<!doctype")) {
      return bodyHtml;
    }
    // Combine sibling CSS/JS code blocks from the same message if present
    let extraCss = normalized.css || "";
    let extraJs = "";
    if (container) {
      container.querySelectorAll("pre code").forEach((sibling) => {
        const cls = sibling.className || "";
        if (cls.includes("language-css")) extraCss += "\n" + sibling.textContent;
        if (lang === "html" || lang === "htm") {
          if (cls.includes("language-js") || cls.includes("language-javascript")) extraJs += "\n" + sibling.textContent;
        }
      });
    }
    return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>body{font-family:system-ui,-apple-system,sans-serif;margin:0;padding:16px;}${extraCss}</style>
</head>
<body>
${bodyHtml}
${extraJs ? `<script>${extraJs}<\/script>` : ""}
</body>
</html>`;
  }

  function _resolveWorkspaceRelPath(rawRef) {
    const val = (rawRef || "").trim();
    if (!val || val.startsWith("#") || val.startsWith("/api/") || /^(?:https?:|mailto:|tel:|data:|blob:|javascript:)/i.test(val)) {
      return "";
    }
    let relPath = "";
    if (val.startsWith("file://")) {
      const stripped = val.replace(/^file:\/+/, "/");
      const wsIdx = stripped.indexOf("/workspace/");
      relPath = wsIdx !== -1 ? stripped.slice(wsIdx + "/workspace/".length) : stripped.split("/").pop();
    } else if (val.startsWith("/")) {
      const wsIdx = val.indexOf("/workspace/");
      if (wsIdx === -1) return "";
      relPath = val.slice(wsIdx + "/workspace/".length);
    } else {
      relPath = val.replace(/^\.\//, "");
    }
    return relPath.replace(/^users\/[^/]+\//, "").replace(/^\/+/, "");
  }

  function _workspaceFileUrl(relPath, download) {
    const cleanPath = encodeURI(relPath);
    const tok = state.token ? `&token=${encodeURIComponent(state.token)}` : "";
    return `/api/workspace/files/${cleanPath}?download=${download ? 1 : 0}${tok}`;
  }

  function _createWorkspaceImageCard(relPath, altText) {
    const viewUrl = _workspaceFileUrl(relPath, false);
    const dlUrl = _workspaceFileUrl(relPath, true);
    const fileName = relPath.split("/").pop() || "gambar";

    const card = document.createElement("div");
    card.className = "wa-img-card";

    const previewBox = document.createElement("a");
    previewBox.href = viewUrl;
    previewBox.target = "_blank";
    previewBox.rel = "noopener";
    previewBox.className = "wa-img-preview-box";
    const img = document.createElement("img");
    img.src = viewUrl;
    img.alt = altText || fileName;
    img.loading = "lazy";
    img.className = "wa-img-preview";
    img.addEventListener("error", () => {
      if (img.dataset.retried) {
        previewBox.textContent = "Pratinjau tidak tersedia (klik Unduh)";
        previewBox.style.fontSize = "12px";
        previewBox.style.color = "var(--text-muted)";
        return;
      }
      img.dataset.retried = "1";
      img.src = `${viewUrl}&_r=${Date.now()}`;
    });
    previewBox.append(img);

    const foot = document.createElement("div");
    foot.className = "wa-img-card-foot";
    const nameEl = document.createElement("span");
    nameEl.className = "wa-img-name";
    nameEl.textContent = fileName;

    const dlBtn = document.createElement("a");
    dlBtn.href = dlUrl;
    dlBtn.setAttribute("download", fileName);
    dlBtn.className = "wa-img-download-btn";
    dlBtn.innerHTML =
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg><span>Unduh</span>';

    foot.append(nameEl, dlBtn);
    card.append(previewBox, foot);
    return card;
  }

  function enhanceWorkspaceLinks(container) {
    const imgExtRe = /\.(?:webp|png|jpe?g|gif|svg)$/i;

    container.querySelectorAll("img[src]").forEach((img) => {
      if (img.closest(".wa-img-card")) return;
      const relPath = _resolveWorkspaceRelPath(img.getAttribute("src"));
      if (!relPath) return;
      const card = _createWorkspaceImageCard(relPath, img.getAttribute("alt"));
      img.replaceWith(card);
    });

    container.querySelectorAll("a[href]").forEach((a) => {
      if (a.closest(".wa-img-card")) return;
      const rawHref = (a.getAttribute("href") || "").trim();
      const relPath = _resolveWorkspaceRelPath(rawHref);
      if (!relPath) return;
      if (imgExtRe.test(relPath)) {
        const card = _createWorkspaceImageCard(relPath, a.textContent.trim());
        a.replaceWith(card);
        return;
      }
      a.setAttribute("href", _workspaceFileUrl(relPath, true));
      a.setAttribute("download", relPath.split("/").pop() || "");
      a.removeAttribute("target");
    });
  }

  function enhanceCodeBlocks(container) {
    enhanceWorkspaceLinks(container);
    container.querySelectorAll("pre").forEach((pre) => {
      if (pre.parentElement && pre.parentElement.classList.contains("code-block-wrap")) return;
      const code = pre.querySelector("code");
      const langMatch = code ? (code.className || "").match(/language-([\w-]+)/) : null;
      const lang = (langMatch ? langMatch[1] : "text").toLowerCase();
      if (code && typeof window.hljs !== "undefined") {
        try {
          window.hljs.highlightElement(code);
        } catch (_) {}
      }

      const rawText = code ? code.textContent : pre.textContent;
      const canPreview = isPreviewableCode(rawText, lang);

      const wrap = document.createElement("div");
      wrap.className = "code-block-wrap";

      const head = document.createElement("div");
      head.className = "code-block-head";
      const label = document.createElement("span");
      label.textContent = lang;

      const btnGroup = document.createElement("div");
      btnGroup.className = "code-block-actions";

      if (canPreview) {
        const previewBtn = document.createElement("button");
        previewBtn.type = "button";
        previewBtn.className = "copy-code-btn preview-code-btn";
        previewBtn.textContent = "Preview";
        previewBtn.addEventListener("click", () => {
          openPreview(buildPreviewDocument(rawText, lang, container), lang);
        });
        btnGroup.append(previewBtn);
      }

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "copy-code-btn";
      copyBtn.textContent = "Salin";
      copyBtn.addEventListener("click", async () => {
        try {
          await copyToClipboard(rawText);
          copyBtn.textContent = "Tersalin";
          setTimeout(() => {
            copyBtn.textContent = "Salin";
          }, 1500);
        } catch (_) {
          showToast("Gagal menyalin ke clipboard.");
        }
      });

      btnGroup.append(copyBtn);
      head.append(label, btnGroup);
      pre.parentNode.insertBefore(wrap, pre);
      wrap.append(head, pre);
    });
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.append(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
  }

  function createMessageNode(msg) {
    const isUser = msg.role === "user";
    const item = document.createElement("article");
    item.className = `msg-item is-${isUser ? "user" : "assistant"}`;
    item.dataset.rawText = msg.content || "";
    if (isUser && msg.attachments && msg.attachments.length) {
      item.dataset.attachments = JSON.stringify(msg.attachments);
    }
    if (msg.status === "ERROR") item.classList.add("is-error");

    const row = document.createElement("div");
    row.className = "chat-row";

    if (!isUser) {
      const avatar = document.createElement("div");
      avatar.className = "chat-avatar";
      avatar.setAttribute("aria-hidden", "true");
      const avatarImg = document.createElement("img");
      avatarImg.src = "/static/assets/osiris-logo.webp";
      avatarImg.alt = "";
      avatarImg.className = "chat-avatar-img";
      avatarImg.width = 24;
      avatarImg.height = 24;
      avatar.append(avatarImg);
      row.append(avatar);
    }

    const col = document.createElement("div");
    col.className = "chat-col";

    const senderBar = document.createElement("div");
    senderBar.className = "chat-sender";
    const roleLabel = document.createElement("span");
    roleLabel.className = "msg-role";
    roleLabel.textContent = isUser ? "Saya" : "OSIRIS";
    senderBar.append(roleLabel);

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";

    if (isUser) {
      if (msg.attachments && msg.attachments.length) {
        const attWrap = document.createElement("div");
        attWrap.className = "msg-attachments";
        msg.attachments.forEach((a) => {
          const authUrl = `${a.url}?token=${encodeURIComponent(state.token)}`;
          if (a.is_image) {
            const link = document.createElement("a");
            link.href = authUrl;
            link.target = "_blank";
            link.rel = "noopener";
            link.className = "msg-att-img-link";
            const img = document.createElement("img");
            img.src = authUrl;
            img.alt = a.name || "Lampiran gambar";
            img.className = "msg-att-img";
            link.append(img);
            attWrap.append(link);
          } else {
            const link = document.createElement("a");
            link.href = authUrl;
            link.target = "_blank";
            link.rel = "noopener";
            link.className = "msg-att-file";
            link.textContent = `${a.name} (${a.size_label || ""})`;
            attWrap.append(link);
          }
        });
        bubble.append(attWrap);
      }
      if (msg.content) {
        const txt = document.createElement("div");
        txt.textContent = msg.content;
        bubble.append(txt);
      }
    } else {
      const md = document.createElement("div");
      md.className = "msg-markdown";
      md.innerHTML = renderMarkdown(msg.content || "");
      enhanceCodeBlocks(md);

      bubble.append(md);
    }

    const waStamp = document.createElement("div");
    waStamp.className = "wa-stamp";
    const timeText = (() => {
      try {
        const d = msg.created_at ? new Date(msg.created_at) : new Date();
        if (Number.isNaN(d.getTime())) return "";
        return d.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
      } catch (_) {
        return "";
      }
    })();
    if (timeText) {
      const tSpan = document.createElement("span");
      tSpan.textContent = timeText;
      waStamp.append(tSpan);
    }
    if (isUser) {
      const tick = document.createElement("span");
      tick.className = "wa-check";
      tick.setAttribute("aria-hidden", "true");
      tick.innerHTML =
        '<svg width="16" height="11" viewBox="0 0 16 11" fill="none"><path d="M11.07 1.35L4.88 8.32L2.12 5.45" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/><path d="M14.65 1.35L8.46 8.32L7.12 6.92" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      waStamp.append(tick);
    }
    bubble.append(waStamp);

    const metaRow = document.createElement("div");
    metaRow.className = "chat-meta-row";

    const footer = document.createElement("div");
    footer.className = "msg-footer";
    if (!isUser) {
      const parts = [];
      if (msg.duration_seconds) parts.push(`${msg.duration_seconds}s`);
      if (msg.usage && msg.usage.total_tokens) parts.push(`${msg.usage.total_tokens.toLocaleString("id-ID")} tokens`);
      if (msg.status && msg.status !== "SUCCESS") parts.push(`Status: ${msg.status}`);
      footer.textContent = parts.join(" · ");
    }

    const actions = document.createElement("div");
    actions.className = "chat-msg-actions";

    if (isUser) {
      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "msg-copy-btn";
      editBtn.setAttribute("aria-label", "Edit prompt");
      editBtn.title = "Edit & kirim ulang";
      editBtn.innerHTML =
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"></path><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"></path></svg>';
      editBtn.addEventListener("click", () => {
        if (state.streaming) return;
        el.promptInput.value = msg.content || "";
        autoResizeTextarea();
        if (msg.attachments && msg.attachments.length) {
          state.pendingAttachments = [...msg.attachments];
          renderAttachmentBar();
        }
        el.promptInput.focus();
        showToast("Prompt dimuat ke kotak input.");
      });
      actions.append(editBtn);
    } else {
      const regenBtn = document.createElement("button");
      regenBtn.type = "button";
      regenBtn.className = "msg-copy-btn";
      regenBtn.setAttribute("aria-label", "Coba jawab ulang");
      regenBtn.title = "Regenerate (coba ulang)";
      regenBtn.innerHTML =
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"></polyline><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path></svg>';
      regenBtn.addEventListener("click", () => {
        if (state.streaming) return;
        let prev = item.previousElementSibling;
        while (prev && !prev.classList.contains("is-user")) {
          prev = prev.previousElementSibling;
        }
        if (!prev) {
          showToast("Prompt sebelumnya tidak ditemukan.");
          return;
        }
        const prevPrompt = prev.dataset.rawText || "";
        let prevAtts = [];
        try {
          prevAtts = JSON.parse(prev.dataset.attachments || "[]");
        } catch (_) {}
        if (!prevPrompt.trim() && !prevAtts.length) return;
        sendPrompt(prevPrompt, prevAtts);
      });
      actions.append(regenBtn);
    }

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "msg-copy-btn";
    copyBtn.setAttribute("aria-label", "Salin pesan");
    copyBtn.title = "Salin pesan";
    const copyIconSvg =
      '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>';
    const checkIconSvg =
      '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>';
    copyBtn.innerHTML = copyIconSvg;
    copyBtn.addEventListener("click", async () => {
      const textToCopy = item.dataset.rawText || item.querySelector(".msg-bubble")?.innerText || "";
      if (!textToCopy.trim()) return;
      try {
        await copyToClipboard(textToCopy);
        copyBtn.classList.add("is-copied");
        copyBtn.innerHTML = checkIconSvg;
        showToast("Pesan disalin ke clipboard.");
        setTimeout(() => {
          copyBtn.classList.remove("is-copied");
          copyBtn.innerHTML = copyIconSvg;
        }, 1600);
      } catch (_) {
        showToast("Gagal menyalin pesan.");
      }
    });
    actions.append(copyBtn);

    metaRow.append(footer, actions);
    col.append(senderBar, bubble, metaRow);
    row.append(col);
    item.append(row);
    return item;
  }

  function formatTrace(thoughts, tools) {
    const chunks = [];
    if (thoughts && thoughts.trim()) chunks.push(thoughts.trim());
    if (tools && tools.length) {
      chunks.push(
        tools.map((t) => `[Tool: ${t.name}] (${t.status}) ${t.detail || ""}`.trim()).join("\n")
      );
    }
    return chunks.join("\n\n");
  }

  function isNearBottom() {
    const gap = el.chatScroll.scrollHeight - el.chatScroll.scrollTop - el.chatScroll.clientHeight;
    return gap < 120;
  }

  function scrollToBottom(force = false) {
    if (force || isNearBottom()) {
      el.chatScroll.scrollTop = el.chatScroll.scrollHeight;
      if (el.scrollBottomBtn) el.scrollBottomBtn.hidden = true;
    }
  }

  function getModelById(id) {
    return state.models.find((m) => m.id === id) || state.models[0] || null;
  }

  function formatEffortLabel(eff) {
    const map = { low: "Low", medium: "Medium", high: "High", xhigh: "XHigh" };
    return map[eff] || eff;
  }

  function populateEffortSelect(selectEl, modelId, preferredEffort) {
    const model = getModelById(modelId);
    const efforts = model ? model.efforts : ["low", "medium", "high"];
    const fallback = model ? model.default_effort : "medium";
    const chosen = efforts.includes(preferredEffort) ? preferredEffort : fallback;

    selectEl.innerHTML = "";
    efforts.forEach((eff) => {
      const opt = document.createElement("option");
      opt.value = eff;
      opt.textContent = formatEffortLabel(eff);
      if (eff === chosen) opt.selected = true;
      selectEl.append(opt);
    });
  }

  function updateComposerMeta() {
    const model = getModelById(el.modelSelect.value);
    const effLabel = formatEffortLabel(el.effortSelect.value || "medium");
    const modelPart = model ? `${model.name} (${effLabel}) - ${model.tagline}` : "OSIRIS";
    if (state.activeSession && state.activeSession.agy_conversation_id) {
      el.activeSessionMeta.textContent = `${modelPart} | Sesi: ${state.activeSession.agy_conversation_id.slice(0, 8)}`;
    } else {
      el.activeSessionMeta.textContent = modelPart;
    }
  }

  async function loadModels() {
    try {
      const res = await apiFetch("/api/models");
      const data = await res.json();
      state.models = data.models || [];
      state.defaultModel = data.default_model || "swift";

      [el.modelSelect, el.setModel].forEach((sel) => {
        sel.innerHTML = "";
        state.models.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.id;
          opt.textContent = sel === el.setModel ? `${m.name} - ${m.tagline}` : m.name;
          sel.append(opt);
        });
      });

      el.modelSelect.value = state.defaultModel;
      populateEffortSelect(el.effortSelect, state.defaultModel, "medium");
      el.setModel.value = state.defaultModel;
      populateEffortSelect(el.setEffort, state.defaultModel, "medium");
      updateComposerMeta();
    } catch (_) {}
  }

  function updateSandboxUI(isOn) {
    state.sandbox = Boolean(isOn);
    el.sandboxToggleBtn.classList.toggle("is-on", state.sandbox);
    el.sandboxToggleBtn.classList.toggle("is-off", !state.sandbox);
    el.sandboxToggleBtn.setAttribute("aria-pressed", String(state.sandbox));
    el.sandboxToggleBtn.textContent = state.sandbox ? "Sandbox: ON" : "Sandbox: OFF";
    if (el.setSandbox) el.setSandbox.checked = state.sandbox;
  }

  async function loadSessions(query = "") {
    try {
      const res = await apiFetch(`/api/sessions?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      state.sessions = data.sessions || [];
      renderSessionList();
    } catch (err) {
      el.sessionList.innerHTML = `<div class="session-empty">${err.message}</div>`;
    }
  }

  function renderSessionList() {
    el.sessionList.innerHTML = "";
    if (!state.sessions.length) {
      const empty = document.createElement("div");
      empty.className = "session-empty";
      empty.textContent = el.sessionSearch.value.trim()
        ? "Tidak ada sesi yang cocok."
        : "Belum ada sesi. Mulai chat baru di atas.";
      el.sessionList.append(empty);
      return;
    }

    state.sessions.forEach((s) => {
      const row = document.createElement("div");
      row.className = "session-row";
      row.setAttribute("role", "listitem");
      if (s.id === state.activeSessionId) row.classList.add("is-active");

      const selectBtn = document.createElement("button");
      selectBtn.type = "button";
      selectBtn.className = "session-select-btn";
      selectBtn.innerHTML = `<span class="session-title"></span><span class="session-meta"></span>`;
      const titleSpan = selectBtn.querySelector(".session-title");
      if (s.pinned) {
        const pinMark = document.createElement("span");
        pinMark.className = "pin-indicator";
        pinMark.setAttribute("aria-label", "Disematkan");
        pinMark.innerHTML = '<svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M16 3a1 1 0 0 1 .7.3l4 4a1 1 0 0 1-.2 1.6l-3.6 1.8-.9 3.6a1 1 0 0 1-1.7.4L11 11.4l-5.3 5.3-1.4-1.4L9.6 10 6.3 6.7a1 1 0 0 1 .4-1.7l3.6-.9 1.8-3.6A1 1 0 0 1 13 0h.1a1 1 0 0 1 .6.3z"/></svg>';
        titleSpan.append(pinMark, document.createTextNode(" " + s.title));
      } else {
        titleSpan.textContent = s.title;
      }
      selectBtn.querySelector(".session-meta").textContent = `${s.message_count || 0} pesan`;
      selectBtn.addEventListener("click", () => selectSession(s.id));

      const actions = document.createElement("div");
      actions.className = "session-actions";

      const pinBtn = document.createElement("button");
      pinBtn.type = "button";
      pinBtn.className = `mini-icon-btn${s.pinned ? " is-pinned" : ""}`;
      pinBtn.setAttribute("aria-label", s.pinned ? `Lepas sematan ${s.title}` : `Sematkan ${s.title}`);
      pinBtn.title = s.pinned ? "Lepas pin" : "Pin ke atas";
      pinBtn.innerHTML = s.pinned
        ? '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M16 3a1 1 0 0 1 .7.3l4 4a1 1 0 0 1-.2 1.6l-3.6 1.8-.9 3.6a1 1 0 0 1-1.7.4L11 11.4l-5.3 5.3-1.4-1.4L9.6 10 6.3 6.7a1 1 0 0 1 .4-1.7l3.6-.9 1.8-3.6A1 1 0 0 1 13 0h.1a1 1 0 0 1 .6.3z"/></svg>'
        : '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="17" x2="12" y2="22"></line><path d="M5 17h14v-1.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V6h1a2 2 0 0 0 0-4H8a2 2 0 0 0 0 4h1v4.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24Z"></path></svg>';
      pinBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        try {
          await apiFetch(`/api/sessions/${s.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ pinned: !s.pinned }),
          });
          await loadSessions(el.sessionSearch.value);
          showToast(s.pinned ? "Pin dilepas." : "Sesi disematkan ke atas.");
        } catch (err) {
          showToast(err.message);
        }
      });

      const renameBtn = document.createElement("button");
      renameBtn.type = "button";
      renameBtn.className = "mini-icon-btn";
      renameBtn.setAttribute("aria-label", `Ubah nama ${s.title}`);
      renameBtn.title = "Ubah nama";
      renameBtn.innerHTML =
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"></path><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"></path></svg>';
      renameBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        state.renameTargetId = s.id;
        el.renameInput.value = s.title;
        el.renameModal.hidden = false;
        el.renameInput.focus();
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "mini-icon-btn is-danger";
      delBtn.setAttribute("aria-label", `Hapus ${s.title}`);
      delBtn.title = "Hapus sesi";
      delBtn.innerHTML =
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6"></path><path d="M14 11v6"></path><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path></svg>';
      delBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        if (!confirm(`Hapus sesi "${s.title}"?`)) return;
        try {
          await apiFetch(`/api/sessions/${s.id}`, { method: "DELETE" });
          if (state.activeSessionId === s.id) startFreshSessionView();
          await loadSessions(el.sessionSearch.value);
          showToast("Sesi dihapus.");
        } catch (err) {
          showToast(err.message);
        }
      });

      actions.append(pinBtn, renameBtn, delBtn);
      row.append(selectBtn, actions);
      el.sessionList.append(row);
    });
  }

  function startFreshSessionView() {
    state.activeSessionId = null;
    state.activeSession = null;
    el.messageList.innerHTML = "";
    el.exportBtn.disabled = true;
    updateComposerMeta();
    if (state.view === "chat") el.pageTitle.textContent = "Chat Console";
    renderSessionList();
    switchView("chat");
    el.promptInput.focus();
  }

  async function selectSession(sessionId) {
    try {
      const res = await apiFetch(`/api/sessions/${sessionId}/messages`);
      const data = await res.json();
      state.activeSessionId = sessionId;
      state.activeSession = data.session;
      el.messageList.innerHTML = "";
      const messages = data.messages || [];
      messages.forEach((m) => el.messageList.append(createMessageNode(m)));
      el.exportBtn.disabled = false;
      const sessionModel = data.session.model && getModelById(data.session.model)
        ? data.session.model
        : state.defaultModel;
      el.modelSelect.value = sessionModel;
      populateEffortSelect(el.effortSelect, sessionModel, data.session.effort || "medium");
      updateComposerMeta();
      switchView("chat");
      renderSessionList();
      scrollToBottom();
    } catch (err) {
      showToast(err.message);
    }
  }

  const MAX_FILE_BYTES = 100 * 1024 * 1024;

  function renderAttachmentBar() {
    el.attachmentBar.innerHTML = "";
    el.attachmentBar.hidden = state.pendingAttachments.length === 0;
    state.pendingAttachments.forEach((att, idx) => {
      const chip = document.createElement("div");
      chip.className = "att-chip";

      if (att.uploading) {
        const sp = document.createElement("span");
        sp.className = "spinner spinner-sm";
        chip.append(sp);
      } else if (att.is_image && att.url) {
        const img = document.createElement("img");
        img.className = "att-thumb";
        img.src = `${att.url}?token=${encodeURIComponent(state.token)}`;
        img.alt = att.name;
        chip.append(img);
      }

      const meta = document.createElement("div");
      meta.className = "att-meta";
      const nm = document.createElement("span");
      nm.className = "att-name";
      nm.textContent = att.name;
      const sz = document.createElement("span");
      sz.className = "att-size";
      sz.textContent = att.uploading ? "Mengunggah..." : (att.size_label || "");
      meta.append(nm, sz);
      chip.append(meta);

      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "att-remove-btn";
      rmBtn.setAttribute("aria-label", `Hapus ${att.name}`);
      rmBtn.textContent = "×";
      rmBtn.addEventListener("click", () => {
        state.pendingAttachments.splice(idx, 1);
        renderAttachmentBar();
      });
      chip.append(rmBtn);
      el.attachmentBar.append(chip);
    });
  }

  async function uploadSingleFile(file) {
    if (!file) return;
    if (file.size > MAX_FILE_BYTES) {
      showToast(`File "${file.name}" melebihi batas maksimal 100 MB.`);
      return;
    }
    const placeholder = {
      name: file.name || "clipboard-image.png",
      uploading: true,
    };
    state.pendingAttachments.push(placeholder);
    state.uploadingCount += 1;
    renderAttachmentBar();

    try {
      const fd = new FormData();
      fd.append("file", file, file.name || `clipboard-${Date.now()}.png`);
      const res = await fetch("/api/uploads", {
        method: "POST",
        headers: authHeaders(),
        body: fd,
      });
      if (res.status === 401) {
        handleUnauthorized();
        throw new Error("Silakan login kembali.");
      }
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Gagal upload (HTTP ${res.status})`);
      const idx = state.pendingAttachments.indexOf(placeholder);
      if (idx !== -1) {
        state.pendingAttachments[idx] = data.file;
      }
    } catch (err) {
      const idx = state.pendingAttachments.indexOf(placeholder);
      if (idx !== -1) state.pendingAttachments.splice(idx, 1);
      showToast(err.message);
    } finally {
      state.uploadingCount = Math.max(0, state.uploadingCount - 1);
      renderAttachmentBar();
    }
  }

  async function sendPrompt(promptText, overrideAttachments = null) {
    const prompt = (promptText || "").trim();
    const readyAttachments = Array.isArray(overrideAttachments)
      ? overrideAttachments
      : state.pendingAttachments.filter((a) => !a.uploading && a.stored_name);
    if (state.streaming) return;
    if (!Array.isArray(overrideAttachments) && state.uploadingCount > 0) {
      showToast("Tunggu file selesai diunggah terlebih dahulu.");
      return;
    }
    if (!prompt && readyAttachments.length === 0) return;

    if (!Array.isArray(overrideAttachments)) {
      el.promptInput.value = "";
      autoResizeTextarea();
      state.pendingAttachments = [];
      renderAttachmentBar();
    }

    state.streaming = true;
    el.sendBtn.disabled = true;
    el.stopBtn.hidden = false;

    const userNode = createMessageNode({
      role: "user",
      content: prompt,
      attachments: readyAttachments,
    });
    const assistantNode = createMessageNode({ role: "assistant", content: "" });
    const mdTarget = assistantNode.querySelector(".msg-markdown");
    const traceDetails = assistantNode.querySelector(".msg-trace");
    const traceBody = assistantNode.querySelector(".msg-trace-body");
    const footer = assistantNode.querySelector(".msg-footer");

    mdTarget.innerHTML =
      '<div class="loading-row"><span class="spinner" aria-hidden="true"></span><span class="loading-label">Memproses dengan OSIRIS...</span></div>';
    footer.innerHTML =
      '<span class="spinner spinner-sm" aria-hidden="true"></span><span>Memproses...</span>';

    el.messageList.append(userNode, assistantNode);
    scrollToBottom(true);

    let accText = "";
    let accThoughts = "";
    const accTools = [];
    let renderTimer = null;

    function flushMarkdown() {
      renderTimer = null;
      if (!accText) return;
      const shouldStick = isNearBottom();
      mdTarget.innerHTML = renderMarkdown(accText);
      if (shouldStick) scrollToBottom(true);
    }

    function scheduleMarkdownRender() {
      if (!renderTimer) {
        renderTimer = setTimeout(flushMarkdown, 75);
      }
    }

    state.abortController = new AbortController();

    try {
      const res = await fetch("/api/chat/stream", {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          session_id: state.activeSessionId,
          prompt,
          model: el.modelSelect.value,
          effort: el.effortSelect.value,
          sandbox: state.sandbox,
          attachments: readyAttachments,
        }),
        signal: state.abortController.signal,
      });

      if (res.status === 401) {
        handleUnauthorized();
        throw new Error("Silakan login kembali.");
      }
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(errText || `HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";

        for (const frame of frames) {
          let evName = "message";
          let dataLine = "";
          frame.split("\n").forEach((line) => {
            if (line.startsWith("event:")) evName = line.slice(6).trim();
            if (line.startsWith("data:")) dataLine += line.slice(5).trim();
          });
          if (!dataLine) continue;
          let payload;
          try {
            payload = JSON.parse(dataLine);
          } catch (_) {
            continue;
          }

          if (evName === "session" && payload.session) {
            state.activeSessionId = payload.session.id;
            state.activeSession = payload.session;
            el.pageTitle.textContent = payload.session.title;
            el.exportBtn.disabled = false;
            loadSessions(el.sessionSearch.value);
          } else if (evName === "status" && payload.message) {
            const lbl = mdTarget.querySelector(".loading-label");
            if (lbl) lbl.textContent = payload.message;
          } else if (evName === "thought") {
            accThoughts += payload.text || "";
          } else if (evName === "tool" && payload.tool) {
            accTools.push(payload.tool);
          } else if (evName === "token") {
            accText += payload.text || "";
            assistantNode.dataset.rawText = accText;
            scheduleMarkdownRender();
          } else if (evName === "error") {
            if (renderTimer) { clearTimeout(renderTimer); renderTimer = null; }
            assistantNode.classList.add("is-error");
            assistantNode.dataset.rawText = `Error: ${payload.error}`;
            mdTarget.innerHTML = renderMarkdown(`**Error:** ${payload.error}`);
            footer.textContent = "Status: ERROR";
          } else if (evName === "done") {
            if (renderTimer) { clearTimeout(renderTimer); renderTimer = null; }
            const msg = payload.assistant_message || {};
            const finalText = (msg.content || accText || "").trim();
            assistantNode.dataset.rawText = finalText;
            if (finalText) {
              mdTarget.innerHTML = renderMarkdown(finalText);
              enhanceCodeBlocks(mdTarget);
            } else {
              mdTarget.innerHTML =
                '<p class="metric-foot">Selesai memproses.</p>';
            }
            const parts = [];
            if (msg.duration_seconds) parts.push(`${msg.duration_seconds}s`);
            if (msg.usage && msg.usage.total_tokens) {
              parts.push(`${msg.usage.total_tokens.toLocaleString("id-ID")} tokens`);
            }
            if (msg.status && msg.status !== "SUCCESS") parts.push(`Status: ${msg.status}`);
            footer.textContent = parts.join(" · ");
            if (payload.session) {
              state.activeSession = payload.session;
              updateComposerMeta();
            }
            loadSessions(el.sessionSearch.value);
          }
        }
      }
    } catch (err) {
      if (err.name === "AbortError") {
        footer.textContent = "Dihentikan oleh pengguna.";
        if (!accText.trim()) {
          mdTarget.innerHTML = '<p class="metric-foot">Generasi dihentikan oleh pengguna.</p>';
        }
      } else {
        assistantNode.classList.add("is-error");
        footer.textContent = "Status: ERROR";
        mdTarget.innerHTML = renderMarkdown(`**Gagal:** ${err.message}`);
      }
    } finally {
      if (renderTimer) { clearTimeout(renderTimer); renderTimer = null; }
      state.streaming = false;
      state.abortController = null;
      el.sendBtn.disabled = false;
      el.stopBtn.hidden = true;
      enhanceCodeBlocks(mdTarget);
      scrollToBottom();
    }
  }

  async function stopStreaming() {
    if (state.activeSessionId) {
      try {
        await apiFetch(`/api/chat/${state.activeSessionId}/stop`, { method: "POST" });
      } catch (_) {}
    }
    if (state.abortController) {
      state.abortController.abort();
    }
  }

  function quotaLevelClass(pct) {
    if (pct === null || pct === undefined) return "";
    if (pct >= 50) return "is-high";
    if (pct >= 20) return "is-mid";
    return "is-low";
  }

  function formatResetCountdown(isoStr) {
    if (!isoStr) return "Reset otomatis sesuai siklus";
    const target = new Date(isoStr);
    if (Number.isNaN(target.getTime())) return "";
    const diffMs = target.getTime() - Date.now();
    if (diffMs <= 0) return "Reset segera";
    const totalMins = Math.floor(diffMs / 60000);
    const days = Math.floor(totalMins / 1440);
    const hours = Math.floor((totalMins % 1440) / 60);
    const mins = totalMins % 60;
    const parts = [];
    if (days > 0) parts.push(`${days}h`);
    if (hours > 0) parts.push(`${hours}j`);
    parts.push(`${mins}m`);
    return `Reset dalam ${parts.join(" ")}`;
  }

  function renderQuotaSnapshot(data) {
    if (!data || !data.ok) {
      el.quotaUpdatedText.textContent = data?.error || "Gagal memuat kuota.";
      el.quotaLiveBadge.classList.remove("is-admin");
      el.quotaLiveBadge.textContent = "Offline";
      return;
    }

    const nowStr = new Date().toLocaleTimeString("id-ID", { hour12: false });
    el.quotaUpdatedText.textContent = `Live stream aktif · Diperbarui otomatis pukul ${nowStr}`;
    el.quotaLiveBadge.classList.add("is-admin");
    el.quotaLiveBadge.textContent = "Live SSE";

    el.quotaPoolsGrid.innerHTML = "";
    (data.pools || []).forEach((pool) => {
      const card = document.createElement("article");
      card.className = "panel-card";
      const modelLabels = (pool.models || [])
        .map((id) => getModelById(id)?.short || id)
        .join(" · ");

      const fh = pool.five_hour_remaining;
      const wk = pool.weekly_remaining;

      card.innerHTML = `
        <h3>${pool.label} (${modelLabels})</h3>
        <div class="quota-row">
          <div class="quota-row-head">
            <span>Limit 5 Jam Tersisa</span>
            <span class="quota-pct">${fh !== null && fh !== undefined ? fh + "%" : "-"}</span>
          </div>
          <div class="meter"><div class="meter-fill ${quotaLevelClass(fh)}" style="width: ${fh ?? 0}%"></div></div>
          <span class="metric-foot">${formatResetCountdown(pool.five_hour_reset)}</span>
        </div>
        <div class="quota-row">
          <div class="quota-row-head">
            <span>Limit Mingguan Tersisa</span>
            <span class="quota-pct">${wk !== null && wk !== undefined ? wk + "%" : "-"}</span>
          </div>
          <div class="meter"><div class="meter-fill ${quotaLevelClass(wk)}" style="width: ${wk ?? 0}%"></div></div>
          <span class="metric-foot">${formatResetCountdown(pool.weekly_reset)}</span>
        </div>
      `;
      el.quotaPoolsGrid.append(card);
    });

    el.quotaModelsBody.innerHTML = "";
    (data.models || []).forEach((m) => {
      const tr = document.createElement("tr");
      const fh = m.five_hour_remaining;
      const wk = m.weekly_remaining;
      tr.innerHTML = `
        <td>
          <div class="table-user-cell">
            <span class="table-user-name"></span>
            <span class="table-user-email"></span>
          </div>
        </td>
        <td>
          <div class="quota-inline-bar">
            <div class="meter"><div class="meter-fill ${quotaLevelClass(fh)}" style="width: ${fh ?? 0}%"></div></div>
            <span class="quota-pct">${fh !== null && fh !== undefined ? fh + "%" : "-"}</span>
          </div>
        </td>
        <td>
          <div class="quota-inline-bar">
            <div class="meter"><div class="meter-fill ${quotaLevelClass(wk)}" style="width: ${wk ?? 0}%"></div></div>
            <span class="quota-pct">${wk !== null && wk !== undefined ? wk + "%" : "-"}</span>
          </div>
        </td>
        <td>${(m.turns || 0).toLocaleString("id-ID")}x</td>
        <td>${(m.total_tokens || 0).toLocaleString("id-ID")}</td>
      `;
      tr.querySelector(".table-user-name").textContent = m.name;
      tr.querySelector(".table-user-email").textContent = m.tagline;
      el.quotaModelsBody.append(tr);
    });
  }

  function startQuotaStream() {
    stopQuotaStream();
    if (!state.token || !state.user || state.user.role !== "admin") return;
    const url = `/api/system/quota/stream?token=${encodeURIComponent(state.token)}`;
    const es = new EventSource(url);
    state.quotaEventSource = es;

    es.addEventListener("quota", (evt) => {
      try {
        const snapshot = JSON.parse(evt.data);
        renderQuotaSnapshot(snapshot);
      } catch (_) {}
    });

    es.onerror = () => {
      el.quotaLiveBadge.classList.remove("is-admin");
      el.quotaLiveBadge.textContent = "Reconnecting...";
    };
  }

  function stopQuotaStream() {
    if (state.quotaEventSource) {
      state.quotaEventSource.close();
      state.quotaEventSource = null;
    }
  }

  async function loadSystemStatus() {
    try {
      const res = await apiFetch("/api/system/status");
      const data = await res.json();
      const { host, cli, usage, uploads, workspace, auth_enabled } = data;

      el.cliStatusPill.classList.remove("is-ready", "is-demo", "is-offline");
      if (cli.demo_mode) {
        el.cliStatusPill.classList.add("is-demo");
        el.cliStatusText.textContent = "Demo Mode";
      } else if (cli.installed) {
        el.cliStatusPill.classList.add("is-ready");
        el.cliStatusText.textContent = "OSIRIS Ready";
      } else {
        el.cliStatusPill.classList.add("is-offline");
        el.cliStatusText.textContent = "Engine Tidak Ditemukan";
      }

      document.getElementById("statCpu").textContent = `${host.cpu_percent}%`;
      document.getElementById("barCpu").style.width = `${Math.min(100, host.cpu_percent)}%`;
      document.getElementById("statCpuSub").textContent = `${host.cpu_cores} core (${host.arch})`;

      document.getElementById("statRam").textContent = `${host.ram_used_gb} / ${host.ram_total_gb} GB`;
      document.getElementById("barRam").style.width = `${Math.min(100, host.ram_percent)}%`;
      document.getElementById("statRamSub").textContent = `${host.ram_percent}% terpakai`;

      document.getElementById("statDisk").textContent = `${host.disk_used_gb} / ${host.disk_total_gb} GB`;
      document.getElementById("barDisk").style.width = `${Math.min(100, host.disk_percent)}%`;
      document.getElementById("statDiskSub").textContent = `${host.disk_percent}% terpakai`;

      document.getElementById("statTokens").textContent = usage.total_tokens.toLocaleString("id-ID");
      document.getElementById("statTokensSub").textContent = `${usage.sessions_count} sesi tersimpan`;

      document.getElementById("infoOs").textContent = host.os;
      document.getElementById("infoPython").textContent = host.python;
      document.getElementById("infoCliBin").textContent = cli.binary_path || "Tidak ditemukan";
      document.getElementById("infoCliVer").textContent = cli.demo_mode ? "Demo Mode" : (cli.version || "-");
      document.getElementById("infoWorkspace").textContent = workspace;
      const upEl = document.getElementById("infoUploads");
      if (upEl && uploads) {
        upEl.textContent = `${uploads.files_count} file (${uploads.size_label})`;
      }
      document.getElementById("infoAuth").textContent = auth_enabled ? "Aktif (Token)" : "Nonaktif (Lokal)";

      document.getElementById("infoSessions").textContent = String(usage.sessions_count);
      document.getElementById("infoMessages").textContent = String(usage.messages_count);
      document.getElementById("infoTurns").textContent = String(usage.assistant_turns);
      document.getElementById("infoInputTokens").textContent = usage.input_tokens.toLocaleString("id-ID");
      document.getElementById("infoOutputTokens").textContent = usage.output_tokens.toLocaleString("id-ID");
      document.getElementById("infoAvgDur").textContent = `${usage.avg_duration_seconds}s`;
    } catch (err) {
      el.cliStatusPill.classList.add("is-offline");
      el.cliStatusText.textContent = "Offline";
    }
  }

  async function loadSettings() {
    try {
      const res = await apiFetch("/api/settings");
      const { settings } = await res.json();
      const defModel = settings.default_model && getModelById(settings.default_model)
        ? settings.default_model
        : state.defaultModel;
      const defEffort = settings.default_effort || "medium";
      el.setModel.value = defModel;
      populateEffortSelect(el.setEffort, defModel, defEffort);
      el.setWorkspace.value = settings.workspace || "";
      el.setTimeout.value = settings.timeout_seconds ?? 300;
      if (el.setDailyLimit) el.setDailyLimit.value = settings.daily_user_limit ?? 50;
      el.setSandbox.checked = Boolean(settings.sandbox);
      updateSandboxUI(Boolean(settings.sandbox));
      if (!state.activeSessionId) {
        el.modelSelect.value = defModel;
        populateEffortSelect(el.effortSelect, defModel, defEffort);
        updateComposerMeta();
      }
    } catch (_) {}
  }

  async function loadUsers() {
    if (!state.user || state.user.role !== "admin") return;
    el.usersTableBody.innerHTML = '<tr><td colspan="6" class="table-empty">Memuat daftar pengguna...</td></tr>';
    try {
      const res = await apiFetch("/api/admin/users");
      const { users } = await res.json();
      el.usersTableBody.innerHTML = "";
      if (!users.length) {
        el.usersTableBody.innerHTML = '<tr><td colspan="6" class="table-empty">Belum ada pengguna.</td></tr>';
        return;
      }
      users.forEach((u) => {
        const tr = document.createElement("tr");
        const isSelf = state.user && u.id === state.user.id;
        tr.innerHTML = `
          <td>
            <div class="table-user-cell">
              <span class="table-user-name"></span>
              <span class="table-user-email"></span>
            </div>
          </td>
          <td></td>
          <td><span class="role-badge ${u.role === "admin" ? "is-admin" : ""}"></span></td>
          <td></td>
          <td></td>
          <td><div class="table-actions"></div></td>
        `;
        tr.querySelector(".table-user-name").textContent = u.name + (isSelf ? " (Anda)" : "");
        tr.querySelector(".table-user-email").textContent = `@${u.username || "-"} · ${u.email}`;
        tr.children[1].textContent = u.auth_provider || "Email";
        tr.querySelector(".role-badge").textContent = u.role === "admin" ? "Admin" : "User";
        tr.children[3].textContent = String(u.session_count || 0);
        tr.children[4].textContent = u.is_active ? "Aktif" : "Nonaktif";

        const actions = tr.querySelector(".table-actions");

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn-subtle btn-xs";
        editBtn.textContent = "Edit";
        editBtn.addEventListener("click", () => {
          state.editUserTargetId = u.id;
          el.editUserName.value = u.name || "";
          el.editUserUsername.value = u.username || "";
          el.editUserEmail.value = u.email || "";
          el.editUserRole.value = u.role || "user";
          el.editUserActive.checked = Boolean(u.is_active);
          el.editUserRole.disabled = isSelf;
          el.editUserActive.disabled = isSelf;
          el.editUserError.hidden = true;
          el.editUserModal.hidden = false;
          el.editUserName.focus();
        });

        const resetBtn = document.createElement("button");
        resetBtn.type = "button";
        resetBtn.className = "btn-subtle btn-xs";
        resetBtn.textContent = "Reset Sandi";
        resetBtn.addEventListener("click", () => {
          state.resetPwdTargetId = u.id;
          state.lastGeneratedPwd = "";
          el.resetPwdSubtitle.textContent = `Atur ulang kata sandi untuk ${u.name} (@${u.username || u.email}).`;
          el.resetPwdInput.value = "";
          el.resetPwdResult.hidden = true;
          el.resetPwdError.hidden = true;
          el.copyResetPwdBtn.hidden = true;
          el.resetPwdModal.hidden = false;
          el.resetPwdInput.focus();
        });

        actions.append(editBtn, resetBtn);

        if (!isSelf) {
          const delBtn = document.createElement("button");
          delBtn.type = "button";
          delBtn.className = "btn-danger btn-xs";
          delBtn.textContent = "Hapus";
          delBtn.addEventListener("click", async () => {
            if (!confirm(`Hapus akun "${u.name}" (@${u.username}) beserta seluruh sesi chat-nya?`)) return;
            try {
              await apiFetch(`/api/admin/users/${u.id}`, { method: "DELETE" });
              showToast(`Akun ${u.name} dihapus.`);
              loadUsers();
            } catch (err) {
              showToast(err.message);
            }
          });
          actions.append(delBtn);
        }
        el.usersTableBody.append(tr);
      });
    } catch (err) {
      el.usersTableBody.innerHTML = `<tr><td colspan="6" class="table-empty">${err.message}</td></tr>`;
    }
  }

  function autoResizeTextarea() {
    el.promptInput.style.height = "auto";
    el.promptInput.style.height = `${Math.min(180, el.promptInput.scrollHeight)}px`;
  }

  // Event bindings
  el.themeToggleBtn.addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });

  el.collapseSidebarBtn.addEventListener("click", () => {
    const collapsed = el.sidebar.classList.toggle("is-collapsed");
    el.collapseSidebarBtn.setAttribute("aria-expanded", String(!collapsed));
  });

  el.mobileMenuBtn.addEventListener("click", () => {
    const open = el.sidebar.classList.toggle("is-open");
    el.sidebarBackdrop.hidden = !open;
    el.mobileMenuBtn.setAttribute("aria-expanded", String(open));
  });

  el.sidebarBackdrop.addEventListener("click", closeMobileDrawer);
  if (el.closeMobileSidebarBtn) {
    el.closeMobileSidebarBtn.addEventListener("click", closeMobileDrawer);
  }

  document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  el.newSessionBtn.addEventListener("click", startFreshSessionView);

  el.sessionSearch.addEventListener("input", () => {
    loadSessions(el.sessionSearch.value);
  });

  el.modelSelect.addEventListener("change", async () => {
    populateEffortSelect(el.effortSelect, el.modelSelect.value, el.effortSelect.value);
    updateComposerMeta();
    const chosen = getModelById(el.modelSelect.value);
    if (state.activeSessionId) {
      try {
        await apiFetch(`/api/sessions/${state.activeSessionId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            model: el.modelSelect.value,
            effort: el.effortSelect.value,
          }),
        });
      } catch (_) {}
    }
    if (chosen) showToast(`Model diganti ke ${chosen.name}`);
  });

  el.effortSelect.addEventListener("change", async () => {
    updateComposerMeta();
    if (state.activeSessionId) {
      try {
        await apiFetch(`/api/sessions/${state.activeSessionId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            model: el.modelSelect.value,
            effort: el.effortSelect.value,
          }),
        });
      } catch (_) {}
    }
  });

  el.setModel.addEventListener("change", () => {
    populateEffortSelect(el.setEffort, el.setModel.value, el.setEffort.value);
  });

  el.sandboxToggleBtn.addEventListener("click", async () => {
    const nextVal = !state.sandbox;
    updateSandboxUI(nextVal);
    try {
      await apiFetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sandbox: nextVal }),
      });
      showToast(nextVal ? "Sandbox: ON (mode aman aktif)" : "Sandbox: OFF (akses penuh Admin aktif)");
    } catch (err) {
      updateSandboxUI(!nextVal);
      showToast(err.message);
    }
  });

  el.exportBtn.addEventListener("click", async () => {
    if (!state.activeSessionId) return;
    try {
      const res = await apiFetch(`/api/sessions/${state.activeSessionId}/export`);
      const text = await res.text();
      const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(state.activeSession?.title || "osiris-session").replace(/[^\w-]+/g, "_")}.md`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("Percakapan diekspor ke Markdown.");
    } catch (err) {
      showToast(err.message);
    }
  });

  el.attachBtn.addEventListener("click", () => {
    el.fileInput.click();
  });

  if (el.cameraBtn && el.cameraInput) {
    el.cameraBtn.addEventListener("click", () => {
      el.cameraInput.click();
    });
    el.cameraInput.addEventListener("change", async () => {
      const files = Array.from(el.cameraInput.files || []);
      el.cameraInput.value = "";
      for (const f of files) {
        await uploadSingleFile(f);
      }
    });
  }

  el.fileInput.addEventListener("change", async () => {
    const files = Array.from(el.fileInput.files || []);
    el.fileInput.value = "";
    for (const f of files) {
      await uploadSingleFile(f);
    }
  });

  // Paste image directly from clipboard (Ctrl+V)
  el.promptInput.addEventListener("paste", async (e) => {
    const items = e.clipboardData && e.clipboardData.items ? Array.from(e.clipboardData.items) : [];
    const imageFiles = [];
    for (const item of items) {
      if (item.kind === "file" && item.type.startsWith("image/")) {
        const blob = item.getAsFile();
        if (blob) {
          const ext = (item.type.split("/")[1] || "png").replace("jpeg", "jpg");
          const named = new File([blob], `clipboard-${Date.now()}.${ext}`, { type: item.type });
          imageFiles.push(named);
        }
      }
    }
    if (imageFiles.length > 0) {
      e.preventDefault();
      for (const f of imageFiles) {
        await uploadSingleFile(f);
      }
      showToast(`${imageFiles.length} gambar dari clipboard dilampirkan.`);
    }
  });

  // Drag & drop files onto composer box
  el.composerBox.addEventListener("dragover", (e) => {
    e.preventDefault();
    el.composerBox.classList.add("is-dragover");
  });
  el.composerBox.addEventListener("dragleave", () => {
    el.composerBox.classList.remove("is-dragover");
  });
  el.composerBox.addEventListener("drop", async (e) => {
    e.preventDefault();
    el.composerBox.classList.remove("is-dragover");
    const files = Array.from(e.dataTransfer?.files || []);
    for (const f of files) {
      await uploadSingleFile(f);
    }
  });

  el.chatScroll.addEventListener("scroll", () => {
    if (el.scrollBottomBtn) {
      el.scrollBottomBtn.hidden = isNearBottom();
    }
  });

  if (el.scrollBottomBtn) {
    el.scrollBottomBtn.addEventListener("click", () => scrollToBottom(true));
  }

  el.promptInput.addEventListener("input", autoResizeTextarea);
  el.chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendPrompt(el.promptInput.value);
  });

  el.stopBtn.addEventListener("click", stopStreaming);

  if (el.cleanupUploadsBtn) {
    el.cleanupUploadsBtn.addEventListener("click", async () => {
      el.cleanupUploadsBtn.disabled = true;
      try {
        const res = await apiFetch("/api/system/cleanup-uploads", { method: "POST" });
        const data = await res.json();
        const upEl = document.getElementById("infoUploads");
        if (upEl && data.uploads) {
          upEl.textContent = `${data.uploads.files_count} file (${data.uploads.size_label})`;
        }
        showToast(`Pembersihan selesai (${data.removed_files} file lama dihapus).`);
      } catch (err) {
        showToast(err.message);
      } finally {
        el.cleanupUploadsBtn.disabled = false;
      }
    });
  }

  function syncOnlineBanner() {
    if (el.offlineBanner) {
      el.offlineBanner.hidden = navigator.onLine !== false;
    }
  }
  window.addEventListener("online", syncOnlineBanner);
  window.addEventListener("offline", syncOnlineBanner);
  syncOnlineBanner();

  el.refreshStatusBtn.addEventListener("click", async () => {
    loadSystemStatus();
    try {
      const res = await apiFetch("/api/system/quota");
      renderQuotaSnapshot(await res.json());
    } catch (_) {}
  });
  el.healthcheckBtn.addEventListener("click", async () => {
    el.healthcheckBtn.disabled = true;
    el.healthcheckBanner.hidden = false;
    el.healthcheckBanner.className = "notice-banner";
    el.healthcheckBanner.textContent = "Menjalankan uji koneksi ke OSIRIS Engine...";
    try {
      const res = await apiFetch("/api/system/healthcheck", { method: "POST" });
      const data = await res.json();
      el.healthcheckBanner.className = `notice-banner ${data.ok ? "is-ok" : "is-err"}`;
      el.healthcheckBanner.textContent = data.ok
        ? `Koneksi berhasil (${data.mode}${data.duration_seconds ? `, ${data.duration_seconds}s` : ""}): ${data.message}`
        : `Koneksi gagal: ${data.message}`;
    } catch (err) {
      el.healthcheckBanner.className = "notice-banner is-err";
      el.healthcheckBanner.textContent = `Gagal menguji koneksi: ${err.message}`;
    } finally {
      el.healthcheckBtn.disabled = false;
    }
  });

  el.settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    el.settingsFeedback.textContent = "Menyimpan...";
    try {
      await apiFetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          default_model: el.setModel.value,
          default_effort: el.setEffort.value,
          workspace: el.setWorkspace.value.trim(),
          timeout_seconds: Number(el.setTimeout.value || 0),
          daily_user_limit: el.setDailyLimit ? Number(el.setDailyLimit.value || 0) : 50,
          sandbox: el.setSandbox.checked,
        }),
      });
      updateSandboxUI(el.setSandbox.checked);
      el.settingsFeedback.textContent = "Pengaturan tersimpan.";
      showToast("Pengaturan OSIRIS diperbarui.");
      setTimeout(() => {
        el.settingsFeedback.textContent = "";
      }, 2500);
    } catch (err) {
      el.settingsFeedback.textContent = err.message;
    }
  });

  el.openAccountBtn.addEventListener("click", () => switchView("account"));
  el.refreshUsersBtn.addEventListener("click", loadUsers);

  el.profileForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    el.profileFeedback.textContent = "Menyimpan...";
    try {
      const res = await apiFetch("/api/account/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: el.accName.value.trim(),
          username: el.accUsername.value.trim(),
          email: el.accEmail.value.trim(),
        }),
      });
      const { user } = await res.json();
      applyRoleUI(user);
      el.profileFeedback.textContent = "Profil diperbarui.";
      showToast("Profil akun berhasil disimpan.");
      setTimeout(() => { el.profileFeedback.textContent = ""; }, 2500);
    } catch (err) {
      el.profileFeedback.textContent = err.message;
    }
  });

  el.passwordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    el.passwordError.hidden = true;
    el.passwordFeedback.textContent = "";
    if (el.accNewPwd.value !== el.accConfirmPwd.value) {
      el.passwordError.textContent = "Konfirmasi kata sandi baru tidak cocok.";
      el.passwordError.hidden = false;
      return;
    }
    try {
      await apiFetch("/api/account/password", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: el.accCurrentPwd.value,
          new_password: el.accNewPwd.value,
        }),
      });
      if (state.user) state.user.has_password = true;
      populateAccountForm();
      el.passwordFeedback.textContent = "Kata sandi berhasil diperbarui.";
      showToast("Kata sandi berhasil diperbarui.");
    } catch (err) {
      el.passwordError.textContent = err.message;
      el.passwordError.hidden = false;
    }
  });

  el.cancelEditUserBtn.addEventListener("click", () => {
    el.editUserModal.hidden = true;
  });

  el.editUserForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.editUserTargetId) return;
    el.editUserError.hidden = true;
    try {
      const res = await apiFetch(`/api/admin/users/${state.editUserTargetId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: el.editUserName.value.trim(),
          username: el.editUserUsername.value.trim(),
          email: el.editUserEmail.value.trim(),
          role: el.editUserRole.value,
          is_active: el.editUserActive.checked,
        }),
      });
      const { user } = await res.json();
      if (state.user && user.id === state.user.id) {
        applyRoleUI(user);
      }
      el.editUserModal.hidden = true;
      showToast(`Akun ${user.name} diperbarui.`);
      loadUsers();
    } catch (err) {
      el.editUserError.textContent = err.message;
      el.editUserError.hidden = false;
    }
  });

  el.cancelResetPwdBtn.addEventListener("click", () => {
    el.resetPwdModal.hidden = true;
  });

  el.copyResetPwdBtn.addEventListener("click", async () => {
    if (!state.lastGeneratedPwd) return;
    try {
      await navigator.clipboard.writeText(state.lastGeneratedPwd);
      showToast("Kata sandi baru disalin.");
    } catch (_) {
      showToast("Gagal menyalin.");
    }
  });

  el.resetPwdForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.resetPwdTargetId) return;
    el.resetPwdError.hidden = true;
    el.resetPwdResult.hidden = true;
    el.submitResetPwdBtn.disabled = true;
    try {
      const res = await apiFetch(`/api/admin/users/${state.resetPwdTargetId}/reset-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ new_password: el.resetPwdInput.value.trim() }),
      });
      const data = await res.json();
      state.lastGeneratedPwd = data.temporary_password;
      el.resetPwdResult.textContent = `Kata sandi baru: ${data.temporary_password}`;
      el.resetPwdResult.hidden = false;
      el.copyResetPwdBtn.hidden = false;
      el.resetPwdInput.value = "";
      showToast("Kata sandi berhasil direset.");
    } catch (err) {
      el.resetPwdError.textContent = err.message;
      el.resetPwdError.hidden = false;
    } finally {
      el.submitResetPwdBtn.disabled = false;
    }
  });

  async function loadApiKeys() {
    if (!el.apiKeysList) return;
    el.apiKeysList.innerHTML = '<p class="empty-note">Memuat daftar API key...</p>';
    try {
      const res = await apiFetch("/api/keys");
      const { keys } = await res.json();
      renderApiKeys(keys || []);
    } catch (err) {
      el.apiKeysList.innerHTML = `<p class="error-text">${err.message}</p>`;
    }
  }

  function renderApiKeys(keys) {
    if (!el.apiKeysList) return;
    el.apiKeysList.innerHTML = "";
    if (!keys.length) {
      el.apiKeysList.innerHTML = '<p class="empty-note">Belum ada API key. Buat satu di form atas.</p>';
      return;
    }
    keys.forEach((k) => {
      const card = document.createElement("div");
      card.className = "user-row";
      const info = document.createElement("div");
      info.className = "user-row-info";
      const title = document.createElement("div");
      title.className = "user-row-name";
      title.textContent = `${k.name} `;
      const badge = document.createElement("span");
      badge.className = `role-badge ${k.is_active ? "is-admin" : ""}`;
      badge.textContent = k.is_active ? "Aktif" : "Nonaktif";
      title.append(badge);

      const meta = document.createElement("div");
      meta.className = "user-row-meta";
      meta.textContent = `${k.key_prefix} · Model: ${k.model} · Hari ini: ${k.requests_today}/${k.daily_limit} · Origin: ${k.allowed_origins}`;
      info.append(title, meta);

      const actions = document.createElement("div");
      actions.className = "user-row-actions";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "btn-subtle btn-xs";
      toggleBtn.textContent = k.is_active ? "Nonaktifkan" : "Aktifkan";
      toggleBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/keys/${k.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ is_active: !k.is_active }),
          });
          await loadApiKeys();
        } catch (err) {
          showToast(err.message);
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-danger btn-xs";
      delBtn.textContent = "Hapus";
      delBtn.addEventListener("click", async () => {
        if (!confirm(`Hapus API key "${k.name}"? Website yang memakai key ini tidak akan bisa mengakses chatbot lagi.`)) return;
        try {
          await apiFetch(`/api/keys/${k.id}`, { method: "DELETE" });
          await loadApiKeys();
          showToast("API key dihapus.");
        } catch (err) {
          showToast(err.message);
        }
      });

      actions.append(toggleBtn, delBtn);
      card.append(info, actions);
      el.apiKeysList.append(card);
    });
  }

  if (el.apiKeyForm) {
    el.apiKeyForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      el.createApiKeyBtn.disabled = true;
      try {
        const res = await apiFetch("/api/keys", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: el.apiKeyName.value.trim(),
            model: el.apiKeyModel.value,
            system_prompt: el.apiKeySystemPrompt.value.trim(),
            allowed_origins: el.apiKeyOrigins.value.trim() || "*",
            daily_limit: Number(el.apiKeyLimit.value) || 200,
          }),
        });
        const data = await res.json();
        const origin = window.location.origin;
        const rawKey = data.raw_key || "";
        const botName = (data.key && data.key.name) || "Asisten OSIRIS";
        el.apiCreatedKeyInput.value = rawKey;
        el.apiEmbedSnippet.value = `<script src="${origin}/widget.js" data-key="${rawKey}" data-title="${botName}"><\/script>`;
        el.apiCurlSnippet.value =
          `curl -X POST "${origin}/api/v1/chat" \\\n` +
          `  -H "Content-Type: application/json" \\\n` +
          `  -H "X-API-Key: ${rawKey}" \\\n` +
          `  -d '{"message":"Halo, ada yang bisa dibantu?"}'`;
        el.apiKeySecretBox.hidden = false;
        el.apiKeyName.value = "";
        el.apiKeySystemPrompt.value = "";
        await loadApiKeys();
        showToast("API Key chatbot berhasil dibuat.");
      } catch (err) {
        showToast(err.message);
      } finally {
        el.createApiKeyBtn.disabled = false;
      }
    });
  }

  if (el.refreshApiKeysBtn) {
    el.refreshApiKeysBtn.addEventListener("click", loadApiKeys);
  }
  if (el.copyCreatedKeyBtn) {
    el.copyCreatedKeyBtn.addEventListener("click", async () => {
      await copyToClipboard(el.apiCreatedKeyInput.value);
      showToast("API Key disalin.");
    });
  }
  if (el.copyEmbedBtn) {
    el.copyEmbedBtn.addEventListener("click", async () => {
      await copyToClipboard(el.apiEmbedSnippet.value);
      showToast("Kode embed widget disalin.");
    });
  }

  el.logoutBtn.addEventListener("click", async () => {
    stopQuotaStream();
    try {
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "same-origin",
        headers: state.token ? { Authorization: `Bearer ${state.token}` } : {},
      });
    } catch (_) {}
    handleUnauthorized();
  });

  el.cancelRenameBtn.addEventListener("click", () => {
    el.renameModal.hidden = true;
  });

  el.renameForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.renameTargetId) return;
    try {
      const res = await apiFetch(`/api/sessions/${state.renameTargetId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: el.renameInput.value.trim() }),
      });
      const { session } = await res.json();
      if (state.activeSessionId === session.id) {
        state.activeSession = session;
        if (state.view === "chat") el.pageTitle.textContent = session.title;
      }
      el.renameModal.hidden = true;
      await loadSessions(el.sessionSearch.value);
      showToast("Nama sesi diperbarui.");
    } catch (err) {
      showToast(err.message);
    }
  });

  if (el.closePreviewBtn) {
    el.closePreviewBtn.addEventListener("click", () => {
      el.previewModal.hidden = true;
      el.previewIframe.srcdoc = "";
    });
  }

  document.querySelectorAll(".preview-vp-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".preview-vp-btn").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      el.previewIframe.style.width = btn.dataset.vp || "100%";
    });
  });

  if (el.previewNewTabBtn) {
    el.previewNewTabBtn.addEventListener("click", () => {
      if (!currentPreviewHtml) return;
      const blob = new Blob([currentPreviewHtml], { type: "text/html;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener");
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    });
  }

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      el.sessionSearch.focus();
    }
    if (e.key === "Escape") {
      el.renameModal.hidden = true;
      el.editUserModal.hidden = true;
      el.resetPwdModal.hidden = true;
      if (el.previewModal && !el.previewModal.hidden) {
        el.previewModal.hidden = true;
        el.previewIframe.srcdoc = "";
      }
      closeMobileDrawer();
    }
  });

  async function initAuthenticatedApp(user) {
    applyRoleUI(user);
    switchView("chat");
    await loadModels();
    const tasks = [loadSessions()];
    if (user.role === "admin") {
      tasks.push(loadSettings(), loadSystemStatus());
    }
    await Promise.all(tasks);
  }

  async function bootstrap() {
    applyTheme(state.theme);

    if (window.location.hash) {
      const params = new URLSearchParams(window.location.hash.slice(1));
      if (params.get("google_token")) {
        state.token = params.get("google_token");
        localStorage.setItem("agydeck_auth_token", state.token);
        history.replaceState(null, "", window.location.pathname);
      }
    }

    try {
      const meRes = await apiFetch("/api/auth/me");
      const { user } = await meRes.json();
      await initAuthenticatedApp(user);
    } catch (err) {
      if (!state.token) {
        handleUnauthorized();
      } else {
        showToast(err?.message || "Gagal terhubung ke server. Coba muat ulang.");
      }
    }
  }

  bootstrap();
})();
