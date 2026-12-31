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
const CURRENT_VERSION = '2.1.2';
const LASTMOD = '2026-12-31';
// 32-hex IndexNow key; its file <key>.txt must sit at the site root for host verification.
const INDEXNOW_KEY = 'a8c4e6f2b9d1473f8e5a6c0b2d7f1e93';
const DEFAULT_OG_IMAGE = `${BASE_URL}/assets/top-navigation.png`;
const EN_DEFAULT_OG_IMAGE = `${BASE_URL}/assets/en/top-navigation.png`;
const HOME_URL = `${BASE_URL}/`;
const EN_URL = `${BASE_URL}/en/`;
const FEED_URL = `${BASE_URL}/feed.xml`;
const EN_DIR = path.join(SITE_DIR, 'en');
const EN_PAGES_DIR = path.join(EN_DIR, 'pages');

function loadDocsData(lang = 'zh') {
  const sandbox = { window: {} };
  vm.createContext(sandbox);
  const files = lang === 'en'
    ? ['data-guides.en.js', 'data-ia.en.js']
    : ['data-guides.js', 'data-ia.js'];
  for (const file of files) {
    const full = path.join(SITE_DIR, file);
    if (!fs.existsSync(full)) continue;
    const code = fs.readFileSync(full, 'utf8');
    vm.runInContext(code, sandbox, { filename: file });
  }
  if (lang === 'en') {
    return {
      guides: sandbox.window.DOCS_GUIDES_EN || [],
      ia: sandbox.window.DOCS_IA_EN || { pages: [], legacyRoutes: {} }
    };
  }
  return {
    guides: sandbox.window.DOCS_GUIDES || [],
    ia: sandbox.window.DOCS_IA || { pages: [], legacyRoutes: {} }
  };
}

// Strip internal milestone codes from any user-visible title/heading.
function stripMilestones(str) {
  return String(str ?? '')
    .replace(/\bM\d{1,2}(?:\s*[–—\-/]\s*M?\d{1,2})?\b/g, '')
    .replace(/[（(]\s*[)）]/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/^[\s,，、;；:：/\-]+/, '')
    .replace(/[\s,，、;；:：/\-]+$/, '')
    .trim();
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

function cleanMetaDescription(raw, maxLen = 155, lang = 'zh') {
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

  if (lang === 'en') {
    if (text.length <= maxLen) return text;
    const headEn = text.slice(0, maxLen);
    const minCutEn = Math.floor(maxLen * 0.55);
    for (const sep of ['. ', '; ', ', ', ' ']) {
      const idx = headEn.lastIndexOf(sep);
      if (idx >= minCutEn) {
        const candidate = headEn.slice(0, idx).trim().replace(/[,;:\s]+$/, '');
        if (candidate.length >= minCutEn) {
          return candidate.endsWith('.') ? candidate : `${candidate}.`;
        }
      }
    }
    return `${headEn.replace(/[,;:\s]+$/, '').trim()}…`;
  }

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

function enPageUrl(id) {
  return `${BASE_URL}/en/pages/${encodeURIComponent(id)}.html`;
}

function enAssetRel(src) {
  let s = String(src || '');
  if (/^(?:https?:)?\/\//.test(s) || s.indexOf('data:') === 0 || s.indexOf('/') === 0) return s;
  s = s.replace(/^(\.\.\/)+/, '');
  if (s.indexOf('assets/en/') === 0) return s;
  if (s.indexOf('assets/') === 0) return `assets/en/${s.slice('assets/'.length)}`;
  return s;
}

function renderWidget(w, lang = 'zh') {
  const isEn = lang === 'en';
  const parts = [];
  parts.push(`<section id="${esc(w.id)}" class="seo-widget" data-origin="${esc(w.origin || '')}" data-subcategory="${esc(w.subcategory || '')}">`);
  parts.push(`<h3>${esc(w.name)}${w.tag ? ` <span class="seo-tag">${esc(w.tag)}</span>` : ''}</h3>`);
  if (w.summary) parts.push(`<p>${inlineMd(w.summary)}</p>`);
  if (w.difference) parts.push(`<p class="seo-muted">${inlineMd(w.difference)}</p>`);
  if (Array.isArray(w.images) && w.images.length) {
    parts.push('<div class="seo-images">');
    for (const img of w.images) {
      const src = isEn
        ? `../../${enAssetRel(img.src)}`
        : (img.src.startsWith('assets/') ? `../${img.src}` : img.src);
      parts.push(`<figure><img src="${esc(src)}" alt="${esc(img.alt || w.name)}" loading="lazy">`);
      if (img.caption) parts.push(`<figcaption>${esc(img.caption)}</figcaption>`);
      parts.push('</figure>');
    }
    parts.push('</div>');
  }
  if (w.api) {
    const rows = [];
    if (isEn) {
      if (w.api.importPath) rows.push(`<tr><th>Import</th><td><code>${esc(stripMd(w.api.importPath))}</code></td></tr>`);
      if (w.api.signature) rows.push(`<tr><th>Signature</th><td><code>${esc(stripMd(w.api.signature))}</code></td></tr>`);
      if (w.api.methods) rows.push(`<tr><th>Common methods</th><td>${inlineMd(w.api.methods)}</td></tr>`);
      if (w.api.signals) rows.push(`<tr><th>Common signals</th><td>${inlineMd(w.api.signals)}</td></tr>`);
    } else {
      if (w.api.importPath) rows.push(`<tr><th>导入</th><td><code>${esc(stripMd(w.api.importPath))}</code></td></tr>`);
      if (w.api.signature) rows.push(`<tr><th>构造签名</th><td><code>${esc(stripMd(w.api.signature))}</code></td></tr>`);
      if (w.api.methods) rows.push(`<tr><th>常用方法</th><td>${inlineMd(w.api.methods)}</td></tr>`);
      if (w.api.signals) rows.push(`<tr><th>常用信号</th><td>${inlineMd(w.api.signals)}</td></tr>`);
    }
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

function renderStaticPage(page, allPages, idx, enPageIds = new Set()) {
  const prev = idx > 0 ? allPages[idx - 1] : null;
  const next = idx < allPages.length - 1 ? allPages[idx + 1] : null;
  const pageTitle = stripMilestones(page.title);
  const description = cleanMetaDescription(page.lead || `${pageTitle} - PySide6-Fluent-Kit 控件库文档。`);
  const fullTitle = `${pageTitle} | PySide6-Fluent-Kit 文档`;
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
  const keywords = ['PySide6', 'PySide6 Fluent Widgets', 'PySide6 Fluent UI', 'PySide6-Fluent-Widgets', 'Fluent Design', 'PySide6-Fluent-Kit', 'fluentkit', pageTitle, page.category, ...widgetNames].filter(Boolean).slice(0, 24).join(', ');

  const bodyParts = [];
  if (page.module) bodyParts.push(`<p class="seo-muted">模块：<code>${esc(page.module)}</code></p>`);
  if (page.importHint) bodyParts.push(`<pre class="seo-code"><code>${esc(page.importHint)}</code></pre>`);
  if (page.callout?.text) bodyParts.push(`<blockquote class="seo-callout">${inlineMd(page.callout.text)}</blockquote>`);
  if (Array.isArray(page.sections)) {
    for (const sec of page.sections) bodyParts.push(renderSection(sec));
  }
  if (Array.isArray(page.widgetGroups)) {
    for (const grp of page.widgetGroups) {
      const grpId = grp.id ? ` id="${esc(grp.id)}"` : '';
      bodyParts.push(`<section class="seo-subcategory"${grpId}><h2>${esc(grp.title)}</h2>`);
      for (const w of grp.widgets || []) bodyParts.push(renderWidget(w));
      bodyParts.push('</section>');
    }
  }
  if (Array.isArray(page.widgets) && page.widgets.length) {
    bodyParts.push('<h2>控件与示例</h2>');
    for (const w of page.widgets) bodyParts.push(renderWidget(w));
  }

  const tocLinks = allPages.map(p =>
    `<li><a href="./${esc(p.id)}.html"${p.id === page.id ? ' aria-current="page" class="is-active"' : ''}>${esc(stripMilestones(p.title))}</a></li>`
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
        { '@type': 'ListItem', position: 2, name: pageTitle, item: canonical }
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
${enPageIds.has(page.id) ? `  <link rel="alternate" hreflang="en" href="${esc(enPageUrl(page.id))}">\n` : ''}  <link rel="alternate" hreflang="x-default" href="${esc(canonical)}">
  <link rel="alternate" type="application/atom+xml" title="PySide6-Fluent-Kit 更新" href="${esc(FEED_URL)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="PySide6-Fluent-Kit">
  <meta property="og:title" content="${esc(fullTitle)}">
  <meta property="og:description" content="${esc(description)}">
  <meta property="og:url" content="${esc(canonical)}">
  <meta property="og:locale" content="zh_CN">
  <meta property="og:image" content="${esc(pageImage)}">
  <meta property="og:image:alt" content="${esc(pageTitle || stripMilestones(page.title))} — PySide6-Fluent-Kit">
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
      <h1>${esc(pageTitle || stripMilestones(page.title))}</h1>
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

function renderEnglishStaticPage(page, allEnPages, idx, zhPageIds) {
  const prev = idx > 0 ? allEnPages[idx - 1] : null;
  const next = idx < allEnPages.length - 1 ? allEnPages[idx + 1] : null;
  const pageTitle = stripMilestones(page.title);
  const description = cleanMetaDescription(page.lead || `${pageTitle} - PySide6-Fluent-Kit documentation.`, 155, 'en');
  const fullTitle = `${pageTitle} | PySide6-Fluent-Kit Docs`;
  const canonical = enPageUrl(page.id);
  const zhCanonical = pageUrl(page.id);
  const hasZh = zhPageIds.has(page.id);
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
  const pageImage = firstAssetImage ? `${BASE_URL}/${enAssetRel(firstAssetImage)}` : EN_DEFAULT_OG_IMAGE;
  const keywords = ['PySide6', 'PySide6 Fluent Widgets', 'PySide6 Fluent UI', 'PySide6-Fluent-Widgets', 'Fluent Design', 'PySide6-Fluent-Kit', 'fluentkit', pageTitle, page.category, ...widgetNames].filter(Boolean).slice(0, 24).join(', ');

  const bodyParts = [];
  if (page.module) bodyParts.push(`<p class="seo-muted">Module: <code>${esc(page.module)}</code></p>`);
  if (page.importHint) bodyParts.push(`<pre class="seo-code"><code>${esc(page.importHint)}</code></pre>`);
  if (page.callout?.text) bodyParts.push(`<blockquote class="seo-callout">${inlineMd(page.callout.text)}</blockquote>`);
  if (Array.isArray(page.sections)) {
    for (const sec of page.sections) bodyParts.push(renderSection(sec));
  }
  if (Array.isArray(page.widgetGroups)) {
    for (const grp of page.widgetGroups) {
      const grpId = grp.id ? ` id="${esc(grp.id)}"` : '';
      bodyParts.push(`<section class="seo-subcategory"${grpId}><h2>${esc(grp.title)}</h2>`);
      for (const w of grp.widgets || []) bodyParts.push(renderWidget(w, 'en'));
      bodyParts.push('</section>');
    }
  }
  if (Array.isArray(page.widgets) && page.widgets.length) {
    bodyParts.push('<h2>Widgets &amp; Examples</h2>');
    for (const w of page.widgets) bodyParts.push(renderWidget(w, 'en'));
  }

  const tocLinks = allEnPages.map(p =>
    `<li><a href="./${esc(p.id)}.html"${p.id === page.id ? ' aria-current="page" class="is-active"' : ''}>${esc(stripMilestones(p.title))}</a></li>`
  ).join('\n');

  const jsonLdGraph = [
    {
      '@type': 'TechArticle',
      headline: fullTitle,
      description,
      url: canonical,
      mainEntityOfPage: canonical,
      inLanguage: 'en',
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
        { '@type': 'ListItem', position: 1, name: 'PySide6-Fluent-Kit Docs', item: EN_URL },
        { '@type': 'ListItem', position: 2, name: pageTitle, item: canonical }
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
<html lang="en" data-theme="dark">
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
  <link rel="alternate" hreflang="en" href="${esc(canonical)}">
${hasZh ? `  <link rel="alternate" hreflang="zh-CN" href="${esc(zhCanonical)}">\n` : ''}  <link rel="alternate" hreflang="x-default" href="${esc(canonical)}">
  <link rel="alternate" type="application/atom+xml" title="PySide6-Fluent-Kit Releases" href="${esc(FEED_URL)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="PySide6-Fluent-Kit">
  <meta property="og:title" content="${esc(fullTitle)}">
  <meta property="og:description" content="${esc(description)}">
  <meta property="og:url" content="${esc(canonical)}">
  <meta property="og:locale" content="en_US">
  <meta property="og:locale:alternate" content="zh_CN">
  <meta property="og:image" content="${esc(pageImage)}">
  <meta property="og:image:alt" content="${esc(pageTitle || stripMilestones(page.title))} — PySide6-Fluent-Kit">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${esc(fullTitle)}">
  <meta name="twitter:description" content="${esc(description)}">
  <meta name="twitter:image" content="${esc(pageImage)}">
  <script type="application/ld+json">${JSON.stringify(jsonLd)}</script>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230d161b'/%3E%3Cpath d='M7 7h10v4H11v4h6v4h-6v6H7V7zm12 0h6l-3 18h-3V7z' fill='%231bc7d4'/%3E%3C/svg%3E">
  <link rel="stylesheet" href="../../styles.css">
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
    .seo-api-table th { width: 120px; }
    .seo-pager { margin-top: 40px; padding-top: 20px; border-top: 1px solid var(--border, #1e2d33); display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
    @media (max-width: 860px) { .seo-shell { grid-template-columns: 1fr; } .seo-nav { order: 2; border-top: 1px solid var(--border, #1e2d33); padding-top: 20px; } }
  </style>
</head>
<body>
  <header class="seo-top">
    <div class="seo-top-inner">
      <a class="seo-brand" href="../">PySide6-Fluent-Kit</a>
      <nav class="seo-actions" aria-label="Quick links">
        <a href="../#/about">Overview</a>
        <a href="${esc(interactiveUrl)}">Interactive docs</a>
        <a href="./quick-start.html#download-gallery">Run Gallery</a>
        <a href="${hasZh ? `../../pages/${esc(page.id)}.html` : '../../'}" hreflang="zh-CN" lang="zh-CN">Chinese</a>
        <a href="${esc(RELEASES_URL)}" target="_blank" rel="noopener noreferrer">Releases</a>
        <a href="${esc(PYPI_URL)}" target="_blank" rel="noopener noreferrer">PyPI</a>
        <a href="${esc(REPO_URL)}" target="_blank" rel="noopener noreferrer">GitHub</a>
      </nav>
    </div>
  </header>
  <div class="seo-shell">
    <aside class="seo-nav" aria-label="All documentation pages">
      <ul>
        ${tocLinks}
      </ul>
    </aside>
    <main class="seo-article">
      <p class="seo-muted">${esc(page.category || 'Documentation')}</p>
      <h1>${esc(pageTitle || stripMilestones(page.title))}</h1>
      <p>${inlineMd(page.lead || '')}</p>
      ${bodyParts.join('\n      ')}
      <nav class="seo-pager" aria-label="Page navigation">
        <div>${prev ? `<a href="./${esc(prev.id)}.html">Previous: ${esc(prev.title)}</a>` : ''}</div>
        <div>${next ? `<a href="./${esc(next.id)}.html">Next: ${esc(next.title)}</a>` : ''}</div>
      </nav>
    </main>
  </div>
</body>
</html>
`;
}

function injectEnglishIndexDirectory(enIndexHtml, enPages) {
  const noscriptList = enPages.map(p =>
    `            <li><a href="pages/${esc(p.id)}.html">${esc(stripMilestones(p.title))}</a> (${esc(p.category || 'Documentation')})</li>`
  ).join('\n');
  const noscriptBlock = [
    '<!-- EN-SEO-NOSCRIPT-START -->',
    '      <noscript>',
    '        <div style="max-width:780px;margin:0 auto;padding:24px 16px;line-height:1.7;">',
    '          <h1>PySide6-Fluent-Kit Documentation</h1>',
    `          <p>PySide6-Fluent-Kit is a modern Fluent Design widget library for PySide6 desktop applications, version ${CURRENT_VERSION} (${LASTMOD}), with the Python import package <code>fluentkit</code> and paired window library <code>PySide6-Frameless-Kit</code> (<code>framelesskit</code>). It covers base inputs, navigation, feedback, data workspaces, window materials, Theme Designer, Vispy 2D/3D, DrawingView, ECharts charts, AI chat workspaces and QML Hybrid windows.</p>`,
    `          <p><strong>Install:</strong> <code>pip install PySide6-Fluent-Kit==${CURRENT_VERSION}</code> or full dependencies <code>pip install &quot;PySide6-Fluent-Kit[full]==${CURRENT_VERSION}&quot;</code>.</p>`,
    `          <p><a href="../">Chinese documentation</a> | <a href="${RELEASES_URL}">GitHub Releases</a> | <a href="${PYPI_URL}">PyPI (${CURRENT_VERSION})</a></p>`,
    '          <h2>All documentation pages</h2>',
    '          <ul>',
    noscriptList,
    '          </ul>',
    `          <p><a href="${RELEASES_URL}">GitHub Releases</a> | <a href="${REPO_URL}">GitHub repository</a> | <a href="${PYPI_URL}">PyPI</a> | <a href="../">Chinese documentation</a> | <a href="../llms.txt">llms.txt</a></p>`,
    '        </div>',
    '      </noscript>',
    '      <!-- EN-SEO-NOSCRIPT-END -->'
  ].join('\n');

  const footerItems = enPages.map(p =>
    `          <li><a href="pages/${esc(p.id)}.html">${esc(stripMilestones(p.title))}</a></li>`
  ).join('\n');
  const footerBlock = [
    '<!-- EN-SEO-FOOTER-START -->',
    '      <nav class="seo-site-directory" aria-label="Static documentation pages">',
    '        <div><strong>Documentation</strong> · <a href="../">Chinese docs</a> · <a href="../llms.txt">llms.txt</a></div>',
    '        <ul class="seo-site-directory-list">',
    footerItems,
    '        </ul>',
    '      </nav>',
    '      <!-- EN-SEO-FOOTER-END -->'
  ].join('\n');

  const nsStart = '<!-- EN-SEO-NOSCRIPT-START -->';
  const nsEnd = '<!-- EN-SEO-NOSCRIPT-END -->';
  if (enIndexHtml.includes(nsStart) && enIndexHtml.includes(nsEnd)) {
    enIndexHtml = enIndexHtml.replace(new RegExp(`${nsStart}[\\s\\S]*?${nsEnd}`), noscriptBlock);
  }
  const ftStart = '<!-- EN-SEO-FOOTER-START -->';
  const ftEnd = '<!-- EN-SEO-FOOTER-END -->';
  if (enIndexHtml.includes(ftStart) && enIndexHtml.includes(ftEnd)) {
    enIndexHtml = enIndexHtml.replace(new RegExp(`${ftStart}[\\s\\S]*?${ftEnd}`), footerBlock);
  }
  return enIndexHtml;
}

function renderLegacyRedirectPage(oldId, legacy, targetTitle, lang = 'zh') {
  const isEn = lang === 'en';
  const targetId = legacy.pageId;
  const anchor = legacy.anchor || '';
  const relTarget = `./${targetId}.html${anchor ? `#${anchor}` : ''}`;
  const canonical = isEn ? enPageUrl(targetId) : pageUrl(targetId);
  const title = isEn
    ? `Page moved: ${targetTitle} | PySide6-Fluent-Kit Docs`
    : `页面已迁移：${targetTitle} | PySide6-Fluent-Kit 文档`;
  const description = isEn
    ? `This legacy documentation URL has moved to ${targetTitle}.`
    : `此旧版文档地址已迁移至 ${targetTitle}。`;
  return `<!doctype html>
<html lang="${isEn ? 'en' : 'zh-CN'}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${esc(title)}</title>
  <meta name="description" content="${esc(description)}">
  <meta name="robots" content="noindex, follow">
  <link rel="canonical" href="${esc(canonical)}">
  <script type="application/ld+json">${JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: stripMilestones(targetTitle),
    url: canonical,
    inLanguage: isEn ? 'en' : 'zh-CN',
    isPartOf: { '@type': 'WebSite', name: 'PySide6-Fluent-Kit', url: HOME_URL }
  })}</script>
  <meta http-equiv="refresh" content="0; url=${esc(relTarget)}">
  <script>location.replace(${JSON.stringify(relTarget)});</script>
</head>
<body>
  <p>${isEn ? 'This page has moved to' : '此页面已迁移至'} <a href="${esc(relTarget)}">${esc(targetTitle)}</a>.</p>
</body>
</html>
`;
}

function main() {
  const { guides, ia } = loadDocsData();
  const allPages = [...guides, ...(ia.pages || [])];
  if (!allPages.length) {
    throw new Error('No pages found in data-*.js');
  }
  const enData = loadDocsData('en');
  const enPages = [...enData.guides, ...(enData.ia.pages || [])];
  const zhPageIds = new Set(allPages.map(p => p.id));
  const enPageIds = new Set(enPages.map(p => p.id));
  const zhTitleById = new Map(allPages.map(p => [p.id, stripMilestones(p.title)]));
  const enTitleById = new Map(enPages.map(p => [p.id, stripMilestones(p.title)]));

  fs.mkdirSync(PAGES_DIR, { recursive: true });
  for (const file of fs.readdirSync(PAGES_DIR)) {
    if (file.endsWith('.html')) fs.unlinkSync(path.join(PAGES_DIR, file));
  }

  allPages.forEach((page, idx) => {
    const html = renderStaticPage(page, allPages, idx, enPageIds);
    fs.writeFileSync(path.join(PAGES_DIR, `${page.id}.html`), html, 'utf8');
  });
  for (const [oldId, legacy] of Object.entries(ia.legacyRoutes || {})) {
    if (zhPageIds.has(oldId)) continue;
    const targetTitle = zhTitleById.get(legacy.pageId) || legacy.pageId;
    const html = renderLegacyRedirectPage(oldId, legacy, targetTitle, 'zh');
    fs.writeFileSync(path.join(PAGES_DIR, `${oldId}.html`), html, 'utf8');
  }

  fs.mkdirSync(EN_PAGES_DIR, { recursive: true });
  for (const file of fs.readdirSync(EN_PAGES_DIR)) {
    if (file.endsWith('.html')) fs.unlinkSync(path.join(EN_PAGES_DIR, file));
  }
  enPages.forEach((page, idx) => {
    const html = renderEnglishStaticPage(page, enPages, idx, zhPageIds);
    fs.writeFileSync(path.join(EN_PAGES_DIR, `${page.id}.html`), html, 'utf8');
  });
  for (const [oldId, legacy] of Object.entries(enData.ia.legacyRoutes || {})) {
    if (enPageIds.has(oldId)) continue;
    const targetTitle = enTitleById.get(legacy.pageId) || legacy.pageId;
    const html = renderLegacyRedirectPage(oldId, legacy, targetTitle, 'en');
    fs.writeFileSync(path.join(EN_PAGES_DIR, `${oldId}.html`), html, 'utf8');
  }

  fs.mkdirSync(EN_DIR, { recursive: true });
  const enIndexPath = path.join(EN_DIR, 'index.html');
  let enIndexHtml = fs.readFileSync(enIndexPath, 'utf8');
  enIndexHtml = injectEnglishIndexDirectory(enIndexHtml, enPages);
  fs.writeFileSync(enIndexPath, enIndexHtml, 'utf8');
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
    `- [Documentation (English, static pages)](${EN_URL})`,
    `- [GitHub repository](${REPO_URL})`,
    `- [PyPI package](${PYPI_URL})`,
    `- [Releases](${RELEASES_URL})`,
    `- [Sitemap](${BASE_URL}/sitemap.xml)`,
    `- [Atom feed](${FEED_URL})`,
    '',
    '## Documentation pages',
    '',
    ...allPages.map(p => `- [${stripMilestones(p.title)}](${pageUrl(p.id)}): ${cleanMetaDescription(p.lead || `${stripMilestones(p.title)} - PySide6-Fluent-Kit`)}`),
    '',
    '## English documentation pages',
    '',
    ...enPages.map(p => `- [${stripMilestones(p.title)}](${enPageUrl(p.id)}): ${cleanMetaDescription(p.lead || `${stripMilestones(p.title)} - PySide6-Fluent-Kit`, 155, 'en')}`),
    '',
    '## Legacy route redirects',
    '',
    ...Object.entries(ia.legacyRoutes || {}).map(([oldId, legacy]) => {
      const target = zhTitleById.get(legacy.pageId) || legacy.pageId;
      return `- [${oldId}](${pageUrl(oldId)}) -> [${target}](${pageUrl(legacy.pageId)})`;
    }),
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
  const pageAlternates = (zhId, enId) => [
    { hreflang: 'zh-CN', href: pageUrl(zhId) },
    { hreflang: 'en', href: enPageUrl(enId) },
    { hreflang: 'x-default', href: enPageUrl(enId) }
  ];
  const urls = [
    { loc: HOME_URL, priority: '1.0', alternates: homeAlternates },
    { loc: EN_URL, priority: '0.9', alternates: homeAlternates },
    ...allPages.map(p => ({
      loc: pageUrl(p.id),
      priority: p.id === 'about' || p.id === 'quick-start' || p.id === 'source-install' ? '0.9' : '0.8',
      alternates: enPageIds.has(p.id) ? pageAlternates(p.id, p.id) : undefined
    })),
    ...enPages.map(p => ({
      loc: enPageUrl(p.id),
      priority: p.id === 'about' || p.id === 'quick-start' || p.id === 'source-install' ? '0.9' : '0.8',
      alternates: zhPageIds.has(p.id)
        ? pageAlternates(p.id, p.id)
        : [{ hreflang: 'en', href: enPageUrl(p.id) }]
    })),
    ...Object.keys(ia.legacyRoutes || {}).filter(oldId => !zhPageIds.has(oldId)).map(oldId => ({
      loc: pageUrl(oldId),
      priority: '0.2'
    })),
    ...Object.keys(enData.ia.legacyRoutes || {}).filter(oldId => !enPageIds.has(oldId)).map(oldId => ({
      loc: enPageUrl(oldId),
      priority: '0.2'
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
    `          <li><a href="pages/${esc(p.id)}.html">${esc(stripMilestones(p.title))}</a>（${esc(p.category || '文档')}）</li>`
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
    `          <li><a href="pages/${esc(p.id)}.html">${esc(stripMilestones(p.title))}</a></li>`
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

  console.log(`Generated ${allPages.length} static pages, ${enPages.length} English static pages, sitemap.xml (${urls.length} URLs), robots.txt, llms.txt, feed.xml, IndexNow key file, and updated index.html / en/index.html noscript & visible footer directories.`);
}

main();
