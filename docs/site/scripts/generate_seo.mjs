import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SITE_DIR = path.resolve(__dirname, '..');
const PAGES_DIR = path.join(SITE_DIR, 'pages');
const BASE_URL = 'https://liberalchang.github.io/PySide6-Fluent-Kit';
const REPO_URL = 'https://github.com/liberalchang/PySide6-Fluent-Kit';
const PYPI_URL = 'https://pypi.org/project/PySide6-Fluent-Kit/';
const RELEASES_URL = 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases';
const CURRENT_VERSION = '2.1.1';
const LASTMOD = '2026-12-31';
// 32-hex IndexNow key; its file <key>.txt must sit at the site root for host verification.
const INDEXNOW_KEY = 'a8c4e6f2b9d1473f8e5a6c0b2d7f1e93';
const DEFAULT_OG_IMAGE = `${BASE_URL}/assets/top-navigation.png`;
const HOME_URL = `${BASE_URL}/`;
const EN_URL = `${BASE_URL}/en/`;
const FEED_URL = `${BASE_URL}/feed.xml`;
const EN_DIR = path.join(SITE_DIR, 'en');

function loadDocsData() {
  const sandbox = { window: {} };
  vm.createContext(sandbox);
  for (const file of ['data-guides.js', 'data-official.js', 'data-custom.js', 'data-liber.js']) {
    const code = fs.readFileSync(path.join(SITE_DIR, file), 'utf8');
    vm.runInContext(code, sandbox, { filename: file });
  }
  return {
    guides: sandbox.window.DOCS_GUIDES || [],
    official: sandbox.window.DOCS_OFFICIAL || [],
    custom: sandbox.window.DOCS_CUSTOM || [],
    liber: sandbox.window.DOCS_LIBER || []
  };
}

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function stripMd(str) {
  return String(str ?? '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\[([^\]]+)\]\(#\/[a-z0-9-]+(?:\/[a-zA-Z0-9_-]+)?\)/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

function cleanMetaDescription(raw, maxLen = 155) {
  let text = stripMd(raw)
    // Remove internal milestone / process / patch codes
    .replace(/\bM\d{1,2}(?:[–—-]\s*M?\d{1,2})?\b/g, '')
    .replace(/\bG\d+(?:[–—-]\s*G?\d+)?\b/g, '')
    .replace(/\bv?1\.11\.3\.post\d+\b/g, '')
    .replace(/\bpost\d+\b/gi, '')
    .replace(/（\s*）/g, '')
    .replace(/\(\s*\)/g, '')
    .replace(/[，、；：]\s*([。；])/g, '$1')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([，。；：、）])/g, '$1')
    .replace(/([（])\s+/g, '$1')
    .trim();

  if (text.length <= maxLen) {
    return text;
  }

  const head = text.slice(0, maxLen);
  const minCut = Math.floor(maxLen * 0.55);

  // Prefer full sentence boundary, then clause boundary, then whitespace
  for (const sep of ['。', '！', '？', '；', '. ', '; ', '，', '、', ', ', ' ']) {
    const idx = head.lastIndexOf(sep);
    if (idx >= minCut) {
      const candidate = head.slice(0, idx + (sep.trim().length === 1 && !/[,，、；;]/.test(sep) ? 1 : 0)).trim();
      const cleaned = candidate.replace(/[，、；：,\s]+$/, '');
      if (cleaned.length >= minCut) {
        return cleaned.endsWith('。') || cleaned.endsWith('.') ? cleaned : `${cleaned}。`;
      }
    }
  }

  return `${head.replace(/[，、；：,\s]+$/, '').trim()}…`;
}

function inlineMd(str) {
  const parts = String(str ?? '').split(/(`[^`]+`)/g);
  return parts.map(part => {
    if (part.length >= 2 && part.startsWith('`') && part.endsWith('`')) {
      return `<code>${esc(part.slice(1, -1))}</code>`;
    }
    let out = esc(part);
    out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/\[([^\]]+)\]\(#\/([a-z0-9-]+)(?:\/([a-zA-Z0-9_-]+))?\)/g, (_m, label, pageId, anchor) => {
      const href = anchor ? `./${pageId}.html#${anchor}` : `./${pageId}.html`;
      return `<a href="${href}">${label}</a>`;
    });
    out = out.replace(/https?:\/\/[^\s<>"'，。；：、（）)]+/g, url =>
      `<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a>`
    );
    return out;
  }).join('');
}

function pageUrl(id) {
  return `${BASE_URL}/pages/${encodeURIComponent(id)}.html`;
}

function renderWidget(w) {
  const parts = [];
  parts.push(`<section id="${esc(w.id)}" class="seo-widget">`);
  parts.push(`<h3>${esc(w.name)}</h3>`);
  if (w.summary) parts.push(`<p>${inlineMd(w.summary)}</p>`);
  if (w.difference) parts.push(`<p class="seo-muted">${inlineMd(w.difference)}</p>`);
  if (Array.isArray(w.images) && w.images.length) {
    parts.push('<div class="seo-images">');
    for (const img of w.images) {
      const src = img.src.startsWith('assets/') ? `../${img.src}` : img.src;
      parts.push(`<figure><img src="${esc(src)}" alt="${esc(img.alt || w.name)}" loading="lazy">`);
      if (img.caption) parts.push(`<figcaption>${esc(img.caption)}</figcaption>`);
      parts.push('</figure>');
    }
    parts.push('</div>');
  }
  if (w.api) {
    const rows = [];
    if (w.api.importPath) rows.push(`<tr><th>导入</th><td><code>${esc(stripMd(w.api.importPath))}</code></td></tr>`);
    if (w.api.signature) rows.push(`<tr><th>构造签名</th><td><code>${esc(stripMd(w.api.signature))}</code></td></tr>`);
    if (w.api.methods) rows.push(`<tr><th>常用方法</th><td>${inlineMd(w.api.methods)}</td></tr>`);
    if (w.api.signals) rows.push(`<tr><th>常用信号</th><td>${inlineMd(w.api.signals)}</td></tr>`);
    if (rows.length) {
      parts.push(`<div class="table-wrap"><table class="seo-api-table"><tbody>${rows.join('')}</tbody></table></div>`);
    }
  }
  if (Array.isArray(w.notes) && w.notes.length) {
    parts.push(`<ul>${w.notes.map(n => `<li>${inlineMd(n)}</li>`).join('')}</ul>`);
  }
  if (w.code) {
    parts.push(`<pre class="seo-code"><code>${esc(w.code)}</code></pre>`);
  }
  parts.push('</section>');
  return parts.join('\n');
}

function renderSection(sec) {
  const parts = [];
  parts.push(`<section id="${esc(sec.id || '')}" class="seo-section">`);
  if (sec.heading) parts.push(`<h2>${esc(sec.heading)}</h2>`);
  if (Array.isArray(sec.paragraphs)) {
    for (const p of sec.paragraphs) parts.push(`<p>${inlineMd(p)}</p>`);
  }
  if (sec.callout?.text) {
    parts.push(`<blockquote class="seo-callout">${inlineMd(sec.callout.text)}</blockquote>`);
  }
  if (Array.isArray(sec.bullets)) {
    parts.push(`<ul>${sec.bullets.map(b => `<li>${inlineMd(b)}</li>`).join('')}</ul>`);
  }
  if (sec.table?.headers && sec.table?.rows) {
    const th = sec.table.headers.map(h => `<th>${esc(h)}</th>`).join('');
    const tb = sec.table.rows.map(r => `<tr>${r.map(c => `<td>${inlineMd(c)}</td>`).join('')}</tr>`).join('');
    parts.push(`<div class="table-wrap"><table><thead><tr>${th}</tr></thead><tbody>${tb}</tbody></table></div>`);
  }
  if (sec.switcher?.options) {
    for (const opt of sec.switcher.options) {
      if (opt.label) parts.push(`<h3>${esc(opt.label)}</h3>`);
      if (opt.note) parts.push(`<p>${inlineMd(opt.note)}</p>`);
      if (opt.code) parts.push(`<pre class="seo-code"><code>${esc(opt.code)}</code></pre>`);
    }
  }
  if (Array.isArray(sec.codeBlocks)) {
    for (const cb of sec.codeBlocks) {
      if (cb.title) parts.push(`<p class="seo-muted">${esc(cb.title)}</p>`);
      if (cb.code) parts.push(`<pre class="seo-code"><code>${esc(cb.code)}</code></pre>`);
    }
  }
  if (Array.isArray(sec.paragraphsAfter)) {
    for (const p of sec.paragraphsAfter) parts.push(`<p>${inlineMd(p)}</p>`);
  }
  parts.push('</section>');
  return parts.join('\n');
}

function renderStaticPage(page, allPages, idx) {
  const prev = idx > 0 ? allPages[idx - 1] : null;
  const next = idx < allPages.length - 1 ? allPages[idx + 1] : null;
  const description = cleanMetaDescription(page.lead || `${page.title} - PySide6-Fluent-Kit 控件库文档。`);
  const fullTitle = `${page.title} | PySide6-Fluent-Kit 文档`;
  const canonical = pageUrl(page.id);
  const interactiveUrl = `../#/${page.id}`;

  const widgetNames = [];
  const pageImages = [];
  const collectWidget = w => {
    if (!w) return;
    if (w.name) widgetNames.push(w.name);
    if (Array.isArray(w.images)) {
      for (const img of w.images) {
        if (img && img.src) pageImages.push(img.src);
      }
    }
  };
  if (Array.isArray(page.widgetGroups)) {
    for (const g of page.widgetGroups) {
      for (const w of g.widgets || []) collectWidget(w);
    }
  }
  if (Array.isArray(page.widgets)) {
    for (const w of page.widgets) collectWidget(w);
  }
  const firstAssetImage = pageImages.find(src => typeof src === 'string' && src.startsWith('assets/'));
  const pageImage = firstAssetImage ? `${BASE_URL}/${firstAssetImage}` : DEFAULT_OG_IMAGE;
  const keywords = ['PySide6', 'Fluent Design', 'PySide6-Fluent-Kit', 'fluentkit', page.title, page.category, ...widgetNames].filter(Boolean).slice(0, 20).join(', ');

  const bodyParts = [];
  if (page.module) bodyParts.push(`<p class="seo-muted">模块：<code>${esc(page.module)}</code></p>`);
  if (page.importHint) bodyParts.push(`<pre class="seo-code"><code>${esc(page.importHint)}</code></pre>`);
  if (page.callout?.text) bodyParts.push(`<blockquote class="seo-callout">${inlineMd(page.callout.text)}</blockquote>`);
  if (Array.isArray(page.sections)) {
    for (const sec of page.sections) bodyParts.push(renderSection(sec));
  }
  if (Array.isArray(page.widgetGroups)) {
    for (const grp of page.widgetGroups) {
      bodyParts.push(`<h2>${esc(grp.title)}</h2>`);
      for (const w of grp.widgets || []) bodyParts.push(renderWidget(w));
    }
  }
  if (Array.isArray(page.widgets) && page.widgets.length) {
    bodyParts.push('<h2>控件与示例</h2>');
    for (const w of page.widgets) bodyParts.push(renderWidget(w));
  }

  const tocLinks = allPages.map(p =>
    `<li><a href="./${esc(p.id)}.html"${p.id === page.id ? ' aria-current="page" class="is-active"' : ''}>${esc(p.title)}</a></li>`
  ).join('\n');

  const jsonLdGraph = [
    {
      '@type': 'TechArticle',
      headline: fullTitle,
      description,
      url: canonical,
      mainEntityOfPage: canonical,
      inLanguage: 'zh-CN',
      dateModified: LASTMOD,
      image: pageImage,
      keywords,
      author: { '@type': 'Person', name: 'liber' },
      isPartOf: {
        '@type': 'WebSite',
        name: 'PySide6-Fluent-Kit',
        url: HOME_URL,
        inLanguage: ['zh-CN', 'en']
      }
    },
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        { '@type': 'ListItem', position: 1, name: 'PySide6-Fluent-Kit 文档', item: HOME_URL },
        { '@type': 'ListItem', position: 2, name: page.title, item: canonical }
      ]
    }
  ];
  if (page.id === 'faq' && Array.isArray(page.sections)) {
    const faqItems = [];
    for (const sec of page.sections) {
      if (!sec || !sec.heading) continue;
      const question = stripMd(sec.heading).replace(/^\d+\.\s*/, '').trim();
      let answerRaw = '';
      if (Array.isArray(sec.paragraphs) && sec.paragraphs.length) answerRaw = sec.paragraphs.join(' ');
      else if (Array.isArray(sec.bullets) && sec.bullets.length) answerRaw = sec.bullets.join(' ');
      else if (sec.callout?.text) answerRaw = sec.callout.text;
      const answer = stripMd(answerRaw).trim();
      if (question && answer) faqItems.push({ question, answer });
    }
    if (faqItems.length) {
      jsonLdGraph.push({
        '@type': 'FAQPage',
        mainEntity: faqItems.map(item => ({
          '@type': 'Question',
          name: item.question,
          acceptedAnswer: { '@type': 'Answer', text: item.answer }
        }))
      });
    }
  }
  const jsonLd = { '@context': 'https://schema.org', '@graph': jsonLdGraph };

  return `<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${esc(fullTitle)}</title>
  <meta name="description" content="${esc(description)}">
  <meta name="keywords" content="${esc(keywords)}">
  <meta name="author" content="liber">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#0b1114">
  <link rel="canonical" href="${esc(canonical)}">
  <link rel="alternate" hreflang="zh-CN" href="${esc(canonical)}">
  <link rel="alternate" hreflang="x-default" href="${esc(canonical)}">
  <link rel="alternate" type="application/atom+xml" title="PySide6-Fluent-Kit 更新" href="${esc(FEED_URL)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="PySide6-Fluent-Kit">
  <meta property="og:title" content="${esc(fullTitle)}">
  <meta property="og:description" content="${esc(description)}">
  <meta property="og:url" content="${esc(canonical)}">
  <meta property="og:locale" content="zh_CN">
  <meta property="og:image" content="${esc(pageImage)}">
  <meta property="og:image:alt" content="${esc(page.title)} — PySide6-Fluent-Kit">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${esc(fullTitle)}">
  <meta name="twitter:description" content="${esc(description)}">
  <meta name="twitter:image" content="${esc(pageImage)}">
  <script type="application/ld+json">${JSON.stringify(jsonLd)}</script>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230d161b'/%3E%3Cpath d='M7 7h10v4H11v4h6v4h-6v6H7V7zm12 0h6l-3 18h-3V7z' fill='%231bc7d4'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="../styles.css">
  <style>
    .seo-shell { max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 36px; }
    .seo-top { position: sticky; top: 0; z-index: 20; border-bottom: 1px solid var(--border, #1e2d33); background: var(--bg-header, #0b1114); }
    .seo-top-inner { max-width: 1180px; margin: 0 auto; padding: 14px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    .seo-brand { font-weight: 700; color: var(--text-primary, #e6f1f5); text-decoration: none; }
    .seo-actions { display: flex; gap: 14px; align-items: center; font-size: 14px; }
    .seo-actions a { color: var(--accent, #1bc7d4); text-decoration: none; }
    .seo-nav ul { list-style: none; margin: 0; padding: 0; font-size: 14px; line-height: 1.9; }
    .seo-nav a { color: var(--text-muted, #93a7b0); text-decoration: none; display: block; padding: 1px 0; }
    .seo-nav a.is-active, .seo-nav a:hover { color: var(--accent, #1bc7d4); }
    .seo-article h1 { margin-top: 0; font-size: 2rem; line-height: 1.25; }
    .seo-article h2 { margin-top: 34px; padding-top: 18px; border-top: 1px solid var(--border, #1e2d33); }
    .seo-article h3 { margin-top: 24px; color: var(--accent, #1bc7d4); }
    .seo-article p, .seo-article li { line-height: 1.75; color: var(--text-secondary, #cbd8de); }
    .seo-muted { color: var(--text-muted, #93a7b0); font-size: 14px; }
    .seo-callout { margin: 16px 0; padding: 12px 16px; border-left: 3px solid var(--accent, #1bc7d4); background: rgba(27, 199, 212, 0.08); }
    .seo-code { padding: 14px 16px; overflow-x: auto; border-radius: 8px; background: #0f171b; border: 1px solid var(--border, #1e2d33); font-size: 13px; line-height: 1.6; color: #e2eef2; }
    .seo-images { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin: 14px 0; }
    .seo-images figure { margin: 0; }
    .seo-images img { max-width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--border, #1e2d33); background: #fff; }
    .seo-images figcaption { font-size: 13px; color: var(--text-muted, #93a7b0); margin-top: 6px; }
    .seo-api-table th { width: 108px; }
    .seo-pager { margin-top: 40px; padding-top: 20px; border-top: 1px solid var(--border, #1e2d33); display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
    @media (max-width: 860px) { .seo-shell { grid-template-columns: 1fr; } .seo-nav { order: 2; border-top: 1px solid var(--border, #1e2d33); padding-top: 20px; } }
  </style>
</head>
<body>
  <header class="seo-top">
    <div class="seo-top-inner">
      <a class="seo-brand" href="../">PySide6-Fluent-Kit</a>
      <nav class="seo-actions" aria-label="快捷导航">
        <a href="./about.html">简介</a>
        <a href="${esc(interactiveUrl)}">交互式文档</a>
        <a href="./quick-start.html#download-gallery">运行 Gallery</a>
        <a href="../en/" hreflang="en" lang="en">English</a>
        <a href="${esc(RELEASES_URL)}" target="_blank" rel="noopener noreferrer">Releases</a>
        <a href="${esc(PYPI_URL)}" target="_blank" rel="noopener noreferrer">PyPI</a>
        <a href="${esc(REPO_URL)}" target="_blank" rel="noopener noreferrer">GitHub</a>
      </nav>
    </div>
  </header>
  <div class="seo-shell">
    <aside class="seo-nav" aria-label="全部文档页面">
      <ul>
        ${tocLinks}
      </ul>
    </aside>
    <main class="seo-article">
      <p class="seo-muted">${esc(page.category || '文档')}</p>
      <h1>${esc(page.title)}</h1>
      <p>${inlineMd(page.lead || '')}</p>
      ${bodyParts.join('\n      ')}
      <nav class="seo-pager" aria-label="页面翻页">
        <div>${prev ? `<a href="./${esc(prev.id)}.html">上一页：${esc(prev.title)}</a>` : ''}</div>
        <div>${next ? `<a href="./${esc(next.id)}.html">下一页：${esc(next.title)}</a>` : ''}</div>
      </nav>
    </main>
  </div>
</body>
</html>
`;
}

function renderEnglishPage(allPages) {
  const byId = new Map(allPages.map(p => [p.id, p]));
  const description = 'PySide6-Fluent-Kit (fluentkit): Fluent Design / WinUI 3 widget library for PySide6 (Qt 6) with Mica/Acrylic windows, 131+ widgets, ECharts, Vispy and AI chat.';
  const fullTitle = 'PySide6-Fluent-Kit — Fluent Design Widget Library for PySide6 (Qt 6)';
  const docLinks = [
    ['about', 'Project Overview', 'What PySide6-Fluent-Kit provides, widget coverage and architecture.'],
    ['quick-start', 'Quick Start', 'Install from PyPI, run the minimal FluentWindow example and launch Liber Gallery.'],
    ['source-install', 'Install from Source', 'Set up the editable .venv development environment and build wheels.'],
    ['windows', 'Fluent Windows', 'FluentWindow, MSFluentWindow, SplitFluentWindow and native Mica / Acrylic materials.'],
    ['navigation-widgets', 'Navigation Widgets', 'Sidebar navigation, menus, breadcrumbs and adaptive navigation controls.'],
    ['buttons', 'Buttons', 'Filled, outlined, text, round, glass, hyperlink and toggle push buttons.'],
    ['combos', 'Combo Boxes', 'Editable, multi-select, tree and font combo boxes with Fluent popups.'],
    ['sliders', 'Sliders & Numeric Inputs', 'Range slider, spin boxes, progress sliders and numeric inputs.'],
    ['data-views', 'Lists, Tables & Trees', 'List, table, tree and grid view widgets with Fluent styling.'],
    ['data-workspace', 'Data Workspace & App Workflows', 'Paged data tables, RemoteSearchSelector, AsyncFormWizard and filter builders.'],
    ['vispy', 'Vispy 2D/3D & DrawingView', 'Interactive 2D/3D engineering scenes and a built-in 2D drawing workbench.'],
    ['echarts', 'ECharts Charts', 'WebEngine-powered ECharts with ChartManager and preset chart suites.'],
    ['chat-streaming', 'Streaming Chat (WebEngine)', 'Markdown, code highlighting and KaTeX streaming chat view.'],
    ['chat-native', 'Native Chat (Qt)', 'Pure Qt conversation view for lightweight AI chat interfaces.'],
    ['theme', 'Theme & Styling', 'Light, dark and auto themes, accent colors and design tokens.'],
    ['designer', 'Qt Designer Support', 'Promoted widget headers for designing Fluent UIs in Qt Designer.'],
    ['hybrid-window', 'QML Hybrid Window', 'FluentHybridWindow with Qt Quick rendering and QML bridge.'],
    ['faq', 'FAQ', 'Installation, high-DPI, Mica/Acrylic, packaging and troubleshooting answers.'],
    ['changelog', 'Changelog', 'Release history and detailed changes for PySide6-Fluent-Kit.']
  ].filter(([id]) => byId.has(id));
  const docListHtml = docLinks.map(([id, label, desc]) =>
    `        <li><a href="../pages/${esc(id)}.html">${esc(label)}</a> — ${esc(desc)}</li>`
  ).join('\n');

  const englishFaq = [
    {
      question: 'What is PySide6-Fluent-Kit?',
      answer: 'PySide6-Fluent-Kit (import name fluentkit) is a modern Fluent Design widget library for PySide6 and Qt 6 desktop applications. It provides 131+ extended Fluent widgets, 13 functional categories with 294 control-level Gallery entries, Windows 11 Mica / Mica Alt / Acrylic window materials, a Theme Designer, ECharts, Vispy 2D/3D, DrawingView, AI chat views and data workspace components.'
    },
    {
      question: 'Does PySide6-Fluent-Kit support Windows 11 Mica and Acrylic materials?',
      answer: 'Yes. FluentWindow and related window classes support Solid, Mica, Mica Alt, Acrylic and high-contrast modes on Windows 11, with native title-bar synchronization and a paired frameless window package, PySide6-Frameless-Kit.'
    },
    {
      question: 'How is it related to PySide6-Fluent-Widgets or qfluentwidgets?',
      answer: 'PySide6-Fluent-Kit uses an independent distribution and import namespace (fluentkit and framelesskit) with no legacy compatibility shim, so it can coexist in the same Python environment as upstream PySide6-Fluent-Widgets (qfluentwidgets). The project is derived from zhiyiYo/PyQt-Fluent-Widgets under GPLv3.'
    },
    {
      question: 'Which Python and PySide6 versions are supported?',
      answer: 'The package requires Python 3.9 or newer and PySide6 6.5.0 or newer; Python 3.11 and 3.13 with PySide6 6.12.1 are the primary tested environments. The paired window package is PySide6-Frameless-Kit 1.0.2.'
    },
    {
      question: 'Is PySide6-Fluent-Kit free to use?',
      answer: 'PySide6-Fluent-Kit is distributed under the GPLv3 license for non-commercial use. Source code, documentation and prebuilt Windows Gallery installers are available on GitHub and PyPI.'
    }
  ];
  const faqHtml = englishFaq.map(item =>
    `      <h3>${esc(item.question)}</h3>\n      <p>${esc(item.answer)}</p>`
  ).join('\n');

  const enJsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebPage',
        name: fullTitle,
        description,
        url: EN_URL,
        inLanguage: 'en',
        isPartOf: { '@type': 'WebSite', name: 'PySide6-Fluent-Kit', url: HOME_URL, inLanguage: ['zh-CN', 'en'] },
        primaryImageOfPage: { '@type': 'ImageObject', url: DEFAULT_OG_IMAGE },
        about: {
          '@type': 'SoftwareApplication',
          name: 'PySide6-Fluent-Kit',
          alternateName: 'fluentkit',
          applicationCategory: 'DeveloperApplication',
          operatingSystem: 'Windows, Linux, macOS',
          softwareVersion: CURRENT_VERSION,
          downloadUrl: PYPI_URL,
          license: 'https://www.gnu.org/licenses/gpl-3.0.html'
        }
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'PySide6-Fluent-Kit Docs (English)', item: EN_URL }
        ]
      },
      {
        '@type': 'FAQPage',
        mainEntity: englishFaq.map(item => ({
          '@type': 'Question',
          name: item.question,
          acceptedAnswer: { '@type': 'Answer', text: item.answer }
        }))
      }
    ]
  };

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${esc(fullTitle)}</title>
  <meta name="description" content="${esc(description)}">
  <meta name="keywords" content="PySide6, PySide6-Fluent-Kit, fluentkit, Fluent Design, WinUI 3, Qt 6, Qt widgets, Python GUI, Windows 11, Mica, Acrylic, frameless window, Theme Designer, ECharts, Vispy, DrawingView, AI chat, data workspace, QML Hybrid">
  <meta name="author" content="liber">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#0b1114">
  <link rel="canonical" href="${esc(EN_URL)}">
  <link rel="alternate" hreflang="zh-CN" href="${esc(HOME_URL)}">
  <link rel="alternate" hreflang="en" href="${esc(EN_URL)}">
  <link rel="alternate" hreflang="x-default" href="${esc(EN_URL)}">
  <link rel="alternate" type="application/atom+xml" title="PySide6-Fluent-Kit Releases" href="${esc(FEED_URL)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="PySide6-Fluent-Kit">
  <meta property="og:title" content="${esc(fullTitle)}">
  <meta property="og:description" content="${esc(description)}">
  <meta property="og:url" content="${esc(EN_URL)}">
  <meta property="og:locale" content="en_US">
  <meta property="og:locale:alternate" content="zh_CN">
  <meta property="og:image" content="${esc(DEFAULT_OG_IMAGE)}">
  <meta property="og:image:alt" content="PySide6-Fluent-Kit — Fluent Design widget library for PySide6">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${esc(fullTitle)}">
  <meta name="twitter:description" content="${esc(description)}">
  <meta name="twitter:image" content="${esc(DEFAULT_OG_IMAGE)}">
  <script type="application/ld+json">${JSON.stringify(enJsonLd)}</script>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230d161b'/%3E%3Cpath d='M7 7h10v4H11v4h6v4h-6v6H7V7zm12 0h6l-3 18h-3V7z' fill='%231bc7d4'/%3E%3C/svg%3E">
  <style>
    :root { color-scheme: dark; --bg: #0b1114; --panel: #101a1f; --border: #1e2d33; --text: #e6f1f5; --muted: #93a7b0; --accent: #1bc7d4; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif; background: var(--bg); color: var(--text); line-height: 1.7; }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .top { position: sticky; top: 0; z-index: 10; border-bottom: 1px solid var(--border); background: rgba(11, 17, 20, 0.94); backdrop-filter: blur(10px); }
    .top-inner { max-width: 1080px; margin: 0 auto; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    .brand { font-weight: 700; color: var(--text); font-size: 17px; }
    .top nav { display: flex; gap: 16px; flex-wrap: wrap; font-size: 14px; }
    main { max-width: 1080px; margin: 0 auto; padding: 28px 20px 64px; }
    .hero h1 { margin: 0 0 8px; font-size: 2.35rem; line-height: 1.2; }
    .hero p { color: var(--muted); font-size: 1.05rem; max-width: 820px; }
    .hero img { display: block; max-width: 100%; height: auto; margin: 22px 0 8px; border-radius: 10px; border: 1px solid var(--border); background: #fff; }
    .hero figcaption { color: var(--muted); font-size: 13px; }
    h2 { margin-top: 40px; padding-top: 18px; border-top: 1px solid var(--border); font-size: 1.55rem; }
    h3 { margin: 22px 0 6px; color: var(--accent); font-size: 1.1rem; }
    ul { padding-left: 22px; }
    li { margin: 5px 0; }
    code { padding: 1px 5px; border-radius: 4px; background: #0f171b; border: 1px solid var(--border); font-size: 0.92em; }
    pre { padding: 14px 16px; overflow-x: auto; border-radius: 8px; background: #0f171b; border: 1px solid var(--border); font-size: 13px; line-height: 1.6; }
    pre code { padding: 0; border: 0; background: transparent; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 8px 24px; padding-left: 0; list-style: none; }
    footer { margin-top: 48px; padding-top: 18px; border-top: 1px solid var(--border); color: var(--muted); font-size: 14px; display: flex; flex-wrap: wrap; gap: 8px 18px; }
  </style>
</head>
<body>
  <header class="top">
    <div class="top-inner">
      <a class="brand" href="./">PySide6-Fluent-Kit</a>
      <nav aria-label="Site links">
        <a href="../pages/about.html">Docs</a>
        <a href="../pages/quick-start.html">Install</a>
        <a href="${esc(REPO_URL)}" target="_blank" rel="noopener noreferrer">GitHub</a>
        <a href="${esc(PYPI_URL)}" target="_blank" rel="noopener noreferrer">PyPI</a>
        <a href="${esc(RELEASES_URL)}" target="_blank" rel="noopener noreferrer">Releases</a>
        <a href="../" hreflang="zh-CN" lang="zh-CN">中文文档</a>
      </nav>
    </div>
  </header>
  <main>
    <section class="hero">
      <h1>PySide6-Fluent-Kit</h1>
      <p>A modern <strong>Fluent Design / WinUI 3 style</strong> widget library for <strong>PySide6 (Qt 6)</strong> desktop applications, with native Windows 11 Mica, Mica Alt and Acrylic window materials, 131+ extended Fluent widgets, a Theme Designer, ECharts, Vispy 2D/3D, DrawingView, AI chat views and data workspace components.</p>
      <figure>
        <img src="../assets/liber/adaptive-layout.png" alt="PySide6-Fluent-Kit Liber Gallery showing an adaptive Fluent window layout on Windows 11" loading="eager">
        <figcaption>Liber Gallery with adaptive sidebar navigation and Fluent Design chrome.</figcaption>
      </figure>
    </section>

    <h2>What is PySide6-Fluent-Kit?</h2>
    <p>PySide6-Fluent-Kit is published on PyPI as <code>PySide6-Fluent-Kit</code> with the Python import package <code>fluentkit</code>. It pairs with <a href="https://github.com/liberalchang/PySide6-Frameless-Kit">PySide6-Frameless-Kit</a> (<code>framelesskit</code>) for native frameless windows. The project uses an independent namespace with no legacy compatibility shim, so it can coexist with upstream <code>PySide6-Fluent-Widgets</code> (<code>qfluentwidgets</code>) in the same environment.</p>
    <p>Liber Gallery provides 13 functional categories, 294 control-level entries and 53 demos, covering inputs, navigation, windows, feedback, data views, charts, drawing, 3D visualization, AI chat and domain workflows.</p>

    <h2>Key Features</h2>
    <ul>
      <li><strong>Native Windows 11 materials:</strong> Solid, Mica, Mica Alt, Acrylic and high-contrast modes with frameless windows, snap layouts and native dark title bar sync.</li>
      <li><strong>131+ extended Fluent widgets:</strong> buttons, inputs, combo boxes, range sliders, tables, trees, cards, layouts, dialogs, flyouts, timeline, carousels, color pickers and more.</li>
      <li><strong>Adaptive window navigation:</strong> optional <code>autoExpandWidth</code>, <code>autoResizeNavigation</code> and <code>autoDetectContentMinimumWidth</code> automatically size and collapse the sidebar for <code>FluentWindow</code>, <code>SplitFluentWindow</code>, <code>FilledFluentWindow</code> and <code>FilledSplitFluentWindow</code>.</li>
      <li><strong>Engineering visualization:</strong> Vispy 2D/3D widgets, a Fluent <code>DrawingViewWorkbench</code> with SVG export, and WebEngine-powered <code>EChartsWidget</code> with <code>ChartManager</code> presets.</li>
      <li><strong>AI &amp; data workspaces:</strong> <code>StreamingChatView</code> (WebEngine) and <code>ChatConversationView</code> (pure Qt), paged data tables, <code>RemoteSearchSelector</code>, <code>AsyncFormWizard</code> and filter builders.</li>
      <li><strong>Theme Designer &amp; QML Hybrid:</strong> built-in light/dark/auto themes, accent colors, three UI densities, and <code>FluentHybridWindow</code> with Qt Quick rendering.</li>
    </ul>

    <h2>Installation</h2>
    <pre><code># Lite (basic widgets do not require numpy)
python -m pip install PySide6-Fluent-Kit==${CURRENT_VERSION}

# Full (adds vispy, numpy, PyOpenGL, scipy, pillow, PySide6-Addons, etc.)
python -m pip install "PySide6-Fluent-Kit[full]==${CURRENT_VERSION}"</code></pre>
    <p>Requirements: Python 3.9+, PySide6 6.5.0+, <code>PySide6-Frameless-Kit==1.0.2</code> and <code>darkdetect</code>. See the <a href="../pages/quick-start.html">Quick Start guide</a> and <a href="../pages/source-install.html">source installation guide</a>.</p>

    <h2>Quick Start</h2>
    <pre><code>import sys
from PySide6.QtWidgets import QApplication
from fluentkit import FluentWindow, PushButton

app = QApplication(sys.argv)
window = FluentWindow()
window.setWindowTitle("PySide6-Fluent-Kit")
window.resize(800, 520)
window.show()
sys.exit(app.exec())</code></pre>

    <h2>Documentation Map</h2>
    <p>The full widget reference is available as crawlable static pages (currently in Simplified Chinese) with interactive demos in the main documentation site:</p>
    <ul class="grid">
${docListHtml}
    </ul>

    <h2>Frequently Asked Questions</h2>
${faqHtml}

    <footer>
      <a href="${esc(HOME_URL)}" hreflang="zh-CN" lang="zh-CN">中文文档</a>
      <a href="${esc(REPO_URL)}">GitHub Repository</a>
      <a href="${esc(PYPI_URL)}">PyPI</a>
      <a href="${esc(RELEASES_URL)}">Releases</a>
      <a href="../pages/changelog.html">Changelog</a>
      <a href="../llms.txt">llms.txt</a>
    </footer>
  </main>
</body>
</html>
`;
}

function main() {
  const { guides, official, custom, liber } = loadDocsData();
  const allPages = [...guides, ...official, ...custom, ...liber];
  if (!allPages.length) {
    throw new Error('No pages found in data-*.js');
  }

  fs.mkdirSync(PAGES_DIR, { recursive: true });
  for (const file of fs.readdirSync(PAGES_DIR)) {
    if (file.endsWith('.html')) fs.unlinkSync(path.join(PAGES_DIR, file));
  }

  allPages.forEach((page, idx) => {
    const html = renderStaticPage(page, allPages, idx);
    fs.writeFileSync(path.join(PAGES_DIR, `${page.id}.html`), html, 'utf8');
  });

  fs.mkdirSync(EN_DIR, { recursive: true });
  fs.writeFileSync(path.join(EN_DIR, 'index.html'), renderEnglishPage(allPages), 'utf8');
  fs.writeFileSync(path.join(SITE_DIR, `${INDEXNOW_KEY}.txt`), `${INDEXNOW_KEY}\n`, 'utf8');

  const llms = [
    '# PySide6-Fluent-Kit',
    '',
    '> PySide6-Fluent-Kit (import name fluentkit) is a modern Fluent Design / WinUI 3 style widget library for PySide6 (Qt 6) desktop applications, with Windows 11 Mica / Mica Alt / Acrylic window materials, 131+ extended widgets, Theme Designer, ECharts, Vispy 2D/3D, DrawingView, AI chat views and data workspace components.',
    '',
    `Version: ${CURRENT_VERSION} (${LASTMOD})`,
    '',
    '## Key links',
    '',
    `- [Documentation (Chinese, static pages)](${HOME_URL})`,
    `- [English overview](${EN_URL})`,
    `- [GitHub repository](${REPO_URL})`,
    `- [PyPI package](${PYPI_URL})`,
    `- [Releases](${RELEASES_URL})`,
    `- [Sitemap](${BASE_URL}/sitemap.xml)`,
    `- [Atom feed](${FEED_URL})`,
    '',
    '## Documentation pages',
    '',
    ...allPages.map(p => `- [${p.title}](${pageUrl(p.id)}): ${cleanMetaDescription(p.lead || `${p.title} - PySide6-Fluent-Kit`)}`),
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'llms.txt'), llms, 'utf8');

  const changelogPage = allPages.find(p => p.id === 'changelog');
  const feedEntries = [];
  if (changelogPage && Array.isArray(changelogPage.sections)) {
    for (const sec of changelogPage.sections.slice(0, 15)) {
      const heading = stripMd(sec.heading || '');
      if (!heading) continue;
      const dateMatch = heading.match(/(\d{4}-\d{2}-\d{2})/);
      const updated = dateMatch ? dateMatch[1] : LASTMOD;
      let summaryRaw = '';
      if (Array.isArray(sec.paragraphs) && sec.paragraphs.length) summaryRaw = sec.paragraphs.join(' ');
      if (Array.isArray(sec.bullets) && sec.bullets.length) summaryRaw += (summaryRaw ? ' ' : '') + sec.bullets.join(' ');
      const summary = stripMd(summaryRaw).slice(0, 1000);
      feedEntries.push({
        title: heading,
        url: `${pageUrl('changelog')}#${sec.id || ''}`,
        updated,
        summary
      });
    }
  }
  const feed = [
    '<?xml version="1.0" encoding="utf-8"?>',
    '<feed xmlns="http://www.w3.org/2005/Atom">',
    '  <title>PySide6-Fluent-Kit 更新</title>',
    `  <link href="${esc(FEED_URL)}" rel="self"/>`,
    `  <link href="${esc(pageUrl('changelog'))}"/>`,
    `  <updated>${LASTMOD}T00:00:00Z</updated>`,
    `  <id>${esc(HOME_URL)}</id>`,
    '  <author><name>liber</name></author>',
    ...feedEntries.map(e => [
      '  <entry>',
      `    <title>${esc(e.title)}</title>`,
      `    <link href="${esc(e.url)}"/>`,
      `    <id>${esc(e.url)}</id>`,
      `    <updated>${e.updated}T00:00:00Z</updated>`,
      `    <summary>${esc(e.summary)}</summary>`,
      '  </entry>'
    ].join('\n')),
    '</feed>',
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'feed.xml'), feed, 'utf8');

  const robots = [
    'User-agent: *',
    'Allow: /',
    '',
    `Sitemap: ${BASE_URL}/sitemap.xml`,
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'robots.txt'), robots, 'utf8');

  const homeAlternates = [
    { hreflang: 'zh-CN', href: HOME_URL },
    { hreflang: 'en', href: EN_URL },
    { hreflang: 'x-default', href: EN_URL }
  ];
  const urls = [
    { loc: HOME_URL, priority: '1.0', alternates: homeAlternates },
    { loc: EN_URL, priority: '0.9', alternates: homeAlternates },
    ...allPages.map(p => ({
      loc: pageUrl(p.id),
      priority: p.id === 'about' || p.id === 'quick-start' || p.id === 'source-install' ? '0.9' : '0.8'
    }))
  ];
  const sitemap = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ...urls.map(u => {
      const lines = [
        '  <url>',
        `    <loc>${esc(u.loc)}</loc>`,
        `    <lastmod>${LASTMOD}</lastmod>`,
        `    <priority>${u.priority}</priority>`
      ];
      if (u.alternates) {
        for (const alt of u.alternates) {
          lines.push(`    <xhtml:link rel="alternate" hreflang="${esc(alt.hreflang)}" href="${esc(alt.href)}"/>`);
        }
      }
      lines.push('  </url>');
      return lines.join('\n');
    }),
    '</urlset>',
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'sitemap.xml'), sitemap, 'utf8');

  // Inject crawlable <noscript> directory AND visible footer directory into index.html
  const indexPath = path.join(SITE_DIR, 'index.html');
  let indexHtml = fs.readFileSync(indexPath, 'utf8');
  const startMarker = '<!-- SEO-NOSCRIPT-START -->';
  const endMarker = '<!-- SEO-NOSCRIPT-END -->';
  const listItems = allPages.map(p =>
    `          <li><a href="pages/${esc(p.id)}.html">${esc(p.title)}</a>（${esc(p.category || '文档')}）</li>`
  ).join('\n');
  const noscriptBlock = [
    startMarker,
    '      <noscript>',
    '        <div style="max-width:780px;margin:0 auto;padding:24px 16px;line-height:1.7;">',
    '          <h1>PySide6-Fluent-Kit 文档</h1>',
    `          <p>PySide6-Fluent-Kit 是面向 PySide6 桌面应用的现代 Fluent Design 控件库，当前版本 ${CURRENT_VERSION}（${LASTMOD}），导入包名为 <code>fluentkit</code>，配套窗口库 <code>PySide6-Frameless-Kit</code>（<code>framelesskit</code>）。覆盖基础输入、导航、反馈、数据工作区、窗口材质、主题设计器、Vispy 2D/3D、DrawingView、ECharts 图表、AI 对话工作台与 QML Hybrid 混合窗口。基础控件无须 numpy：<code>pip install PySide6-Fluent-Kit==${CURRENT_VERSION}</code>；完整依赖：<code>pip install &quot;PySide6-Fluent-Kit[full]==${CURRENT_VERSION}&quot;</code>。</p>`,
    `          <p><strong>Gallery 与发行页：</strong><a href="pages/quick-start.html#download-gallery">本地启动与打包说明</a> | <a href="en/">English overview</a> | <a href="${RELEASES_URL}">GitHub Releases</a> | <a href="${PYPI_URL}">PyPI（${CURRENT_VERSION}）</a></p>`,
    '          <h2>全部文档页面</h2>',
    '          <ul>',
    listItems,
    '          </ul>',
    `          <p><a href="${RELEASES_URL}">GitHub Releases</a> | <a href="${REPO_URL}">GitHub 仓库</a> | <a href="${PYPI_URL}">PyPI</a> | <a href="en/">English overview</a> | <a href="llms.txt">llms.txt</a></p>`,
    '        </div>',
    '      </noscript>',
    `      ${endMarker}`
  ].join('\n');

  if (indexHtml.includes(startMarker) && indexHtml.includes(endMarker)) {
    const re = new RegExp(`${startMarker}[\\s\\S]*?${endMarker}`);
    indexHtml = indexHtml.replace(re, noscriptBlock);
  } else {
    indexHtml = indexHtml.replace(
      '<article class="doc-article" id="doc-article"></article>',
      `<article class="doc-article" id="doc-article">\n${noscriptBlock}\n      </article>`
    );
  }

  // Visible HTML page directory in footer (crawlable without relying on <noscript>)
  const footerStart = '<!-- SEO-FOOTER-START -->';
  const footerEnd = '<!-- SEO-FOOTER-END -->';
  const compactItems = allPages.map(p =>
    `          <li><a href="pages/${esc(p.id)}.html">${esc(p.title)}</a></li>`
  ).join('\n');
  const footerBlock = [
    footerStart,
    '      <nav class="seo-site-directory" aria-label="文档静态页面目录">',
    '        <div><strong>文档目录</strong> · <a href="en/">English overview</a> · <a href="llms.txt">llms.txt</a></div>',
    '        <ul class="seo-site-directory-list">',
    compactItems,
    '        </ul>',
    '      </nav>',
    `      ${footerEnd}`
  ].join('\n');

  if (indexHtml.includes(footerStart) && indexHtml.includes(footerEnd)) {
    const fre = new RegExp(`${footerStart}[\\s\\S]*?${footerEnd}`);
    indexHtml = indexHtml.replace(fre, footerBlock);
  } else {
    indexHtml = indexHtml.replace(
      '<footer class="doc-footer" id="doc-footer"></footer>',
      `<footer class="doc-footer" id="doc-footer"></footer>\n${footerBlock}`
    );
  }

  fs.writeFileSync(indexPath, indexHtml, 'utf8');

  console.log(`Generated ${allPages.length} static pages, English landing page, sitemap.xml (${urls.length} URLs), robots.txt, llms.txt, feed.xml, IndexNow key file, and updated index.html noscript & visible footer directory.`);
}

main();
