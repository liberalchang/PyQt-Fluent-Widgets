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
const RELEASE_TAG_URL = 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases/tag/v2.0.0';
const GALLERY_INSTALLER_NAME = 'PySide6-Fluent-Kit-Gallery_Setup_2.0.0_x64.exe';
const GALLERY_INSTALLER_URL = `https://github.com/liberalchang/PySide6-Fluent-Kit/releases/download/v2.0.0/${GALLERY_INSTALLER_NAME}`;
const CURRENT_VERSION = '2.0.0';
const LASTMOD = '2026-12-30';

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
  if (Array.isArray(page.widgetGroups)) {
    for (const g of page.widgetGroups) {
      for (const w of g.widgets || []) widgetNames.push(w.name);
    }
  }
  if (Array.isArray(page.widgets)) {
    for (const w of page.widgets) widgetNames.push(w.name);
  }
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

  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'TechArticle',
    headline: fullTitle,
    description,
    url: canonical,
    inLanguage: 'zh-CN',
    dateModified: LASTMOD,
    author: { '@type': 'Person', name: 'liber' },
    isPartOf: {
      '@type': 'WebSite',
      name: 'PySide6-Fluent-Kit',
      url: `${BASE_URL}/`
    }
  };

  return `<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${esc(fullTitle)}</title>
  <meta name="description" content="${esc(description)}">
  <meta name="keywords" content="${esc(keywords)}">
  <meta name="author" content="liber">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="${esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="PySide6-Fluent-Kit">
  <meta property="og:title" content="${esc(fullTitle)}">
  <meta property="og:description" content="${esc(description)}">
  <meta property="og:url" content="${esc(canonical)}">
  <meta property="og:locale" content="zh_CN">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="${esc(fullTitle)}">
  <meta name="twitter:description" content="${esc(description)}">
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
        <a href="${esc(GALLERY_INSTALLER_URL)}" target="_blank" rel="noopener noreferrer">下载 Gallery</a>
        <a href="${esc(RELEASE_TAG_URL)}" target="_blank" rel="noopener noreferrer">Release v${CURRENT_VERSION}</a>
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

  const robots = [
    'User-agent: *',
    'Allow: /',
    '',
    `Sitemap: ${BASE_URL}/sitemap.xml`,
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'robots.txt'), robots, 'utf8');

  const urls = [
    { loc: `${BASE_URL}/`, priority: '1.0' },
    ...allPages.map(p => ({
      loc: pageUrl(p.id),
      priority: p.id === 'about' || p.id === 'quick-start' || p.id === 'source-install' ? '0.9' : '0.8'
    }))
  ];
  const sitemap = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...urls.map(u => `  <url>\n    <loc>${esc(u.loc)}</loc>\n    <lastmod>${LASTMOD}</lastmod>\n    <priority>${u.priority}</priority>\n  </url>`),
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
    `          <p><strong>下载 Gallery（Windows x64）：</strong><a href="${GALLERY_INSTALLER_URL}">${GALLERY_INSTALLER_NAME}</a> | <a href="${RELEASE_TAG_URL}">GitHub Release v${CURRENT_VERSION}</a> | <a href="${RELEASES_URL}">全部 Releases</a></p>`,
    '          <h2>全部文档页面</h2>',
    '          <ul>',
    listItems,
    '          </ul>',
    `          <p><a href="${RELEASE_TAG_URL}">Release v${CURRENT_VERSION}</a> | <a href="${RELEASES_URL}">GitHub Releases</a> | <a href="${REPO_URL}">GitHub 仓库</a> | <a href="${PYPI_URL}">PyPI</a></p>`,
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
    '        <div><strong>文档目录</strong></div>',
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

  console.log(`Generated ${allPages.length} static pages, sitemap.xml (${urls.length} URLs), robots.txt, and updated index.html noscript & visible footer directory.`);
}

main();
