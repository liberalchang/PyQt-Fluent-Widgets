/* Fluent StreamingChat 前端：虚拟挂载 + 惰性高亮 + 长代码折叠 */
(function () {
  "use strict";

  const messagesEl = document.getElementById("messages");
  const jumpBtn = document.getElementById("jumpBottom");

  const UI_TEXT = {
    zh: { copy: "复制", expand: "展开", collapse: "收起", regenerate: "重新生成", delete: "删除", newMessage: "↓ 新消息" },
    en: { copy: "Copy", expand: "Expand", collapse: "Collapse", regenerate: "Regenerate", delete: "Delete", newMessage: "↓ New message" },
  };
  let uiLang = "zh";
  function uiText(key) {
    return (UI_TEXT[uiLang] || UI_TEXT.zh)[key] || UI_TEXT.zh[key];
  }

  /** @type {Map<string, object>} */
  const store = new Map();
  /** @type {string[]} */
  const order = [];

  const ESTIMATE_HEIGHT = 96;
  const CODE_COLLAPSE_LINES = 18;
  const OVERSCAN_PX = 600;

  let stickToBottom = true;
  let bridge = null;
  let rafVirtual = 0;
  let io = null;

  // ---------- Markdown + 公式 ----------

  const mathStore = [];

  function protectMath(src) {
    mathStore.length = 0;
    let s = src.replace(/\$\$([\s\S]+?)\$\$/g, (_, tex) => {
      const i = mathStore.length;
      mathStore.push({ display: true, tex: tex.trim() });
      return `@@MATH${i}@@`;
    });
    s = s.replace(/\$([^$\n]+?)\$/g, (_, tex) => {
      const i = mathStore.length;
      mathStore.push({ display: false, tex: tex.trim() });
      return `@@MATH${i}@@`;
    });
    s = s.replace(/\\\(([\s\S]+?)\\\)/g, (_, tex) => {
      const i = mathStore.length;
      mathStore.push({ display: false, tex: tex.trim() });
      return `@@MATH${i}@@`;
    });
    s = s.replace(/\\\[([\s\S]+?)\\\]/g, (_, tex) => {
      const i = mathStore.length;
      mathStore.push({ display: true, tex: tex.trim() });
      return `@@MATH${i}@@`;
    });
    return s;
  }

  function restoreMath(html) {
    return html.replace(/@@MATH(\d+)@@/g, (_, idx) => {
      const item = mathStore[Number(idx)];
      if (!item) return "";
      try {
        return katex.renderToString(item.tex, {
          displayMode: item.display,
          throwOnError: false,
          strict: "ignore",
        });
      } catch (e) {
        return item.display
          ? `<pre class="math-fallback">${escapeHtml(item.tex)}</pre>`
          : `<code>${escapeHtml(item.tex)}</code>`;
      }
    });
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function softenIncomplete(md, streaming) {
    if (!streaming) return md;
    let s = md;
    const dd = (s.match(/\$\$/g) || []).length;
    if (dd % 2 === 1) {
      const pos = s.lastIndexOf("$$");
      s = s.slice(0, pos) + "＄＄" + s.slice(pos + 2);
    }
    const fences = (s.match(/^```/gm) || []).length;
    if (fences % 2 === 1) s += "\n```";
    return s;
  }

  function renderMarkdown(md, streaming) {
    const softened = softenIncomplete(md || "", streaming);
    const protected_ = protectMath(softened);
    let html = marked.parse(protected_, { breaks: true, gfm: true });
    return restoreMath(html);
  }

  // ---------- 代码块：惰性高亮 + 折叠 ----------

  function highlightCode(code, lang) {
    try {
      if (lang && hljs.getLanguage(lang)) {
        code.innerHTML = hljs.highlight(code.textContent, { language: lang }).value;
        code.classList.add("hljs");
      } else {
        hljs.highlightElement(code);
      }
    } catch (_) {
      /* ignore */
    }
  }

  function enhanceCodeBlocks(root, msgId, opts) {
    const doHighlight = !opts || opts.highlight !== false;
    root.querySelectorAll("pre > code").forEach((code) => {
      const pre = code.parentElement;
      if (pre.closest(".code-block")) return;

      const langMatch = (code.className || "").match(/language-([\w+-]+)/);
      const lang = langMatch ? langMatch[1] : "";
      const raw = code.textContent || "";
      const lineCount = raw.split("\n").length;

      if (doHighlight) highlightCode(code, lang);

      const wrap = document.createElement("div");
      wrap.className = "code-block";
      const header = document.createElement("div");
      header.className = "code-header";
      header.innerHTML =
        `<span>${escapeHtml(lang || "code")}</span>` +
        `<span class="code-header-actions">` +
        (lineCount > CODE_COLLAPSE_LINES
          ? `<button type="button" data-toggle-code="1">${uiText("expand")}</button>`
          : "") +
        `<button type="button" data-copy-code="1">${uiText("copy")}</button>` +
        `</span>`;
      pre.replaceWith(wrap);
      wrap.appendChild(header);
      wrap.appendChild(pre);

      if (lineCount > CODE_COLLAPSE_LINES) {
        wrap.classList.add("collapsed");
        const toggle = header.querySelector("[data-toggle-code]");
        toggle.addEventListener("click", () => {
          wrap.classList.toggle("collapsed");
          toggle.textContent = wrap.classList.contains("collapsed") ? uiText("expand") : uiText("collapse");
        });
      }

      header.querySelector("[data-copy-code]").addEventListener("click", () => {
        copyText(raw);
        if (bridge) bridge.onCopy(msgId || "", raw);
      });
    });
  }

  // ---------- 消息 DOM / 虚拟挂载 ----------

  function avatarLetter(role) {
    return role === "user" ? "U" : "A";
  }

  function createShell(msg) {
    const root = document.createElement("div");
    root.className = `msg ${msg.role} virtual-shell`;
    root.dataset.id = msg.id;
    root.style.minHeight = (msg.cachedHeight || ESTIMATE_HEIGHT) + "px";
    return root;
  }

  function fillMountedContent(msg) {
    const root = msg.el;
    root.innerHTML = "";
    root.className =
      `msg ${msg.role}` +
      (msg.streaming ? " streaming" : "") +
      " virtual-shell mounted";
    root.style.minHeight = "";

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = avatarLetter(msg.role);

    const col = document.createElement("div");
    col.className = "col";

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    // 流式中跳过高亮，结束后再高亮，降低帧成本
    bubble.innerHTML = renderMarkdown(msg.content, msg.streaming);
    if (msg.streaming) {
      bubble.insertAdjacentHTML("beforeend", '<span class="cursor"></span>');
    }
    enhanceCodeBlocks(bubble, msg.id, { highlight: !msg.streaming });

    const actions = document.createElement("div");
    actions.className = "actions";
    actions.hidden = !msg.showActions && !msg.streaming;
    actions.innerHTML =
      `<button type="button" title="${uiText("copy")}" data-act="copy">⧉</button>` +
      `<button type="button" title="${uiText("regenerate")}" data-act="regenerate">↻</button>` +
      `<button type="button" class="danger" title="${uiText("delete")}" data-act="delete">✕</button>`;
    actions.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-act]");
      if (!btn) return;
      const act = btn.dataset.act;
      if (act === "copy") {
        copyText(msg.content || "");
        if (bridge) bridge.onCopy(msg.id, msg.content || "");
      } else if (bridge) {
        bridge.onAction(msg.id, act);
      }
    });

    col.appendChild(bubble);
    col.appendChild(actions);
    root.appendChild(avatar);
    root.appendChild(col);

    // 测量真实高度
    msg.cachedHeight = root.offsetHeight || msg.cachedHeight || ESTIMATE_HEIGHT;
    msg.mounted = true;
  }

  function unmountMessage(msg) {
    if (!msg.mounted || msg.streaming) return;
    const h = msg.el.offsetHeight || msg.cachedHeight || ESTIMATE_HEIGHT;
    msg.cachedHeight = h;
    msg.el.innerHTML = "";
    msg.el.className = `msg ${msg.role} virtual-shell`;
    msg.el.style.minHeight = h + "px";
    msg.mounted = false;
  }

  function mountMessage(msg) {
    if (msg.mounted) {
      // 已挂载则只刷新内容（流式更新路径）
      return;
    }
    fillMountedContent(msg);
  }

  function refreshMounted(msg) {
    if (!msg.mounted) {
      // 离屏更新：只改数据，滚入可视区再渲染
      return;
    }
    fillMountedContent(msg);
  }

  function ensureObserver() {
    if (io) return;
    io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          const id = entry.target.dataset.id;
          const msg = store.get(id);
          if (!msg) return;
          if (entry.isIntersecting) mountMessage(msg);
          else unmountMessage(msg);
        });
      },
      { root: messagesEl, rootMargin: `${OVERSCAN_PX}px 0px`, threshold: 0 }
    );
  }

  function observe(msg) {
    ensureObserver();
    io.observe(msg.el);
  }

  function unobserve(msg) {
    if (io && msg.el) io.unobserve(msg.el);
  }

  function pruneMounted() {
    const rootRect = messagesEl.getBoundingClientRect();
    const top = rootRect.top - OVERSCAN_PX;
    const bottom = rootRect.bottom + OVERSCAN_PX;
    store.forEach((msg) => {
      if (msg.streaming || !msg.mounted) return;
      const r = msg.el.getBoundingClientRect();
      if (r.bottom < top || r.top > bottom) unmountMessage(msg);
    });
  }

  function scheduleVirtualPass() {
    if (rafVirtual) return;
    rafVirtual = requestAnimationFrame(() => {
      rafVirtual = 0;
      store.forEach((msg) => {
        if (msg.streaming && !msg.mounted) mountMessage(msg);
      });
      pruneMounted();
    });
  }

  // ---------- 滚动 ----------

  function nearBottom(threshold) {
    const el = messagesEl;
    return el.scrollHeight - el.scrollTop - el.clientHeight < (threshold || 48);
  }

  function maybeScroll() {
    if (stickToBottom) {
      messagesEl.scrollTop = messagesEl.scrollHeight;
      jumpBtn.hidden = true;
    }
  }

  messagesEl.addEventListener("scroll", () => {
    const next = nearBottom(64);
    if (next !== stickToBottom) {
      stickToBottom = next;
      if (bridge) bridge.onScrollState(stickToBottom);
    }
    jumpBtn.hidden = stickToBottom;
    scheduleVirtualPass();
  }, { passive: true });

  jumpBtn.addEventListener("click", () => {
    stickToBottom = true;
    messagesEl.scrollTop = messagesEl.scrollHeight;
    jumpBtn.hidden = true;
    if (bridge) bridge.onScrollState(true);
  });

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    ta.remove();
  }

  // ---------- ChatAPI ----------

  window.ChatAPI = {
    setTheme(dark, accent) {
      document.documentElement.classList.toggle("dark", !!dark);
      if (accent) document.documentElement.style.setProperty("--accent", accent);
      document.getElementById("hljs-light").disabled = !!dark;
      document.getElementById("hljs-dark").disabled = !dark;
    },

    setLanguage(language) {
      uiLang = String(language || "").toLowerCase().startsWith("en") ? "en" : "zh";
      document.documentElement.lang = uiLang === "en" ? "en" : "zh-CN";
      if (jumpBtn) jumpBtn.textContent = uiText("newMessage");
    },

    appendMessage(msg) {
      const data = {
        id: msg.id,
        role: msg.role || "assistant",
        content: msg.content || "",
        streaming: !!msg.streaming,
        showActions: !!msg.showActions,
        mounted: false,
        cachedHeight: ESTIMATE_HEIGHT,
      };
      data.el = createShell(data);
      store.set(data.id, data);
      order.push(data.id);
      messagesEl.appendChild(data.el);
      observe(data);
      // 流式立即挂载；贴底时只挂最新一条，其余交给 IO / prune
      if (data.streaming || stickToBottom) mountMessage(data);
      maybeScroll();
      scheduleVirtualPass();
    },

    updateMessage(id, content, streaming) {
      const msg = store.get(id);
      if (!msg) return;
      msg.content = content || "";
      if (typeof streaming === "boolean") msg.streaming = streaming;
      if (!msg.mounted) mountMessage(msg);
      else refreshMounted(msg);
      maybeScroll();
    },

    endStream(id, showActions) {
      const msg = store.get(id);
      if (!msg) return;
      msg.streaming = false;
      msg.showActions = !!showActions;
      if (!msg.mounted) mountMessage(msg);
      else refreshMounted(msg); // 最终带高亮重渲染
      maybeScroll();
    },

    removeMessage(id) {
      const msg = store.get(id);
      if (!msg) return;
      unobserve(msg);
      msg.el.remove();
      store.delete(id);
      const idx = order.indexOf(id);
      if (idx >= 0) order.splice(idx, 1);
    },

    clear() {
      if (io) {
        store.forEach((m) => io.unobserve(m.el));
      }
      store.clear();
      order.length = 0;
      messagesEl.innerHTML = "";
      stickToBottom = true;
      jumpBtn.hidden = true;
    },

    scrollToBottom(force) {
      if (force) stickToBottom = true;
      maybeScroll();
    },
  };

  if (window.marked) {
    marked.setOptions({
      breaks: true,
      gfm: true,
      headerIds: false,
      mangle: false,
    });
  }

  function bootBridge() {
    if (typeof qt === "undefined" || !qt.webChannelTransport) {
      window.bridge = {
        onReady() {},
        onCopy() {},
        onAction() {},
        onScrollState() {},
      };
      bridge = window.bridge;
      bridge.onReady();
      return;
    }
    new QWebChannel(qt.webChannelTransport, (channel) => {
      bridge = channel.objects.bridge;
      window.bridge = bridge;
      if (bridge && bridge.onReady) bridge.onReady();
    });
  }

  document.addEventListener("contextmenu", (e) => {
    e.preventDefault();
  }, { capture: true });

  bootBridge();
})();
