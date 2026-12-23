(function () {
  'use strict';

  var HEADER_OFFSET = 76; // 60px header + 16px breathing room

  var META = {
    title: 'QFluentWidgets',
    fullName: 'PySide6-Fluent-Widgets-Liber',
    version: '1.11.3.post1',
    upstreamBase: 'zhiyiYo/PyQt-Fluent-Widgets (PySide6 d6f5a01 / v1.11.3)',
    repoUrl: 'https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6',
    pypiUrl: 'https://pypi.org/project/PySide6-Fluent-Widgets-Liber/'
  };

  var PAGES = []
    .concat(window.DOCS_GUIDES || [])
    .concat(window.DOCS_OFFICIAL || [])
    .concat(window.DOCS_CUSTOM || []);

  var PAGE_MAP = {};
  PAGES.forEach(function (p) { PAGE_MAP[p.id] = p; });

  var NAV_GROUPS = [
    {
      id: 'grp-start',
      title: '快速入门',
      topGroup: 'guide',
      items: [
        { pageId: 'about', label: '简介' },
        { pageId: 'quick-start', label: '快速使用' },
        { pageId: 'source-install', label: '源码安装' },
        { pageId: 'differences', label: '差异与覆盖清单' }
      ]
    },
    {
      id: 'grp-inputs',
      title: '基本输入',
      topGroup: 'official',
      items: [
        { pageId: 'buttons', label: '按钮' },
        { pageId: 'selection', label: '复选 / 单选 / 开关' },
        { pageId: 'combos', label: '下拉框' },
        { pageId: 'sliders', label: '滑动条与数值', tag: 'enhanced' },
        { pageId: 'text-inputs', label: '文本与标签输入', tag: 'enhanced' },
        { pageId: 'labels-icons', label: '标签与图标', tag: 'enhanced' }
      ]
    },
    {
      id: 'grp-layout',
      title: '布局与卡片',
      topGroup: 'official',
      items: [
        { pageId: 'cards-layout', label: '卡片与布局' },
        { pageId: 'splitter', label: '分割器', tag: 'custom' }
      ]
    },
    {
      id: 'grp-nav',
      title: '窗口与导航',
      topGroup: 'official',
      items: [
        { pageId: 'windows', label: 'Fluent 窗口' },
        { pageId: 'top-navigation', label: '顶部导航', tag: 'custom' },
        { pageId: 'drawer-window', label: '抽屉窗口', tag: 'custom' },
        { pageId: 'hybrid-window', label: 'QML Hybrid 混合窗口', tag: 'custom' },
        { pageId: 'navigation-widgets', label: '导航组件' },
        { pageId: 'menu-bar', label: '菜单栏', tag: 'custom' },
        { pageId: 'command-bar', label: '命令栏', tag: 'enhanced' },
        { pageId: 'tool-panel', label: '工具面板', tag: 'custom' }
      ]
    },
    {
      id: 'grp-feedback',
      title: '反馈与浮层',
      topGroup: 'official',
      items: [
        { pageId: 'feedback', label: '消息条与徽标' },
        { pageId: 'flyout-menu', label: '提示 / 浮出 / 菜单' },
        { pageId: 'progress', label: '进度指示' }
      ]
    },
    {
      id: 'grp-data',
      title: '数据视图与滚动',
      topGroup: 'official',
      items: [
        { pageId: 'data-views', label: '列表 / 树 / 表格', tag: 'enhanced' },
        { pageId: 'tabs-scroll', label: '标签页 / 翻页 / 滚动' }
      ]
    },
    {
      id: 'grp-dialog',
      title: '日期与弹窗',
      topGroup: 'official',
      items: [
        { pageId: 'date-time', label: '日期与时间' },
        { pageId: 'dialogs', label: '弹窗与对话框' },
        { pageId: 'color-pickers', label: '扩展颜色选择器', tag: 'custom' }
      ]
    },
    {
      id: 'grp-settings',
      title: '设置、材质与媒体',
      topGroup: 'official',
      items: [
        { pageId: 'settings', label: '设置卡片' },
        { pageId: 'material-media', label: '亚克力与多媒体' }
      ]
    },
    {
      id: 'grp-viz',
      title: '图表与绘图',
      topGroup: 'custom',
      items: [
        { pageId: 'vispy', label: 'Vispy 2D/3D 与绘图', tag: 'custom' },
        { pageId: 'echarts', label: 'ECharts 图表', tag: 'custom' }
      ]
    },
    {
      id: 'grp-chat',
      title: '聊天',
      topGroup: 'custom',
      items: [
        { pageId: 'chat-streaming', label: '流式对话 (WebEngine)', tag: 'custom' },
        { pageId: 'chat-native', label: '原生对话 (Qt)', tag: 'custom' }
      ]
    },
    {
      id: 'grp-common',
      title: '通用与扩展图标',
      topGroup: 'official',
      items: [
        { pageId: 'common-utils', label: '主题 / 配置 / 路由' },
        { pageId: 'extra-icons', label: 'AntDesignIcon 与 DrawIcon', tag: 'custom' }
      ]
    }
  ];

  // Ordered flat page list for prev/next pagination
  var ORDERED_PAGE_IDS = [];
  NAV_GROUPS.forEach(function (g) {
    g.items.forEach(function (item) {
      if (PAGE_MAP[item.pageId]) ORDERED_PAGE_IDS.push(item.pageId);
    });
  });

  // DOM refs
  var header = document.getElementById('site-header');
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
  var themeToggle = document.getElementById('theme-toggle');
  var skipBtn = document.getElementById('skip-to-content');
  var searchTrigger = document.getElementById('search-trigger');
  var searchModal = document.getElementById('search-modal');
  var searchInput = document.getElementById('search-input');
  var searchResults = document.getElementById('search-results');
  var lightbox = document.getElementById('lightbox');
  var lightboxImg = document.getElementById('lightbox-img');
  var lightboxCaption = document.getElementById('lightbox-caption');
  var lightboxClose = document.getElementById('lightbox-close');
  var toastEl = document.getElementById('toast');

  var currentPageId = '';
  var currentAnchorId = '';
  var currentOutlineItems = [];
  var scrollRaf = 0;
  var toastTimer = 0;
  var lastFocusedEl = null;
  var searchSelectedIdx = 0;
  var currentSearchHits = [];
  var collapsedGroups = loadCollapsedGroups();

  function loadCollapsedGroups() {
    try {
      var raw = sessionStorage.getItem('qfw-collapsed-groups');
      if (raw) return JSON.parse(raw);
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

  function formatInlineCode(text) {
    // Allow safe backtick inline code markers -> <code>...</code>
    var safe = escapeHtml(text);
    return safe.replace(/`([^`]+)`/g, '<code>$1</code>');
  }

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 1800);
  }

  /* Lightweight syntax highlighter for Python / Shell / PowerShell */
  var PY_KW = /^(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|self)$/;
  var SH_KW = /^(?:cd|git|python|pip|build|twine|mkdir|rm|ls|echo|set|export|if|then|fi|for|do|done)$/;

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
        if (PY_KW.test(word)) {
          out += '<span class="tok-kw">' + escapeHtml(word) + '</span>';
        } else if (/^[A-Z][A-Za-z0-9_]*$/.test(word)) {
          out += '<span class="tok-cls">' + escapeHtml(word) + '</span>';
        } else if (nextCh === '(') {
          out += '<span class="tok-fn">' + escapeHtml(word) + '</span>';
        } else {
          out += escapeHtml(word);
        }
      } else if (isSh && m[3] !== undefined) {
        out += '<span class="tok-dec">' + escapeHtml(m[3]) + '</span>';
      } else if (isSh && m[4] !== undefined) {
        var shw = m[4];
        if (SH_KW.test(shw)) {
          out += '<span class="tok-kw">' + escapeHtml(shw) + '</span>';
        } else {
          out += escapeHtml(shw);
        }
      }
      last = re.lastIndex;
    }
    if (last < line.length) out += escapeHtml(line.slice(last));
    return out;
  }

  function renderCodeBlock(block) {
    var lang = (block.lang || 'python').toLowerCase();
    var title = block.title || '';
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
            (title ? '<span>' + escapeHtml(title) + '</span>' : '') +
          '</div>' +
          '<button class="copy-btn" type="button" data-copy aria-label="复制代码">' +
            '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>' +
            '<span class="copy-label">复制</span>' +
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
      official: ['badge-official', '官方'],
      custom: ['badge-custom', '二开'],
      enhanced: ['badge-enhanced', '增强'],
      optional: ['badge-optional', '可选依赖']
    };
    var info = map[type];
    if (!info) return '<span class="badge badge-optional">' + escapeHtml(type) + '</span>';
    return '<span class="badge ' + info[0] + '">' + escapeHtml(info[1]) + '</span>';
  }

  function renderImages(images) {
    if (!images || !images.length) return '';
    var galleryCls = images.length > 1 ? ' is-gallery' : '';
    var figs = images.map(function (img) {
      return (
        '<figure class="preview-fig">' +
          '<button class="preview-btn" type="button" data-zoom-src="' + escapeHtml(img.src) + '" data-zoom-caption="' + escapeHtml(img.caption || img.alt || '') + '">' +
            '<img src="' + escapeHtml(img.src) + '" alt="' + escapeHtml(img.alt || img.caption || '') + '" decoding="async">' +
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
        '<div class="segmented" role="tablist" aria-label="' + escapeHtml(sw.label || '选项切换') + '">' + btns + '</div>' +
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
    html += '<a class="anchor-link" href="#/' + escapeHtml(page.id) + '/' + escapeHtml(w.id) + '" data-copy-anchor aria-label="定位到 ' + escapeHtml(w.name) + '" title="复制此控件链接">' + anchorIconSvg() + '</a>';
    if (w.origin) html += renderBadge(w.origin);
    if (w.extraDep) html += '<span class="badge badge-optional">' + escapeHtml(w.extraDep) + '</span>';
    html += '</div>';

    if (w.images && w.images.length) {
      html += renderImages(w.images);
    }

    if (w.summary) {
      html += '<p>' + formatInlineCode(w.summary) + '</p>';
    }

    if (w.difference) {
      html += '<p><strong>与相近控件差异：</strong>' + formatInlineCode(w.difference) + '</p>';
    }

    if (w.api) {
      var rows = [];
      if (w.api.importPath) rows.push(['导入', '<code>' + escapeHtml(w.api.importPath) + '</code>']);
      if (w.api.signature) rows.push(['构造签名', '<code>' + escapeHtml(w.api.signature) + '</code>']);
      if (w.api.methods) rows.push(['常用方法', formatInlineCode(w.api.methods)]);
      if (w.api.signals) rows.push(['信号', formatInlineCode(w.api.signals)]);
      if (w.api.scenes) rows.push(['适用场景', formatInlineCode(w.api.scenes)]);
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
        html += renderCodeBlock({ title: ex.title || w.name, lang: ex.lang || 'python', code: ex.code });
      });
    } else if (w.code) {
      html += renderCodeBlock({ title: w.codeTitle || 'Python 示例', lang: 'python', code: w.code });
    }

    html += '</section>';
    return html;
  }

  function renderSection(page, sec) {
    var html = '<section class="section-block" id="' + escapeHtml(sec.id) + '">';
    html += '<div class="section-heading-row">';
    html += '<h2>' + escapeHtml(sec.heading) + '</h2>';
    html += '<a class="anchor-link" href="#/' + escapeHtml(page.id) + '/' + escapeHtml(sec.id) + '" data-copy-anchor aria-label="定位到 ' + escapeHtml(sec.heading) + '">' + anchorIconSvg() + '</a>';
    html += '</div>';

    if (sec.paragraphs) {
      sec.paragraphs.forEach(function (p) { html += '<p>' + formatInlineCode(p) + '</p>'; });
    }
    if (sec.callout) html += renderCallout(sec.callout);
    if (sec.switcher) html += renderSwitcher(sec.switcher);
    if (sec.paragraphsAfter) {
      sec.paragraphsAfter.forEach(function (p) { html += '<p>' + formatInlineCode(p) + '</p>'; });
    }
    if (sec.images) html += renderImages(sec.images);
    if (sec.bullets) {
      html += '<ul>' + sec.bullets.map(function (b) { return '<li>' + formatInlineCode(b) + '</li>'; }).join('') + '</ul>';
    }
    if (sec.table) html += renderTable(sec.table);
    if (sec.codeBlocks) {
      sec.codeBlocks.forEach(function (cb) { html += renderCodeBlock(cb); });
    }
    html += '</section>';
    return html;
  }

  function renderSidebar() {
    var activeGroupId = '';
    NAV_GROUPS.forEach(function (g) {
      if (g.items.some(function (it) { return it.pageId === currentPageId; })) {
        activeGroupId = g.id;
      }
    });

    // Always expand group containing current page
    if (activeGroupId && collapsedGroups[activeGroupId]) {
      collapsedGroups[activeGroupId] = false;
    }

    var chevronSvg = '<svg class="nav-group-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>';

    sidebarContent.innerHTML = NAV_GROUPS.map(function (g) {
      var isCollapsed = !!collapsedGroups[g.id];
      var listHtml = g.items.map(function (item) {
        var active = item.pageId === currentPageId;
        var tagHtml = '';
        if (item.tag === 'custom') tagHtml = '<span class="nav-tag nav-tag-custom">二开</span>';
        else if (item.tag === 'enhanced') tagHtml = '<span class="nav-tag nav-tag-enhanced">增强</span>';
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

    // Top nav active state
    var topGroup = 'guide';
    if (currentPageId === 'quick-start' || currentPageId === 'source-install') topGroup = 'install';
    else if (PAGE_MAP[currentPageId]) topGroup = PAGE_MAP[currentPageId].topGroup || 'guide';

    document.querySelectorAll('.top-nav a[data-top-group], .sidebar-mobile-nav a[data-mobile-nav]').forEach(function (a) {
      var g = a.getAttribute('data-top-group') || a.getAttribute('data-mobile-nav');
      a.classList.toggle('is-active', g === topGroup);
    });
  }

  function renderPage(page) {
    var html = '';
    currentOutlineItems = [];

    if (page.isHome) {
      html += '<div class="hero-panel">';
      html += '<div class="hero-kicker">' + escapeHtml(META.fullName) + ' · v' + escapeHtml(META.version) + '</div>';
      html += '<h1 class="hero-title">Fluent Design 桌面组件库<br><span>PySide6 二开文档站</span></h1>';
      html += '<p class="doc-lead">' + formatInlineCode(page.lead) + '</p>';
      html += '<div class="hero-actions">';
      html += '<a class="btn-primary" href="#/quick-start">快速使用</a>';
      html += '<a class="btn-secondary" href="#/vispy">浏览二开控件</a>';
      html += '<a class="btn-secondary" href="#/buttons">浏览官方控件</a>';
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
      html += '<div class="doc-breadcrumb"><span>' + escapeHtml(page.category || '文档') + '</span><span class="sep">/</span><span>' + escapeHtml(page.title) + '</span></div>';
      html += '<h1>' + escapeHtml(page.title) + '</h1>';
      html += '<p class="doc-lead">' + formatInlineCode(page.lead) + '</p>';
      if (page.module || page.importHint || page.extraDep) {
        html += '<div class="page-meta-bar">';
        if (page.module) html += '<span>模块 <code>' + escapeHtml(page.module) + '</code></span>';
        if (page.importHint) html += '<span>导入 <code>' + escapeHtml(page.importHint) + '</code></span>';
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
          currentOutlineItems.push({ id: w.id, label: w.name, group: wg.title || '' });
        });
      });
    }

    if (page.widgets) {
      page.widgets.forEach(function (w) {
        html += renderWidgetEntry(page, w);
        currentOutlineItems.push({ id: w.id, label: w.name, group: '' });
      });
    }

    docArticle.innerHTML = html;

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

  function renderNotFound(rawHash) {
    currentOutlineItems = [];
    outlineNav.innerHTML = '';
    mobileOutlinePanel.innerHTML = '';
    docArticle.innerHTML =
      '<div class="not-found-box">' +
        '<h1>未找到页面</h1>' +
        '<p>路由 <code>' + escapeHtml(rawHash) + '</code> 不存在或已迁移。</p>' +
        '<div class="hero-actions" style="justify-content:center">' +
          '<a class="btn-primary" href="#/about">返回简介首页</a>' +
          '<button class="btn-secondary" type="button" data-open-search>打开全局搜索</button>' +
        '</div>' +
      '</div>';
    docFooter.innerHTML = '';
    document.title = '页面未找到 | ' + META.title;
  }

  function renderOutline(page) {
    if (!currentOutlineItems.length) {
      outlineNav.innerHTML = '<div class="outline-group-label" style="color:var(--text-muted);font-weight:400">暂无小节</div>';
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
    currentAnchorId = anchorId;
    document.querySelectorAll('[data-outline-id]').forEach(function (a) {
      var active = a.getAttribute('data-outline-id') === anchorId;
      a.classList.toggle('is-active', active);
    });
  }

  function updateScrollSpy() {
    scrollRaf = 0;
    header.classList.toggle('is-scrolled', window.scrollY > 8);
    if (!currentOutlineItems.length) return;

    var docH = document.documentElement.scrollHeight;
    var winH = window.innerHeight;
    var nearBottom = window.scrollY + winH >= docH - 28;
    if (nearBottom) {
      setActiveOutline(currentOutlineItems[currentOutlineItems.length - 1].id);
      return;
    }

    var threshold = HEADER_OFFSET + 36;
    var chosen = currentOutlineItems[0].id;
    for (var i = 0; i < currentOutlineItems.length; i++) {
      var el = document.getElementById(currentOutlineItems[i].id);
      if (!el) continue;
      if (el.getBoundingClientRect().top <= threshold) {
        chosen = currentOutlineItems[i].id;
      } else {
        break;
      }
    }
    setActiveOutline(chosen);
  }

  function onScroll() {
    if (!scrollRaf) {
      scrollRaf = window.requestAnimationFrame(updateScrollSpy);
    }
  }

  function renderFooter(page) {
    var idx = ORDERED_PAGE_IDS.indexOf(page.id);
    var prev = idx > 0 ? PAGE_MAP[ORDERED_PAGE_IDS[idx - 1]] : null;
    var next = idx >= 0 && idx < ORDERED_PAGE_IDS.length - 1 ? PAGE_MAP[ORDERED_PAGE_IDS[idx + 1]] : null;
    var pager = '<div class="pager">';
    pager += prev
      ? '<a class="pager-link" href="#/' + escapeHtml(prev.id) + '"><span class="pager-label">← 上一页</span><span class="pager-title">' + escapeHtml(prev.title) + '</span></a>'
      : '<div></div>';
    pager += next
      ? '<a class="pager-link is-next" href="#/' + escapeHtml(next.id) + '"><span class="pager-label">下一页 →</span><span class="pager-title">' + escapeHtml(next.title) + '</span></a>'
      : '<div></div>';
    pager += '</div>';
    pager += '<p class="footer-note">分发包 <code>' + escapeHtml(META.fullName) + '</code> ' + escapeHtml(META.version) + ' · 基于 ' + escapeHtml(META.upstreamBase) + ' · 非商业用途遵循 GPLv3</p>';
    docFooter.innerHTML = pager;
  }

  function scrollToElement(el, smooth) {
    var top = Math.max(0, el.getBoundingClientRect().top + window.scrollY - HEADER_OFFSET);
    window.scrollTo({ top: top, behavior: smooth ? 'smooth' : 'auto' });
  }

  function scrollToAnchor(anchorId, smooth) {
    var target = document.getElementById(anchorId);
    if (!target) return false;
    setActiveOutline(anchorId);
    scrollToElement(target, smooth);
    return true;
  }

  function parseRoute(hashStr) {
    var raw = String(hashStr || '');
    if (!raw || raw === '#' || raw === '#/') {
      return { isRoute: true, pageId: 'about', anchorId: '', raw: raw };
    }
    if (raw.indexOf('#/') !== 0) {
      return { isRoute: false, pageId: '', anchorId: '', raw: raw };
    }
    var parts = raw.slice(2).split('/').filter(Boolean);
    var pageId = decodeURIComponent(parts[0] || 'about');
    var anchorId = parts[1] ? decodeURIComponent(parts[1]) : '';
    return { isRoute: true, pageId: pageId, anchorId: anchorId, raw: raw };
  }

  function applyRoute(hashStr, isSameHashClick) {
    var route = parseRoute(hashStr);
    if (!route.isRoute) {
      // Never hijack non-route fragment hashes
      return;
    }

    var page = PAGE_MAP[route.pageId];
    closeDrawer();
    closeMobileOutline();

    if (!page) {
      currentPageId = '';
      renderSidebar();
      renderNotFound(route.raw);
      window.scrollTo({ top: 0, behavior: 'auto' });
      return;
    }

    var pageChanged = page.id !== currentPageId || !docArticle.innerHTML;
    currentPageId = page.id;
    document.title = page.title + ' | ' + META.title;

    if (pageChanged) {
      renderSidebar();
      renderPage(page);
    }

    // Re-sync scroll deterministically after DOM paint
    var doScroll = function () {
      if (route.anchorId) {
        if (!scrollToAnchor(route.anchorId, false)) {
          window.scrollTo({ top: 0, behavior: 'auto' });
          updateScrollSpy();
        }
      } else {
        window.scrollTo({ top: 0, behavior: 'auto' });
        if (currentOutlineItems.length) setActiveOutline(currentOutlineItems[0].id);
        header.classList.toggle('is-scrolled', window.scrollY > 8);
      }
    };

    if (pageChanged) {
      doScroll();
      window.requestAnimationFrame(doScroll);
    } else {
      doScroll();
    }
  }

  /* Search Index */
  var SEARCH_INDEX = [];
  PAGES.forEach(function (page) {
    SEARCH_INDEX.push({
      title: page.title,
      pageTitle: page.category || '文档',
      desc: page.lead || '',
      href: '#/' + page.id,
      keywords: (page.title + ' ' + (page.module || '') + ' ' + (page.lead || '') + ' ' + (page.keywords || '')).toLowerCase()
    });
    if (page.sections) {
      page.sections.forEach(function (sec) {
        SEARCH_INDEX.push({
          title: sec.heading,
          pageTitle: page.title,
          desc: (sec.paragraphs && sec.paragraphs[0]) || '',
          href: '#/' + page.id + '/' + sec.id,
          keywords: (sec.heading + ' ' + page.title + ' ' + ((sec.paragraphs && sec.paragraphs.join(' ')) || '')).toLowerCase()
        });
      });
    }
    var addWidgets = function (list) {
      list.forEach(function (w) {
        var extra = (w.api && ((w.api.importPath || '') + ' ' + (w.api.signature || '') + ' ' + (w.api.methods || '') + ' ' + (w.api.signals || ''))) || '';
        SEARCH_INDEX.push({
          title: w.name,
          pageTitle: page.title,
          desc: w.summary || '',
          href: '#/' + page.id + '/' + w.id,
          keywords: (w.name + ' ' + page.title + ' ' + (w.summary || '') + ' ' + extra + ' ' + (w.keywords || '')).toLowerCase()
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
      searchResults.innerHTML = '<div class="search-empty">未找到匹配「' + escapeHtml(query) + '」的结果</div>';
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
          (h.desc ? '<div class="search-hit-desc">' + escapeHtml(h.desc.replace(/`/g, '')) + '</div>' : '') +
        '</a>'
      );
    }).join('');
  }

  function openSearch() {
    lastFocusedEl = document.activeElement;
    searchModal.hidden = false;
    document.body.classList.add('is-locked');
    renderSearchResults(searchInput.value);
    window.requestAnimationFrame(function () { searchInput.focus(); searchInput.select(); });
  }

  function closeSearch() {
    if (searchModal.hidden) return;
    searchModal.hidden = true;
    document.body.classList.remove('is-locked');
    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
      lastFocusedEl = null;
    }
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
  }

  function closeDrawer() {
    if (!sidebar.classList.contains('is-open')) return;
    sidebar.classList.remove('is-open');
    sidebarScrim.hidden = true;
    mobileMenuBtn.setAttribute('aria-expanded', 'false');
    if (searchModal.hidden && lightbox.hidden) {
      document.body.classList.remove('is-locked');
    }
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
    lightboxClose.focus();
  }

  function closeLightbox() {
    if (lightbox.hidden) return;
    lightbox.hidden = true;
    lightboxImg.src = '';
    if (searchModal.hidden && !sidebar.classList.contains('is-open')) {
      document.body.classList.remove('is-locked');
    }
    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
      lastFocusedEl = null;
    }
  }

  /* Event Listeners */
  skipBtn.addEventListener('click', function () {
    docMain.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'auto' });
  });

  mobileMenuBtn.addEventListener('click', function () {
    if (sidebar.classList.contains('is-open')) closeDrawer();
    else openDrawer();
  });

  sidebarScrim.addEventListener('click', closeDrawer);

  if (mobileOutlineToggle) {
    mobileOutlineToggle.addEventListener('click', function () {
      var expanded = mobileOutlineToggle.getAttribute('aria-expanded') === 'true';
      mobileOutlineToggle.setAttribute('aria-expanded', expanded ? 'false' : 'true');
      mobileOutlinePanel.hidden = expanded;
    });
  }

  themeToggle.addEventListener('click', function () {
    var next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('qfw-docs-theme', next); } catch (e) {}
  });

  searchTrigger.addEventListener('click', openSearch);
  mobileSearchBtn.addEventListener('click', openSearch);

  searchInput.addEventListener('input', function () {
    renderSearchResults(searchInput.value);
  });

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
      closeSearch();
      if (window.location.hash === href) applyRoute(href, true);
      else window.location.hash = href;
    }
  });

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('hashchange', function () {
    applyRoute(window.location.hash, false);
  });

  document.addEventListener('click', function (e) {
    // Collapsible sidebar group toggle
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

    // Search open/close
    if (e.target.closest('[data-open-search]')) {
      openSearch();
      return;
    }
    if (e.target.closest('[data-search-close]')) {
      closeSearch();
      return;
    }
    if (e.target.closest('.search-hit')) {
      var hitLink = e.target.closest('.search-hit');
      var targetHref = hitLink.getAttribute('href');
      closeSearch();
      if (window.location.hash === targetHref) {
        e.preventDefault();
        applyRoute(targetHref, true);
      }
      return;
    }

    // Copy code button
    var copyBtn = e.target.closest('[data-copy]');
    if (copyBtn) {
      var block = copyBtn.closest('.code-block');
      var store = block && block.querySelector('.raw-code-store');
      var text = store ? store.value : '';
      copyText(text, function () {
        var lbl = copyBtn.querySelector('.copy-label');
        copyBtn.classList.add('is-copied');
        if (lbl) lbl.textContent = '已复制';
        showToast('代码已复制');
        setTimeout(function () {
          copyBtn.classList.remove('is-copied');
          if (lbl) lbl.textContent = '复制';
        }, 1500);
      });
      return;
    }

    // Copy anchor link & re-scroll
    var anchorBtn = e.target.closest('[data-copy-anchor]');
    if (anchorBtn) {
      e.preventDefault();
      var aHref = anchorBtn.getAttribute('href');
      var fullUrl = window.location.href.split('#')[0] + aHref;
      if (window.location.hash === aHref) {
        applyRoute(aHref, true);
      } else {
        window.location.hash = aHref;
      }
      copyText(fullUrl, function () {
        showToast('已复制控件链接');
      });
      return;
    }

    // Lightbox open / close
    var zoomBtn = e.target.closest('[data-zoom-src]');
    if (zoomBtn) {
      openLightbox(zoomBtn.getAttribute('data-zoom-src'), zoomBtn.getAttribute('data-zoom-caption'));
      return;
    }
    if (e.target === lightbox || e.target.closest('#lightbox-close')) {
      closeLightbox();
      return;
    }

    // Internal hash link re-click handling (fixes same-hash no-op bug!)
    var hashLink = e.target.closest('a[href^="#/"]');
    if (hashLink && !hashLink.hasAttribute('target')) {
      var href = hashLink.getAttribute('href');
      if (href === window.location.hash) {
        e.preventDefault();
        applyRoute(href, true);
      }
    }
  });

  document.addEventListener('keydown', function (e) {
    // Ctrl+K or Cmd+K global search
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (searchModal.hidden) openSearch();
      else closeSearch();
      return;
    }
    if (e.key === 'Escape') {
      if (!lightbox.hidden) closeLightbox();
      else if (!searchModal.hidden) closeSearch();
      else if (sidebar.classList.contains('is-open')) closeDrawer();
      else closeMobileOutline();
    }
  });

  // Boot
  applyRoute(window.location.hash || '#/about', false);
})();
