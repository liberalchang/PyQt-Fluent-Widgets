(function () {
  'use strict';

  var HEADER_OFFSET = 76; // 60px header + 16px breathing room

  function getHeaderOffset() {
    return window.innerWidth <= 1239 ? 128 : HEADER_OFFSET;
  }

  var META = {
    title: 'PySide6-Fluent-Kit',
    fullName: 'PySide6-Fluent-Kit',
    version: '2.1.1',
    upstreamBase: 'zhiyiYo/PyQt-Fluent-Widgets (GPLv3)',
    repoUrl: 'https://github.com/liberalchang/PySide6-Fluent-Kit',
    pypiUrl: 'https://pypi.org/project/PySide6-Fluent-Kit/',
    releasesUrl: 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases'
  };

  var ASSET_DIMS = window.ASSET_DIMS || Object.create(null);

  var OPTIONAL_EN_SCRIPTS = [
    '../data-official.en.js',
    '../data-custom.en.js',
    '../data-liber.en.js'
  ];

  function loadOptionalScripts(list, done) {
    var remaining = list.length;
    if (!remaining) { done(); return; }
    var finished = false;
    var finish = function () {
      remaining -= 1;
      if (remaining <= 0 && !finished) { finished = true; done(); }
    };
    list.forEach(function (src) {
      var script = document.createElement('script');
      script.src = src;
      script.async = false;
      script.onload = finish;
      script.onerror = finish;
      (document.head || document.documentElement).appendChild(script);
    });
  }

  function boot() {
  var PAGES = []
    .concat(window.DOCS_GUIDES_EN || [])
    .concat(window.DOCS_OFFICIAL_EN || [])
    .concat(window.DOCS_CUSTOM_EN || [])
    .concat(window.DOCS_LIBER_EN || []);

  // Null-prototype maps prevent prototype keys (constructor / __proto__ / toString) from resolving!
  var PAGE_MAP = Object.create(null);
  PAGES.forEach(function (p) { PAGE_MAP[p.id] = p; });

  // Legacy merged anchor aliases -> canonical section/widget anchor on the same page
  var ANCHOR_ALIASES = Object.create(null);
  PAGES.forEach(function (p) {
    var scan = function (list) {
      (list || []).forEach(function (item) {
        (item.aliases || []).forEach(function (oldId) {
          ANCHOR_ALIASES[p.id + '/' + oldId] = item.id;
        });
      });
    };
    scan(p.sections);
    scan(p.widgets);
    (p.widgetGroups || []).forEach(function (g) { scan(g.widgets); });
  });

  var NAV_GROUPS = [
    {
      id: 'grp-start',
      title: 'Getting Started',
      topGroup: 'guide',
      items: [
        { pageId: 'about', label: 'Overview' },
        { pageId: 'quick-start', label: 'Quick Start' },
        { pageId: 'source-install', label: 'Install from Source' },
        { pageId: 'changelog', label: 'Changelog' },
        { pageId: 'differences', label: 'Differences & Coverage' },
        { pageId: 'designer', label: 'Qt Designer Promoted Widgets' },
        { pageId: 'i18n', label: 'Internationalization' },
        { pageId: 'faq', label: 'FAQ' }
      ]
    },
    {
      id: 'grp-inputs',
      title: 'Basic Inputs',
      topGroup: 'official',
      items: [
        { pageId: 'buttons', label: 'Buttons' },
        { pageId: 'selection', label: 'Check Boxes / Radio / Toggles' },
        { pageId: 'combos', label: 'Combo Boxes' },
        { pageId: 'sliders', label: 'Sliders & Numeric Inputs', tag: 'enhanced' },
        { pageId: 'text-inputs', label: 'Text & Label Inputs', tag: 'enhanced' },
        { pageId: 'liber-input', label: 'Extended Inputs (M3/M8)', tag: 'custom' },
        { pageId: 'labels-icons', label: 'Labels & Icons' }
      ]
    },
    {
      id: 'grp-layout',
      title: 'Layout & Cards',
      topGroup: 'official',
      items: [
        { pageId: 'cards-layout', label: 'Cards & Layout' },
        { pageId: 'liber-layout', label: 'Adaptive & Dock Layouts (M5)', tag: 'custom' },
        { pageId: 'workspace-tools', label: 'Workspace & Docking Shell (M14)', tag: 'custom' },
        { pageId: 'splitter', label: 'Splitters', tag: 'custom' }
      ]
    },
    {
      id: 'grp-nav',
      title: 'Windows & Navigation',
      topGroup: 'official',
      items: [
        { pageId: 'windows', label: 'Fluent Windows' },
        { pageId: 'top-navigation', label: 'Top Navigation', tag: 'custom' },
        { pageId: 'liber-navigation', label: 'Top Navigation Lite Mode (M2)', tag: 'enhanced' },
        { pageId: 'drawer-window', label: 'Drawer Window', tag: 'custom' },
        { pageId: 'hybrid-window', label: 'QML Hybrid Window', tag: 'custom' },
        { pageId: 'liber-windows', label: 'Window Extensions (Gallery Sync)', tag: 'custom' },
        { pageId: 'navigation-widgets', label: 'Navigation Widgets' },
        { pageId: 'menu-bar', label: 'Menu Bar', tag: 'custom' },
        { pageId: 'command-bar', label: 'Command Bar', tag: 'enhanced' },
        { pageId: 'liber-command', label: 'Command System (M6)', tag: 'enhanced' },
        { pageId: 'tool-panel', label: 'Tool Panel', tag: 'custom' }
      ]
    },
    {
      id: 'grp-feedback',
      title: 'Feedback & Overlays',
      topGroup: 'official',
      items: [
        { pageId: 'feedback', label: 'Info Bars & Badges' },
        { pageId: 'liber-feedback', label: 'State Views & Skeletons (M3)', tag: 'custom' },
        { pageId: 'flyout-menu', label: 'Tooltips / Flyouts / Menus' },
        { pageId: 'progress', label: 'Progress Indicators' }
      ]
    },
    {
      id: 'grp-data',
      title: 'Data Views, Tables & Forms',
      topGroup: 'official',
      items: [
        { pageId: 'data-views', label: 'Lists / Trees / Tables', tag: 'enhanced' },
        { pageId: 'liber-data', label: 'Data Grid / Property / Form (M4)', tag: 'enhanced' },
        { pageId: 'data-workspace', label: 'Data Workspace & App Workflows (M14/M28)', tag: 'custom' },
        { pageId: 'tabs-scroll', label: 'Tabs / Paging / Scrolling' }
      ]
    },
    {
      id: 'grp-dialog',
      title: 'Date & Dialogs',
      topGroup: 'official',
      items: [
        { pageId: 'date-time', label: 'Date & Time' },
        { pageId: 'dialogs', label: 'Dialogs & MessageBoxes' },
        { pageId: 'color-pickers', label: 'Extended Color Pickers', tag: 'custom' }
      ]
    },
    {
      id: 'grp-settings',
      title: 'Settings, Materials & Media',
      topGroup: 'official',
      items: [
        { pageId: 'settings', label: 'Setting Cards' },
        { pageId: 'material-media', label: 'Acrylic & Multimedia' }
      ]
    },
    {
      id: 'grp-viz',
      title: 'Charts & Drawing',
      topGroup: 'custom',
      items: [
        { pageId: 'vispy', label: 'Vispy 2D/3D & Drawing', tag: 'custom' },
        { pageId: 'liber-drawing', label: 'Multi-format 3D Scenes (M7/M9)', tag: 'custom' },
        { pageId: 'echarts', label: 'ECharts Charts', tag: 'custom' },
        { pageId: 'liber-charts', label: 'ECharts Management & Fallback', tag: 'custom' }
      ]
    },
    {
      id: 'grp-chat',
      title: 'Chat & AI',
      topGroup: 'custom',
      items: [
        { pageId: 'chat-streaming', label: 'Streaming Chat (WebEngine)', tag: 'custom' },
        { pageId: 'chat-native', label: 'Native Chat (Qt)', tag: 'custom' },
        { pageId: 'liber-ai', label: 'AI Assistant & Cards (M8)', tag: 'custom' },
        { pageId: 'ai-conversations', label: 'Multi-session AI Workspace (M16)', tag: 'custom' }
      ]
    },
    {
      id: 'grp-common',
      title: 'Common & Extended Icons',
      topGroup: 'official',
      items: [
        { pageId: 'common-utils', label: 'Theme / Config / Router' },
        { pageId: 'icon', label: 'Icon Guide' },
        { pageId: 'theme', label: 'Theme & Styling' },
        { pageId: 'config', label: 'QConfig' },
        { pageId: 'extra-icons', label: 'AntDesignIcon & DrawIcon', tag: 'custom' },
        { pageId: 'liber-icons', label: 'Icon Library Browser (Gallery Sync)', tag: 'custom' }
      ]
    }
  ];

  var ORDERED_PAGE_IDS = [];
  NAV_GROUPS.forEach(function (g) {
    g.items.forEach(function (item) {
      if (PAGE_MAP[item.pageId]) ORDERED_PAGE_IDS.push(item.pageId);
    });
  });

  // DOM refs
  var header = document.getElementById('site-header');
  var layoutEl = document.querySelector('.layout');
  var sidebar = document.getElementById('sidebar');
  var sidebarContent = document.getElementById('sidebar-content');
  var sidebarScrim = document.getElementById('sidebar-scrim');
  var mobileMenuBtn = document.getElementById('mobile-menu-btn');
  var mobileSearchBtn = document.getElementById('mobile-search-btn');
  var mobileOutlineToggle = document.getElementById('mobile-outline-toggle');
  var mobileOutlinePanel = document.getElementById('mobile-outline-panel');
  var docMain = document.getElementById('doc-main');
  var docArticle = document.getElementById('doc-article');
  var docFooter = document.getElementById('doc-footer');
  var outlineNav = document.getElementById('outline-nav');
  var outlineAside = document.querySelector('.outline');
  var themeToggle = document.getElementById('theme-toggle');
  var skipBtn = document.getElementById('skip-to-content');
  var searchTrigger = document.getElementById('search-trigger');
  var searchModal = document.getElementById('search-modal');
  var searchDialog = searchModal ? searchModal.querySelector('.search-dialog') : null;
  var searchInput = document.getElementById('search-input');
  var searchResults = document.getElementById('search-results');
  var lightbox = document.getElementById('lightbox');
  var lightboxImg = document.getElementById('lightbox-img');
  var lightboxCaption = document.getElementById('lightbox-caption');
  var lightboxClose = document.getElementById('lightbox-close');
  var toastEl = document.getElementById('toast');

  var currentPageId = '';
  var currentOutlineItems = [];
  var scrollRaf = 0;
  var toastTimer = 0;
  var lastFocusedEl = null;
  var searchSelectedIdx = 0;
  var currentSearchHits = [];
  var collapsedGroups = loadCollapsedGroups();

  // Explicit navigation anchor lock: prevents bottom-of-page heuristic from overriding
  // explicit deep-link/click highlights (e.g. #/about/repos at 1440x900 or 1920x1080)
  // AND enables guarded image-load re-alignment while user hasn't scrolled away.
  var lockedAnchorId = '';
  var lockedScrollY = 0;
  var userInteractedSinceLock = false;
  var currentRouteKey = '';
  var currentRenderSeq = 0;

  function loadCollapsedGroups() {
    try {
      var raw = sessionStorage.getItem('qfw-collapsed-groups');
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') return parsed;
      }
    } catch (e) {}
    return {};
  }

  function saveCollapsedGroups() {
    try {
      sessionStorage.setItem('qfw-collapsed-groups', JSON.stringify(collapsedGroups));
    } catch (e) {}
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function resolveAssetSrc(src) {
    if (!src) return src;
    if (/^(?:https?:)?\/\//.test(src) || src.indexOf('data:') === 0) return src;
    if (src.indexOf('../') === 0 || src.indexOf('/') === 0) return src;
    if (src.indexOf('assets/en/') === 0) return '../' + src;
    if (src.indexOf('assets/') === 0) return '../assets/en/' + src.slice('assets/'.length);
    return src;
  }

  function formatInlineCode(text) {
    // Split on backtick spans first so URLs inside inline <code> are not auto-linked
    var parts = String(text == null ? '' : text).split(/(`[^`]+`)/g);
    return parts.map(function (part) {
      if (part.length >= 2 && part.charAt(0) === '`' && part.charAt(part.length - 1) === '`') {
        return '<code>' + escapeHtml(part.slice(1, -1)) + '</code>';
      }
      var safe = escapeHtml(part);
      safe = safe.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      safe = safe.replace(/\[([^\]]+)\]\(#\/([a-z0-9-]+(?:\/[a-zA-Z0-9_-]+)?)\)/g, function (_m, label, route) {
        return '<a href="#/' + route + '">' + label + '</a>';
      });
      return safe.replace(/https?:\/\/[^\s<>"'()]+/g, function (url) {
        return '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + url + '</a>';
      });
    }).join('');
  }

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 1800);
  }

  /* Focus trap & inert helpers */
  function setInert(el, state) {
    if (!el) return;
    if ('inert' in el) el.inert = !!state;
    if (state) el.setAttribute('aria-hidden', 'true');
    else el.removeAttribute('aria-hidden');
  }

  function getFocusable(container) {
    if (!container) return [];
    return Array.prototype.slice.call(
      container.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
    ).filter(function (el) {
      if (el.hidden) return false;
      var style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
      return el.getClientRects().length > 0;
    });
  }

  function trapTab(e, container) {
    if (e.key !== 'Tab') return;
    var items = getFocusable(container);
    if (!items.length) return;
    var first = items[0];
    var last = items[items.length - 1];
    if (e.shiftKey) {
      if (document.activeElement === first || !container.contains(document.activeElement)) {
        e.preventDefault();
        last.focus();
      }
    } else {
      if (document.activeElement === last || !container.contains(document.activeElement)) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  /* Lightweight syntax highlighter */
  var PY_KW = /^(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|self)$/;
  var SH_KW = /^(?:cd|git|python|pip|build|twine|mkdir|rm|ls|echo|set|export|if|then|fi|for|do|done|throw|Get-Item|Get-ChildItem|Select-Object)$/;

  function highlightLine(line, lang) {
    if (!line) return '';
    var isPy = lang === 'python' || lang === 'py';
    var isSh = lang === 'shell' || lang === 'bash' || lang === 'sh' || lang === 'powershell' || lang === 'ps1';
    if (!isPy && !isSh) return escapeHtml(line);

    var re = isPy
      ? /(#.*$)|(""".*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(@[A-Za-z_]\w*)|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_]\w*)\b/g
      : /(#.*$)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(\$[A-Za-z_][A-Za-z0-9_:]*)|\b([A-Za-z_][A-Za-z0-9_-]*)\b/g;

    var out = '';
    var last = 0;
    var m;
    while ((m = re.exec(line)) !== null) {
      if (m.index > last) out += escapeHtml(line.slice(last, m.index));
      if (m[1] !== undefined) {
        out += '<span class="tok-cmt">' + escapeHtml(m[1]) + '</span>';
      } else if (m[2] !== undefined) {
        out += '<span class="tok-str">' + escapeHtml(m[2]) + '</span>';
      } else if (isPy && m[3] !== undefined) {
        out += '<span class="tok-dec">' + escapeHtml(m[3]) + '</span>';
      } else if (isPy && m[4] !== undefined) {
        out += '<span class="tok-num">' + escapeHtml(m[4]) + '</span>';
      } else if (isPy && m[5] !== undefined) {
        var word = m[5];
        var nextCh = line.charAt(re.lastIndex);
        if (PY_KW.test(word)) out += '<span class="tok-kw">' + escapeHtml(word) + '</span>';
        else if (/^[A-Z][A-Za-z0-9_]*$/.test(word)) out += '<span class="tok-cls">' + escapeHtml(word) + '</span>';
        else if (nextCh === '(') out += '<span class="tok-fn">' + escapeHtml(word) + '</span>';
        else out += escapeHtml(word);
      } else if (isSh && m[3] !== undefined) {
        out += '<span class="tok-dec">' + escapeHtml(m[3]) + '</span>';
      } else if (isSh && m[4] !== undefined) {
        var shw = m[4];
        if (SH_KW.test(shw)) out += '<span class="tok-kw">' + escapeHtml(shw) + '</span>';
        else out += escapeHtml(shw);
      }
      last = re.lastIndex;
    }
    if (last < line.length) out += escapeHtml(line.slice(last));
    return out;
  }

  function renderCodeBlock(block) {
    var lang = (block.lang || 'python').toLowerCase();
    var title = block.title || '';
    var kindLabel = block.kind === 'standalone' ? 'Standalone' : (block.kind === 'snippet' ? 'Snippet' : '');
    var rawCode = String(block.code || '').replace(/\r\n/g, '\n').replace(/\n$/, '');
    var lines = rawCode.split('\n');
    var codeHtml = lines.map(function (ln, idx) {
      return (
        '<span class="code-line">' +
          '<span class="line-num" aria-hidden="true">' + (idx + 1) + '</span>' +
          '<span class="line-code">' + highlightLine(ln, lang) + '</span>' +
        '</span>'
      );
    }).join('');

    return (
      '<div class="code-block" data-lang="' + escapeHtml(lang) + '">' +
        '<div class="code-head">' +
          '<div class="code-head-left">' +
            '<span class="code-lang-pill">' + escapeHtml(lang) + '</span>' +
            (kindLabel ? '<span class="code-kind-pill">' + escapeHtml(kindLabel) + '</span>' : '') +
            (title ? '<span>' + escapeHtml(title) + '</span>' : '') +
          '</div>' +
          '<button class="copy-btn" type="button" data-copy aria-label="Copy code">' +
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>' +
            '<span class="copy-label">Copy</span>' +
          '</button>' +
        '</div>' +
        '<div class="code-scroll"><pre><code>' + codeHtml + '</code></pre></div>' +
        '<textarea class="raw-code-store" hidden readonly aria-hidden="true">' + escapeHtml(rawCode) + '</textarea>' +
      '</div>'
    );
  }

  function renderBadge(type) {
    if (!type) return '';
    var map = {
      official: ['badge-official', 'Official'],
      custom: ['badge-custom', 'Custom'],
      enhanced: ['badge-enhanced', 'Enhanced'],
      optional: ['badge-optional', 'Optional dependency']
    };
    var info = map[type];
    if (!info) return '<span class="badge badge-optional">' + escapeHtml(type) + '</span>';
    return '<span class="badge ' + info[0] + '">' + escapeHtml(info[1]) + '</span>';
  }

  function renderImages(images) {
    if (!images || !images.length) return '';
    var galleryCls = images.length > 1 ? ' is-gallery' : '';
    var figs = images.map(function (img) {
      var src = resolveAssetSrc(img.src);
      var dims = ASSET_DIMS[img.src] || ASSET_DIMS[src] || (img.width && img.height ? [img.width, img.height] : null);
      var dimAttrs = dims ? ' width="' + dims[0] + '" height="' + dims[1] + '"' : '';
      return (
        '<figure class="preview-fig">' +
          '<button class="preview-btn" type="button" data-zoom-src="' + escapeHtml(src) + '" data-zoom-caption="' + escapeHtml(img.caption || img.alt || '') + '">' +
            '<img src="' + escapeHtml(src) + '" alt="' + escapeHtml(img.alt || img.caption || '') + '"' + dimAttrs + ' decoding="async">' +
          '</button>' +
          (img.caption ? '<figcaption>' + escapeHtml(img.caption) + '</figcaption>' : '') +
        '</figure>'
      );
    }).join('');
    return '<div class="preview-stage' + galleryCls + '">' + figs + '</div>';
  }

  function renderTable(table) {
    var head = table.headers.map(function (h) {
      return '<th>' + escapeHtml(h) + '</th>';
    }).join('');
    var body = table.rows.map(function (row) {
      return '<tr>' + row.map(function (cell) {
        return '<td>' + formatInlineCode(cell) + '</td>';
      }).join('') + '</tr>';
    }).join('');
    return '<div class="table-wrap"><table><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
  }

  function renderCallout(c) {
    var cls = c.type === 'warn' ? 'callout is-warn' : 'callout';
    return '<div class="' + cls + '"><p>' + formatInlineCode(c.text) + '</p></div>';
  }

  function renderSwitcher(sw) {
    var saved = '';
    try { saved = sessionStorage.getItem('qfw-sw-' + sw.id) || ''; } catch (e) {}
    var activeOpt = sw.options.find(function (o) { return o.key === saved; }) || sw.options[0];
    var btns = sw.options.map(function (o) {
      var selected = o.key === activeOpt.key;
      return (
        '<button type="button" role="tab" aria-selected="' + (selected ? 'true' : 'false') + '" ' +
        'data-sw-id="' + escapeHtml(sw.id) + '" data-sw-key="' + escapeHtml(o.key) + '">' +
        escapeHtml(o.label) +
        '</button>'
      );
    }).join('');
    return (
      '<div class="switcher-wrap" data-switcher="' + escapeHtml(sw.id) + '">' +
        '<div class="segmented" role="tablist" aria-label="' + escapeHtml(sw.label || 'Options') + '">' + btns + '</div>' +
        (activeOpt.note ? '<p class="doc-note" data-sw-note>' + formatInlineCode(activeOpt.note) + '</p>' : '<p class="doc-note" data-sw-note hidden></p>') +
        '<div data-sw-code>' + renderCodeBlock({ title: activeOpt.label, lang: activeOpt.lang || 'shell', code: activeOpt.code }) + '</div>' +
      '</div>'
    );
  }

  function anchorIconSvg() {
    return '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>';
  }

  function renderWidgetEntry(page, w) {
    var html = '<section class="widget-entry" id="' + escapeHtml(w.id) + '">';
    html += '<div class="section-heading-row">';
    html += '<h2>' + escapeHtml(w.name) + '</h2>';
    html += '<a class="anchor-link" href="#/' + escapeHtml(page.id) + '/' + escapeHtml(w.id) + '" data-copy-anchor aria-label="Go to ' + escapeHtml(w.name) + '" title="Copy link to this widget">' + anchorIconSvg() + '</a>';
    if (w.origin) html += renderBadge(w.origin);
    if (w.extraDep) html += '<span class="badge badge-optional">' + escapeHtml(w.extraDep) + '</span>';
    html += '</div>';

    if (w.images && w.images.length) {
      html += renderImages(w.images);
    }

    if (w.summary) html += '<p>' + formatInlineCode(w.summary) + '</p>';
    if (w.difference) html += '<p><strong>Difference from similar widgets:</strong> ' + formatInlineCode(w.difference) + '</p>';

    if (w.api) {
      var rows = [];
      if (w.api.importPath) rows.push(['Import', '<code>' + escapeHtml(w.api.importPath) + '</code>']);
      if (w.api.signature) rows.push(['Signature', '<code>' + escapeHtml(w.api.signature) + '</code>']);
      if (w.api.methods) rows.push(['Common methods', formatInlineCode(w.api.methods)]);
      if (w.api.signals) rows.push(['Signals', formatInlineCode(w.api.signals)]);
      if (w.api.scenes) rows.push(['Use cases', formatInlineCode(w.api.scenes)]);
      if (rows.length) {
        html += '<div class="api-spec">' + rows.map(function (r) {
          return '<div class="api-row"><div class="api-key">' + r[0] + '</div><div class="api-val">' + r[1] + '</div></div>';
        }).join('') + '</div>';
      }
    }

    if (w.notes && w.notes.length) {
      html += '<ul>' + w.notes.map(function (n) { return '<li>' + formatInlineCode(n) + '</li>'; }).join('') + '</ul>';
    }

    if (w.examples && w.examples.length) {
      w.examples.forEach(function (ex) {
        if (ex.label) html += '<h3>' + escapeHtml(ex.label) + '</h3>';
        html += renderCodeBlock({ title: ex.title || w.name, lang: ex.lang || 'python', kind: ex.kind, code: ex.code });
      });
    } else if (w.code) {
      html += renderCodeBlock({ title: w.codeTitle || 'Python example', lang: 'python', kind: w.codeKind, code: w.code });
    }

    html += '</section>';
    return html;
  }

  function renderSection(page, sec) {
    var html = '<section class="section-block" id="' + escapeHtml(sec.id) + '">';
    html += '<div class="section-heading-row">';
    html += '<h2>' + escapeHtml(sec.heading) + '</h2>';
    html += '<a class="anchor-link" href="#/' + escapeHtml(page.id) + '/' + escapeHtml(sec.id) + '" data-copy-anchor aria-label="Go to ' + escapeHtml(sec.heading) + '">' + anchorIconSvg() + '</a>';
    html += '</div>';

    if (sec.paragraphs) sec.paragraphs.forEach(function (p) { html += '<p>' + formatInlineCode(p) + '</p>'; });
    if (sec.callout) html += renderCallout(sec.callout);
    if (sec.switcher) html += renderSwitcher(sec.switcher);
    if (sec.paragraphsAfter) sec.paragraphsAfter.forEach(function (p) { html += '<p>' + formatInlineCode(p) + '</p>'; });
    if (sec.images) html += renderImages(sec.images);
    if (sec.bullets) html += '<ul>' + sec.bullets.map(function (b) { return '<li>' + formatInlineCode(b) + '</li>'; }).join('') + '</ul>';
    if (sec.table) html += renderTable(sec.table);
    if (sec.codeBlocks) sec.codeBlocks.forEach(function (cb) { html += renderCodeBlock(cb); });
    html += '</section>';
    return html;
  }

  function renderSidebar() {
    var activeGroupId = '';
    NAV_GROUPS.forEach(function (g) {
      if (g.items.some(function (it) { return it.pageId === currentPageId; })) activeGroupId = g.id;
    });
    if (activeGroupId && collapsedGroups[activeGroupId]) collapsedGroups[activeGroupId] = false;

    var chevronSvg = '<svg class="nav-group-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>';

    sidebarContent.innerHTML = NAV_GROUPS.map(function (g) {
      var isCollapsed = !!collapsedGroups[g.id];
      var listHtml = g.items.map(function (item) {
        var active = item.pageId === currentPageId;
        var tagHtml = '';
        if (item.tag === 'custom') tagHtml = '<span class="nav-tag nav-tag-custom">Custom</span>';
        else if (item.tag === 'enhanced') tagHtml = '<span class="nav-tag nav-tag-enhanced">Enhanced</span>';
        return (
          '<li>' +
            '<a class="nav-item-link' + (active ? ' is-active' : '') + '" href="#/' + escapeHtml(item.pageId) + '"' + (active ? ' aria-current="page"' : '') + '>' +
              '<span>' + escapeHtml(item.label) + '</span>' + tagHtml +
            '</a>' +
          '</li>'
        );
      }).join('');

      return (
        '<div class="nav-group' + (isCollapsed ? ' is-collapsed' : '') + '" data-group-id="' + escapeHtml(g.id) + '">' +
          '<button class="nav-group-btn" type="button" aria-expanded="' + (isCollapsed ? 'false' : 'true') + '" data-toggle-group="' + escapeHtml(g.id) + '">' +
            '<span>' + escapeHtml(g.title) + '</span>' + chevronSvg +
          '</button>' +
          '<ul class="nav-group-list">' + listHtml + '</ul>' +
        '</div>'
      );
    }).join('');

    var topGroup = 'guide';
    if (currentPageId === 'quick-start' || currentPageId === 'source-install') topGroup = 'install';
    else if (PAGE_MAP[currentPageId]) topGroup = PAGE_MAP[currentPageId].topGroup || 'guide';

    document.querySelectorAll('.top-nav a[data-top-group], .sidebar-mobile-nav a[data-mobile-nav]').forEach(function (a) {
      var g = a.getAttribute('data-top-group') || a.getAttribute('data-mobile-nav');
      a.classList.toggle('is-active', g === topGroup);
    });
  }

  function renderPage(page, missingAnchor) {
    var html = '';
    currentOutlineItems = [];

    if (missingAnchor) {
      html += (
        '<div class="anchor-warn" role="alert">' +
          '<span>Anchor <code>' + escapeHtml(missingAnchor) + '</code> was not found on this page; showing the top of the page.</span>' +
          '<a href="#/' + escapeHtml(page.id) + '">Clear invalid anchor</a>' +
        '</div>'
      );
    }

    if (page.isHome) {
      html += '<div class="hero-panel">';
      html += '<div class="hero-kicker">' + escapeHtml(META.fullName) + ' · v' + escapeHtml(META.version) + '</div>';
      html += '<h1 class="hero-title">Fluent Design Desktop Widget Library<br><span>PySide6 Extended Documentation</span></h1>';
      html += '<p class="doc-lead">' + formatInlineCode(page.lead) + '</p>';
      html += '<div class="hero-actions">';
      html += '<a class="btn-primary" href="#/quick-start">Quick Start</a>';
      html += '<a class="btn-secondary" href="#/quick-start/download-gallery">Run / Get Gallery</a>';
      html += '<a class="btn-secondary" href="' + escapeHtml(META.releasesUrl) + '" target="_blank" rel="noopener noreferrer">GitHub Releases</a>';
      html += '<a class="btn-secondary" href="#/vispy">Browse Custom Widgets</a>';
      html += '<a class="btn-secondary" href="#/buttons">Browse Official Widgets</a>';
      html += '</div>';
      if (page.stats) {
        html += '<div class="stats-strip">' + page.stats.map(function (s) {
          return '<div class="stat-cell"><div class="stat-num">' + escapeHtml(s.num) + '</div><div class="stat-label">' + escapeHtml(s.label) + '</div></div>';
        }).join('') + '</div>';
      }
      html += '</div>';

      if (page.callout) html += renderCallout(page.callout);

      if (page.overviewItems) {
        html += '<div class="overview-grid">' + page.overviewItems.map(function (it) {
          return (
            '<div class="overview-item">' +
              '<h3>' + escapeHtml(it.title) + '</h3>' +
              '<p>' + formatInlineCode(it.desc) + '</p>' +
              '<a href="' + escapeHtml(it.href) + '">' + escapeHtml(it.linkText) + ' →</a>' +
            '</div>'
          );
        }).join('') + '</div>';
      }
    } else {
      html += '<div class="doc-breadcrumb"><span>' + escapeHtml(page.category || 'Documentation') + '</span><span class="sep">/</span><span>' + escapeHtml(page.title) + '</span></div>';
      html += '<h1>' + escapeHtml(page.title) + '</h1>';
      html += '<p class="doc-lead">' + formatInlineCode(page.lead) + '</p>';
      if (page.module || page.importHint || page.extraDep) {
        html += '<div class="page-meta-bar">';
        if (page.module) html += '<span>Module <code>' + escapeHtml(page.module) + '</code></span>';
        if (page.importHint) html += '<span>Import <code>' + escapeHtml(page.importHint) + '</code></span>';
        if (page.origin) html += renderBadge(page.origin);
        if (page.extraDep) html += '<span class="badge badge-optional">' + escapeHtml(page.extraDep) + '</span>';
        html += '</div>';
      }
      if (page.callout) html += renderCallout(page.callout);
      if (page.images && page.images.length) html += renderImages(page.images);
    }

    if (page.sections) {
      page.sections.forEach(function (sec) {
        html += renderSection(page, sec);
        currentOutlineItems.push({ id: sec.id, label: sec.heading, group: '' });
      });
    }

    if (page.widgetGroups) {
      page.widgetGroups.forEach(function (wg) {
        if (wg.title) html += '<div class="group-banner">' + escapeHtml(wg.title) + '</div>';
        wg.widgets.forEach(function (w) {
          html += renderWidgetEntry(page, w);
          currentOutlineItems.push({ id: w.id, label: w.outlineLabel || w.name, group: wg.title || '' });
        });
      });
    }

    if (page.widgets) {
      page.widgets.forEach(function (w) {
        html += renderWidgetEntry(page, w);
        currentOutlineItems.push({ id: w.id, label: w.outlineLabel || w.name, group: '' });
      });
    }

    docArticle.innerHTML = html;
    currentRenderSeq += 1;
    var boundSeq = currentRenderSeq;
    var boundRouteKey = currentRouteKey;

    // Guarded image-load re-alignment ONLY for explicit anchor routes while user hasn't scrolled away
    docArticle.querySelectorAll('img').forEach(function (img) {
      if (!img.complete) {
        img.addEventListener('load', function () {
          if (
            boundSeq !== currentRenderSeq ||
            boundRouteKey !== currentRouteKey ||
            !lockedAnchorId ||
            userInteractedSinceLock
          ) {
            return;
          }
          var el = findArticleAnchor(lockedAnchorId);
          if (el) {
            var y = Math.max(0, el.getBoundingClientRect().top + window.scrollY - getHeaderOffset());
            window.scrollTo({ top: y, behavior: 'auto' });
            lockedScrollY = window.scrollY;
            setActiveOutline(lockedAnchorId);
          }
        }, { once: true });
      }
    });

    // Bind switchers
    if (page.sections) {
      page.sections.forEach(function (sec) {
        if (!sec.switcher) return;
        var sw = sec.switcher;
        var wrap = docArticle.querySelector('[data-switcher="' + sw.id + '"]');
        if (!wrap) return;
        wrap.querySelectorAll('button[data-sw-key]').forEach(function (btn) {
          btn.addEventListener('click', function () {
            var key = btn.getAttribute('data-sw-key');
            var opt = sw.options.find(function (o) { return o.key === key; });
            if (!opt) return;
            try { sessionStorage.setItem('qfw-sw-' + sw.id, key); } catch (e) {}
            wrap.querySelectorAll('button[data-sw-key]').forEach(function (b) {
              b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
            });
            var noteEl = wrap.querySelector('[data-sw-note]');
            if (opt.note) {
              noteEl.innerHTML = formatInlineCode(opt.note);
              noteEl.hidden = false;
            } else {
              noteEl.hidden = true;
            }
            wrap.querySelector('[data-sw-code]').innerHTML = renderCodeBlock({
              title: opt.label,
              lang: opt.lang || 'shell',
              code: opt.code
            });
          });
        });
      });
    }

    renderOutline(page);
    renderFooter(page);
  }

  function renderNotFound(rawHash, reason) {
    currentOutlineItems = [];
    lockedAnchorId = '';
    outlineNav.innerHTML = '';
    mobileOutlinePanel.innerHTML = '';
    docArticle.innerHTML =
      '<div class="not-found-box">' +
        '<h1>Page not found</h1>' +
        '<p>' + escapeHtml(reason || 'The requested address does not exist or has moved.') + '</p>' +
        '<p>Route: <code>' + escapeHtml(rawHash) + '</code></p>' +
        '<div class="hero-actions" style="justify-content:center">' +
          '<a class="btn-primary" href="#/about">Back to Overview</a>' +
          '<button class="btn-secondary" type="button" data-open-search>Open global search</button>' +
        '</div>' +
      '</div>';
    docFooter.innerHTML = '';
    document.title = 'Page not found | ' + META.title;
  }

  function renderOutline(page) {
    if (!currentOutlineItems.length) {
      outlineNav.innerHTML = '<div class="outline-group-label" style="color:var(--text-muted);font-weight:400">No sections</div>';
      mobileOutlinePanel.innerHTML = '';
      return;
    }

    var lastGroup = null;
    var desktopHtml = '';
    var mobileHtml = '';
    currentOutlineItems.forEach(function (item) {
      if (item.group && item.group !== lastGroup) {
        desktopHtml += '<div class="outline-group-label">' + escapeHtml(item.group) + '</div>';
        lastGroup = item.group;
      }
      desktopHtml += '<a href="#/' + escapeHtml(page.id) + '/' + escapeHtml(item.id) + '" data-outline-id="' + escapeHtml(item.id) + '">' + escapeHtml(item.label) + '</a>';
      mobileHtml += '<a href="#/' + escapeHtml(page.id) + '/' + escapeHtml(item.id) + '" data-outline-id="' + escapeHtml(item.id) + '">' + escapeHtml(item.label) + '</a>';
    });

    outlineNav.innerHTML = desktopHtml;
    mobileOutlinePanel.innerHTML = mobileHtml;
  }

  function setActiveOutline(anchorId) {
    document.querySelectorAll('[data-outline-id]').forEach(function (a) {
      var active = a.getAttribute('data-outline-id') === anchorId;
      a.classList.toggle('is-active', active);
    });
  }

  function releaseLock() {
    lockedAnchorId = '';
    userInteractedSinceLock = true;
  }

  function updateScrollSpy() {
    scrollRaf = 0;
    header.classList.toggle('is-scrolled', window.scrollY > 8);
    if (!currentOutlineItems.length) return;

    // Respect explicit deep-link/click selection while user hasn't scrolled away
    if (lockedAnchorId && !userInteractedSinceLock) {
      if (Math.abs(window.scrollY - lockedScrollY) <= 6) {
        setActiveOutline(lockedAnchorId);
        return;
      }
      releaseLock();
    }

    var docH = document.documentElement.scrollHeight;
    var winH = window.innerHeight;
    var nearBottom = userInteractedSinceLock && (window.scrollY + winH >= docH - 24);
    if (nearBottom) {
      setActiveOutline(currentOutlineItems[currentOutlineItems.length - 1].id);
      return;
    }

    var threshold = getHeaderOffset() + 36;
    var chosen = currentOutlineItems[0].id;
    for (var i = 0; i < currentOutlineItems.length; i++) {
      var el = findArticleAnchor(currentOutlineItems[i].id);
      if (!el) continue;
      if (el.getBoundingClientRect().top <= threshold) chosen = currentOutlineItems[i].id;
      else break;
    }
    setActiveOutline(chosen);
  }

  function onScroll() {
    if (!scrollRaf) scrollRaf = window.requestAnimationFrame(updateScrollSpy);
  }

  function renderFooter(page) {
    var idx = ORDERED_PAGE_IDS.indexOf(page.id);
    var prev = idx > 0 ? PAGE_MAP[ORDERED_PAGE_IDS[idx - 1]] : null;
    var next = idx >= 0 && idx < ORDERED_PAGE_IDS.length - 1 ? PAGE_MAP[ORDERED_PAGE_IDS[idx + 1]] : null;
    var pager = '<div class="pager">';
    pager += prev
      ? '<a class="pager-link" href="#/' + escapeHtml(prev.id) + '"><span class="pager-label">← Previous</span><span class="pager-title">' + escapeHtml(prev.title) + '</span></a>'
      : '<div></div>';
    pager += next
      ? '<a class="pager-link is-next" href="#/' + escapeHtml(next.id) + '"><span class="pager-label">Next →</span><span class="pager-title">' + escapeHtml(next.title) + '</span></a>'
      : '<div></div>';
    pager += '</div>';
    pager += '<p class="footer-note">Distribution <code>' + escapeHtml(META.fullName) + '</code> ' + escapeHtml(META.version) + ' · Based on ' + escapeHtml(META.upstreamBase) + ' · GPLv3 for non-commercial use</p>';
    docFooter.innerHTML = pager;
  }

  function findArticleAnchor(anchorId) {
    if (!anchorId) return null;
    var el = document.getElementById(anchorId);
    if (!el || !docArticle.contains(el)) return null;
    return el;
  }

  function parseRoute(hashStr) {
    var raw = String(hashStr || '');
    if (!raw || raw === '#' || raw === '#/') {
      return { ok: true, pageId: 'about', anchorId: '', raw: raw };
    }
    if (raw.indexOf('#/') !== 0) {
      return { ok: false, raw: raw, reason: 'Unsupported address format. Use #/page or #/page/widgetClassName.' };
    }
    var trimmed = raw.slice(2);
    var rawParts = trimmed.split('/').filter(function (s) { return s.length > 0; });
    if (rawParts.length > 2) {
      return { ok: false, raw: raw, reason: 'Path is too deep. Use #/page or #/page/widgetClassName.' };
    }
    var pageId, anchorId = '';
    try {
      pageId = decodeURIComponent(rawParts[0] || 'about');
      if (rawParts[1]) anchorId = decodeURIComponent(rawParts[1]);
    } catch (e) {
      return { ok: false, raw: raw, reason: 'Route contains invalid URL-encoded characters.' };
    }
    return { ok: true, pageId: pageId, anchorId: anchorId, raw: raw };
  }

  function updateLangSwitch(pageId) {
    var hasRoute = typeof window.location.hash === 'string' && window.location.hash.indexOf('#/') === 0;
    var href = (hasRoute && pageId) ? '../#/' + encodeURIComponent(pageId) : '../';
    document.querySelectorAll('[data-lang-switch="zh"]').forEach(function (a) {
      a.setAttribute('href', href);
    });
  }

  function applyRoute(hashStr) {
    var route = parseRoute(hashStr);
    closeDrawer();
    closeMobileOutline();

    if (!route.ok) {
      currentPageId = '';
      renderSidebar();
      renderNotFound(route.raw, route.reason);
      updateLangSwitch('');
      window.scrollTo({ top: 0, behavior: 'auto' });
      return;
    }

    var page = PAGE_MAP[route.pageId];
    if (!page) {
      currentPageId = '';
      renderSidebar();
      renderNotFound(route.raw, 'No matching documentation page was found.');
      updateLangSwitch('');
      window.scrollTo({ top: 0, behavior: 'auto' });
      return;
    }

    // Resolve legacy merged anchor aliases transparently
    var requestedAnchor = route.anchorId;
    var canonicalAnchor = requestedAnchor ? (ANCHOR_ALIASES[page.id + '/' + requestedAnchor] || requestedAnchor) : '';
    currentRouteKey = page.id + '/' + canonicalAnchor;

    var pageChanged = page.id !== currentPageId || !docArticle.querySelector('h1');
    currentPageId = page.id;
    updateLangSwitch(page.id);
    document.title = page.title + ' | ' + META.title;

    // Reset lock immediately on route switch so stale loads from prior pages can never fire
    lockedAnchorId = '';
    lockedScrollY = 0;
    userInteractedSinceLock = false;

    if (pageChanged) {
      renderSidebar();
      renderPage(page, '');
    } else {
      var prevWarn = docArticle.querySelector('.anchor-warn');
      if (prevWarn) prevWarn.remove();
    }

    if (canonicalAnchor) {
      var target = findArticleAnchor(canonicalAnchor);
      if (!target) {
        lockedAnchorId = '';
        userInteractedSinceLock = true;
        renderPage(page, requestedAnchor);
        window.scrollTo({ top: 0, behavior: 'auto' });
        if (currentOutlineItems.length) setActiveOutline(currentOutlineItems[0].id);
        return;
      }

      var scrollTarget = function () {
        var el = findArticleAnchor(canonicalAnchor);
        if (!el) return;
        var y = Math.max(0, el.getBoundingClientRect().top + window.scrollY - getHeaderOffset());
        lockedAnchorId = canonicalAnchor;
        userInteractedSinceLock = false;
        window.scrollTo({ top: y, behavior: 'auto' });
        lockedScrollY = window.scrollY;
        setActiveOutline(canonicalAnchor);
      };
      scrollTarget();
      if (pageChanged) window.requestAnimationFrame(scrollTarget);
    } else {
      // No-anchor page route: keep scrollY=0 with NO anchor lock, highlight first item only
      lockedAnchorId = '';
      lockedScrollY = 0;
      userInteractedSinceLock = false;
      window.scrollTo({ top: 0, behavior: 'auto' });
      if (currentOutlineItems.length) setActiveOutline(currentOutlineItems[0].id);
      header.classList.toggle('is-scrolled', window.scrollY > 8);
    }
  }

  /* Search Index */
  var SEARCH_INDEX = [];
  PAGES.forEach(function (page) {
    SEARCH_INDEX.push({
      title: page.title,
      pageTitle: page.category || 'Documentation',
      desc: (page.lead || '').replace(/`/g, ''),
      href: '#/' + page.id,
      keywords: (page.title + ' ' + (page.module || '') + ' ' + (page.lead || '') + ' ' + (page.keywords || '')).toLowerCase()
    });
    if (page.sections) {
      page.sections.forEach(function (sec) {
        var secAliases = (sec.aliases || []).join(' ');
        SEARCH_INDEX.push({
          title: sec.heading,
          pageTitle: page.title,
          desc: ((sec.paragraphs && sec.paragraphs[0]) || '').replace(/`/g, ''),
          href: '#/' + page.id + '/' + sec.id,
          keywords: (sec.heading + ' ' + page.title + ' ' + secAliases + ' ' + ((sec.paragraphs && sec.paragraphs.join(' ')) || '')).toLowerCase()
        });
      });
    }
    var addWidgets = function (list) {
      list.forEach(function (w) {
        var extra = (w.api && ((w.api.importPath || '') + ' ' + (w.api.signature || '') + ' ' + (w.api.methods || '') + ' ' + (w.api.signals || ''))) || '';
        var aliases = (w.aliases || []).join(' ');
        SEARCH_INDEX.push({
          title: w.name,
          pageTitle: page.title,
          desc: (w.summary || '').replace(/`/g, ''),
          href: '#/' + page.id + '/' + w.id,
          keywords: (w.name + ' ' + page.title + ' ' + aliases + ' ' + (w.summary || '') + ' ' + extra + ' ' + (w.keywords || '')).toLowerCase()
        });
      });
    };
    if (page.widgetGroups) page.widgetGroups.forEach(function (wg) { addWidgets(wg.widgets); });
    if (page.widgets) addWidgets(page.widgets);
  });

  function renderSearchResults(query) {
    var q = query.trim().toLowerCase();
    var hits;
    if (!q) {
      hits = SEARCH_INDEX.slice(0, 12);
    } else {
      var tokens = q.split(/\s+/).filter(Boolean);
      hits = SEARCH_INDEX.filter(function (entry) {
        return tokens.every(function (t) { return entry.keywords.indexOf(t) !== -1; });
      }).sort(function (a, b) {
        var aTitle = a.title.toLowerCase().indexOf(q) !== -1 ? 0 : 1;
        var bTitle = b.title.toLowerCase().indexOf(q) !== -1 ? 0 : 1;
        if (aTitle !== bTitle) return aTitle - bTitle;
        var aStart = a.title.toLowerCase().indexOf(q) === 0 ? 0 : 1;
        var bStart = b.title.toLowerCase().indexOf(q) === 0 ? 0 : 1;
        return aStart - bStart;
      }).slice(0, 24);
    }

    currentSearchHits = hits;
    searchSelectedIdx = 0;

    if (!hits.length) {
      searchResults.innerHTML = '<div class="search-empty">No results for "' + escapeHtml(query) + '"</div>';
      return;
    }

    searchResults.innerHTML = hits.map(function (h, i) {
      return (
        '<a class="search-hit' + (i === 0 ? ' is-selected' : '') + '" role="option" aria-selected="' + (i === 0 ? 'true' : 'false') + '" ' +
        'href="' + escapeHtml(h.href) + '" data-search-idx="' + i + '">' +
          '<div class="search-hit-top">' +
            '<span class="search-hit-title">' + escapeHtml(h.title) + '</span>' +
            '<span class="search-hit-page">' + escapeHtml(h.pageTitle) + '</span>' +
          '</div>' +
          (h.desc ? '<div class="search-hit-desc">' + escapeHtml(h.desc) + '</div>' : '') +
        '</a>'
      );
    }).join('');
  }

  function openSearch() {
    lastFocusedEl = document.activeElement;
    searchModal.hidden = false;
    document.body.classList.add('is-locked');
    setInert(skipBtn, true);
    setInert(header, true);
    setInert(layoutEl, true);
    renderSearchResults(searchInput.value);
    window.requestAnimationFrame(function () { searchInput.focus(); searchInput.select(); });
  }

  function closeSearch(restoreFocus) {
    if (searchModal.hidden) return;
    searchModal.hidden = true;
    setInert(skipBtn, false);
    setInert(header, false);
    setInert(layoutEl, false);
    document.body.classList.remove('is-locked');
    if (restoreFocus !== false && lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
    }
    lastFocusedEl = null;
  }

  function updateSearchSelection(nextIdx) {
    if (!currentSearchHits.length) return;
    searchSelectedIdx = (nextIdx + currentSearchHits.length) % currentSearchHits.length;
    var items = searchResults.querySelectorAll('.search-hit');
    items.forEach(function (el, idx) {
      var sel = idx === searchSelectedIdx;
      el.classList.toggle('is-selected', sel);
      el.setAttribute('aria-selected', sel ? 'true' : 'false');
      if (sel) el.scrollIntoView({ block: 'nearest' });
    });
  }

  /* Drawer & Mobile Outline */
  function openDrawer() {
    lastFocusedEl = document.activeElement;
    sidebar.classList.add('is-open');
    sidebarScrim.hidden = false;
    mobileMenuBtn.setAttribute('aria-expanded', 'true');
    document.body.classList.add('is-locked');
    setInert(skipBtn, true);
    setInert(docMain, true);
    setInert(outlineAside, true);
    window.requestAnimationFrame(function () {
      var items = getFocusable(sidebar);
      if (items.length) items[0].focus();
    });
  }

  function closeDrawer(restoreFocus) {
    if (!sidebar.classList.contains('is-open')) return;
    sidebar.classList.remove('is-open');
    sidebarScrim.hidden = true;
    mobileMenuBtn.setAttribute('aria-expanded', 'false');
    setInert(skipBtn, false);
    setInert(docMain, false);
    setInert(outlineAside, false);
    if (searchModal.hidden && lightbox.hidden) document.body.classList.remove('is-locked');
    if (restoreFocus && lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
    }
    lastFocusedEl = null;
  }

  function closeMobileOutline() {
    if (!mobileOutlinePanel || mobileOutlinePanel.hidden) return;
    mobileOutlinePanel.hidden = true;
    mobileOutlineToggle.setAttribute('aria-expanded', 'false');
  }

  /* Copy helper */
  function copyText(text, onDone) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(onDone).catch(function () { fallbackCopy(text, onDone); });
    } else {
      fallbackCopy(text, onDone);
    }
  }

  function fallbackCopy(text, onDone) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); onDone(); } catch (e) {}
    document.body.removeChild(ta);
  }

  /* Lightbox */
  function openLightbox(src, caption) {
    lastFocusedEl = document.activeElement;
    lightboxImg.src = src;
    lightboxImg.alt = caption || '';
    lightboxCaption.textContent = caption || '';
    lightbox.hidden = false;
    document.body.classList.add('is-locked');
    setInert(skipBtn, true);
    setInert(header, true);
    setInert(layoutEl, true);
    lightboxClose.focus();
  }

  function closeLightbox() {
    if (lightbox.hidden) return;
    lightbox.hidden = true;
    lightboxImg.src = '';
    setInert(skipBtn, false);
    setInert(header, false);
    setInert(layoutEl, false);
    if (searchModal.hidden && !sidebar.classList.contains('is-open')) document.body.classList.remove('is-locked');
    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
      lastFocusedEl = null;
    }
  }

  /* Detect genuine user scroll input to release explicit anchor lock */
  window.addEventListener('wheel', releaseLock, { passive: true });
  window.addEventListener('touchmove', releaseLock, { passive: true });
  window.addEventListener('keydown', function (e) {
    if (['ArrowDown', 'ArrowUp', 'PageDown', 'PageUp', 'Home', 'End', ' '].indexOf(e.key) !== -1 &&
        searchModal.hidden && lightbox.hidden && document.activeElement.tagName !== 'INPUT') {
      releaseLock();
    }
  });

  skipBtn.addEventListener('click', function () {
    docMain.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'auto' });
  });

  mobileMenuBtn.addEventListener('click', function () {
    if (sidebar.classList.contains('is-open')) closeDrawer(true);
    else openDrawer();
  });

  sidebarScrim.addEventListener('click', function () { closeDrawer(true); });

  if (mobileOutlineToggle) {
    mobileOutlineToggle.addEventListener('click', function () {
      var expanded = mobileOutlineToggle.getAttribute('aria-expanded') === 'true';
      mobileOutlineToggle.setAttribute('aria-expanded', expanded ? 'false' : 'true');
      mobileOutlinePanel.hidden = expanded;
      if (!expanded) {
        // Scroll ONLY the outline panel itself so active item is immediately visible without moving main body
        var activeLink = mobileOutlinePanel.querySelector('a.is-active');
        if (activeLink) {
          var targetScroll = activeLink.offsetTop - Math.round((mobileOutlinePanel.clientHeight - activeLink.offsetHeight) / 2);
          mobileOutlinePanel.scrollTop = Math.max(0, targetScroll);
        }
      }
    });
  }

  themeToggle.addEventListener('click', function () {
    var next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('qfw-docs-theme', next); } catch (e) {}
  });

  searchTrigger.addEventListener('click', openSearch);
  mobileSearchBtn.addEventListener('click', openSearch);

  searchInput.addEventListener('input', function () { renderSearchResults(searchInput.value); });
  searchInput.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      updateSearchSelection(searchSelectedIdx + 1);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      updateSearchSelection(searchSelectedIdx - 1);
    } else if (e.key === 'Enter' && currentSearchHits[searchSelectedIdx]) {
      e.preventDefault();
      var href = currentSearchHits[searchSelectedIdx].href;
      closeSearch(false);
      if (window.location.hash === href) applyRoute(href);
      else window.location.hash = href;
    }
  });

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('hashchange', function () { applyRoute(window.location.hash); });

  document.addEventListener('click', function (e) {
    var grpBtn = e.target.closest('[data-toggle-group]');
    if (grpBtn) {
      var gid = grpBtn.getAttribute('data-toggle-group');
      var wrap = grpBtn.closest('.nav-group');
      var nowCollapsed = !wrap.classList.contains('is-collapsed');
      wrap.classList.toggle('is-collapsed', nowCollapsed);
      grpBtn.setAttribute('aria-expanded', nowCollapsed ? 'false' : 'true');
      collapsedGroups[gid] = nowCollapsed;
      saveCollapsedGroups();
      return;
    }

    if (e.target.closest('[data-open-search]')) { openSearch(); return; }
    if (e.target.closest('[data-search-close]')) { closeSearch(true); return; }

    var hitLink = e.target.closest('.search-hit');
    if (hitLink) {
      var targetHref = hitLink.getAttribute('href');
      closeSearch(false);
      if (window.location.hash === targetHref) {
        e.preventDefault();
        applyRoute(targetHref);
      }
      return;
    }

    var copyBtn = e.target.closest('[data-copy]');
    if (copyBtn) {
      var block = copyBtn.closest('.code-block');
      var store = block && block.querySelector('.raw-code-store');
      var text = store ? store.value : '';
      copyText(text, function () {
        var lbl = copyBtn.querySelector('.copy-label');
        copyBtn.classList.add('is-copied');
        if (lbl) lbl.textContent = 'Copied';
        showToast('Code copied');
        setTimeout(function () {
          copyBtn.classList.remove('is-copied');
          if (lbl) lbl.textContent = 'Copy';
        }, 1500);
      });
      return;
    }

    var anchorBtn = e.target.closest('[data-copy-anchor]');
    if (anchorBtn) {
      e.preventDefault();
      var aHref = anchorBtn.getAttribute('href');
      var fullUrl = window.location.href.split('#')[0] + aHref;
      if (window.location.hash === aHref) applyRoute(aHref);
      else window.location.hash = aHref;
      copyText(fullUrl, function () { showToast('Widget link copied'); });
      return;
    }

    var zoomBtn = e.target.closest('[data-zoom-src]');
    if (zoomBtn) {
      openLightbox(zoomBtn.getAttribute('data-zoom-src'), zoomBtn.getAttribute('data-zoom-caption'));
      return;
    }
    if (e.target === lightbox || e.target.closest('#lightbox-close')) {
      closeLightbox();
      return;
    }

    var hashLink = e.target.closest('a[href^="#/"]');
    if (hashLink && !hashLink.hasAttribute('target')) {
      var href = hashLink.getAttribute('href');
      if (href === window.location.hash) {
        e.preventDefault();
        applyRoute(href);
      }
    }
  });

  document.addEventListener('keydown', function (e) {
    if (!searchModal.hidden) {
      trapTab(e, searchDialog);
      if (e.key === 'Escape') { e.preventDefault(); closeSearch(true); }
      return;
    }
    if (!lightbox.hidden) {
      trapTab(e, lightbox);
      if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); }
      return;
    }
    if (sidebar.classList.contains('is-open')) {
      trapTab(e, sidebar);
      if (e.key === 'Escape') { e.preventDefault(); closeDrawer(true); }
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openSearch();
      return;
    }
    if (e.key === 'Escape') closeMobileOutline();
  });

  applyRoute(window.location.hash || '#/about');
  }

  loadOptionalScripts(OPTIONAL_EN_SCRIPTS, boot);
})();
