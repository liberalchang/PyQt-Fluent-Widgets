// Build the canonical information-architecture dataset for the docs site.
// Reads the legacy data-*.js sources, normalizes them into
// "Basic Controls (14) + Materials & Theme (1) + Engineering Components (5)"
// with three levels (section -> category -> subcategory -> widget), splits
// merged "A / B / C" entries into independent widget cards and writes
// data-ia.js, data-ia.en.js and widget-screenshot-manifest.json.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SITE_DIR = path.resolve(__dirname, '..');

const ORIGIN_TAG = {
  official: { zh: '官方', en: 'Official' },
  pro: { zh: 'PRO', en: 'PRO' },
  enhanced: { zh: '增强', en: 'Enhanced' },
  custom: { zh: '二开', en: 'Custom' }
};
const FILTERS = ['all', 'official', 'pro', 'enhanced', 'custom'];

function txt(lang, zh, en) {
  return lang === 'en' ? en : zh;
}

function loadLegacy(lang) {
  const sandbox = { window: {} };
  vm.createContext(sandbox);
  const files = lang === 'en'
    ? ['data-guides.en.js', 'data-official.en.js', 'data-custom.en.js', 'data-liber.en.js']
    : ['data-guides.js', 'data-official.js', 'data-custom.js', 'data-liber.js'];
  for (const file of files) {
    const full = path.join(SITE_DIR, file);
    if (!fs.existsSync(full)) continue;
    vm.runInContext(fs.readFileSync(full, 'utf8'), sandbox, { filename: file });
  }
  if (lang === 'en') {
    return {
      guides: sandbox.window.DOCS_GUIDES_EN || [],
      official: sandbox.window.DOCS_OFFICIAL_EN || [],
      custom: sandbox.window.DOCS_CUSTOM_EN || [],
      liber: sandbox.window.DOCS_LIBER_EN || []
    };
  }
  return {
    guides: sandbox.window.DOCS_GUIDES || [],
    official: sandbox.window.DOCS_OFFICIAL || [],
    custom: sandbox.window.DOCS_CUSTOM || [],
    liber: sandbox.window.DOCS_LIBER || []
  };
}

function cleanM(value) {
  if (typeof value !== 'string') return value;
  return value
    .replace(/\bM\d{1,2}(?:\s*[–—\-/]\s*M?\d{1,2})?\b/g, '')
    .replace(/[（(]\s*[)）]/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/^[\s,，、;；:：/\-]+/, '')
    .replace(/[\s,，、;；:：/\-]+$/, '')
    .trim();
}

function deepCleanM(value) {
  if (typeof value === 'string') return cleanM(value);
  if (Array.isArray(value)) return value.map(deepCleanM);
  if (value && typeof value === 'object') {
    const out = {};
    for (const [k, v] of Object.entries(value)) out[k] = deepCleanM(v);
    return out;
  }
  return value;
}

function slugify(str) {
  return String(str || '')
    .replace(/\*/g, '')
    .replace(/([a-z0-9])([A-Z])/g, '$1-$2')
    .replace(/[^A-Za-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .toLowerCase() || 'widget';
}

function toFactory(name) {
  return String(name || '')
    .replace(/\*/g, '')
    .replace(/([a-z0-9])([A-Z])/g, '$1_$2')
    .replace(/[^A-Za-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .toLowerCase() || 'widget';
}

const IA_TREE = [
  {
    id: 'basic',
    title: '基础控件',
    titleEn: 'Basic Controls',
    categories: [
      {
        id: 'input',
        pageId: 'basic-input',
        title: '输入',
        titleEn: 'Input',
        lead: '按钮、选择、下拉、文本输入、数值与滑动、日期与时间、颜色选择、路径与快捷键等输入控件。',
        leadEn: 'Input controls: buttons, selection, combo boxes, text input, numeric and sliders, date and time, color pickers, and paths and shortcuts.',
        subs: [
          { id: 'input-buttons', title: '按钮', titleEn: 'Buttons' },
          { id: 'input-selection', title: '选择', titleEn: 'Selection' },
          { id: 'input-combobox', title: '下拉', titleEn: 'Combo Boxes' },
          { id: 'input-text', title: '文本输入', titleEn: 'Text Input' },
          { id: 'input-numeric', title: '数值与滑动', titleEn: 'Numeric & Sliders' },
          { id: 'input-datetime', title: '日期与时间', titleEn: 'Date & Time' },
          { id: 'input-color', title: '颜色选择', titleEn: 'Color Pickers' },
          { id: 'input-path-shortcut', title: '路径与快捷键', titleEn: 'Paths & Shortcuts' }
        ]
      },
      {
        id: 'layout',
        pageId: 'basic-layout',
        title: '布局',
        titleEn: 'Layout',
        lead: '布局容器、分栏与主从、停靠面板、响应式与工作区布局与滚动容器。',
        leadEn: 'Layout containers, splitters and master-detail views, dock panels, responsive and workspace layouts, and scrolling containers.',
        subs: [
          { id: 'layout-containers', title: '布局容器', titleEn: 'Layout Containers' },
          { id: 'layout-split-master', title: '分栏与主从', titleEn: 'Split & Master-Detail' },
          { id: 'layout-dock', title: '停靠面板', titleEn: 'Dock Panels' },
          { id: 'layout-responsive', title: '响应式与工作区布局', titleEn: 'Responsive & Workspace Layout' },
          { id: 'layout-scroll', title: '滚动', titleEn: 'Scrolling' }
        ]
      },
      {
        id: 'cards',
        pageId: 'basic-cards',
        title: '卡片与设置',
        titleEn: 'Cards & Settings',
        lead: '卡片容器、设置卡片与颜色设置卡片。',
        leadEn: 'Card containers, setting cards, and color setting cards.',
        subs: [
          { id: 'cards-cards', title: '卡片', titleEn: 'Cards' },
          { id: 'cards-setting', title: '设置卡片', titleEn: 'Setting Cards' },
          { id: 'cards-color-setting', title: '颜色设置卡片', titleEn: 'Color Setting Cards' }
        ]
      },
      {
        id: 'data',
        pageId: 'basic-data',
        title: '数据与表单',
        titleEn: 'Data & Forms',
        lead: '列表与树、表格、数据网格与虚拟化、属性与表单、过滤与属性绑定、远程选择、异步表单向导、分页与翻页。',
        leadEn: 'Lists and trees, tables, data grids and virtualization, properties and forms, filtering and property binding, remote selectors, the async form wizard, and pagination.',
        subs: [
          { id: 'data-list-tree', title: '列表与树', titleEn: 'Lists & Trees' },
          { id: 'data-table', title: '表格', titleEn: 'Tables' },
          { id: 'data-grid-virtual', title: '数据网格与虚拟化', titleEn: 'Data Grid & Virtualization' },
          { id: 'data-models', title: '数据模型与虚拟化', titleEn: 'Data Models & Virtualization' },
          { id: 'data-property-form', title: '属性与表单', titleEn: 'Properties & Forms' },
          { id: 'data-filter-binding', title: '过滤与属性绑定', titleEn: 'Filtering & Property Binding' },
          { id: 'data-remote-select', title: '远程选择', titleEn: 'Remote Selectors' },
          { id: 'data-async-wizard', title: '异步表单向导', titleEn: 'Async Form Wizard' },
          { id: 'data-pager', title: '分页与翻页', titleEn: 'Pagination' }
        ]
      },
      {
        id: 'navigation',
        pageId: 'basic-navigation',
        title: '导航',
        titleEn: 'Navigation',
        lead: '侧栏导航、顶部与分段导航、标签页与翻页、轻量筛选。',
        leadEn: 'Sidebar navigation, top and segmented navigation, tabs and paging, and lite filters.',
        subs: [
          { id: 'nav-sidebar', title: '侧栏导航', titleEn: 'Sidebar Navigation' },
          { id: 'nav-top-segment', title: '顶部与分段导航', titleEn: 'Top & Segmented Navigation' },
          { id: 'nav-tabs-pager', title: '标签页与翻页', titleEn: 'Tabs & Paging' },
          { id: 'nav-lite-filter', title: '轻量筛选', titleEn: 'Lite Filters' }
        ]
      },
      {
        id: 'menu',
        pageId: 'basic-menu',
        title: '菜单与命令',
        titleEn: 'Menus & Commands',
        lead: '菜单、命令栏与工具面板。',
        leadEn: 'Menus, command bars, and tool panels.',
        subs: [
          { id: 'menu-menu', title: '菜单', titleEn: 'Menus' },
          { id: 'menu-command-bar', title: '命令栏', titleEn: 'Command Bars' },
          { id: 'menu-tool-panel', title: '工具面板', titleEn: 'Tool Panels' }
        ]
      },
      {
        id: 'windows',
        pageId: 'basic-windows',
        title: '窗口',
        titleEn: 'Windows',
        lead: 'Fluent 窗口家族、顶部导航窗口、抽屉窗口、混合窗口与辅助窗口。',
        leadEn: 'Fluent window family, top navigation windows, drawer windows, hybrid windows, and auxiliary windows.',
        subs: [
          { id: 'windows-fluent', title: 'Fluent 窗口家族', titleEn: 'Fluent Window Family' },
          { id: 'windows-top-nav', title: '顶部导航窗口', titleEn: 'Top Navigation Window' },
          { id: 'windows-drawer', title: '抽屉窗口', titleEn: 'Drawer Window' },
          { id: 'windows-hybrid', title: '混合窗口', titleEn: 'Hybrid Window' },
          { id: 'windows-aux', title: '辅助窗口', titleEn: 'Auxiliary Windows' }
        ]
      },
      {
        id: 'feedback',
        pageId: 'basic-feedback',
        title: '反馈与弹窗',
        titleEn: 'Feedback & Dialogs',
        lead: '提示与通知、状态与骨架屏、状态标签、进度与仪表、任务与日志、对话框、浮出与提示。',
        leadEn: 'Info bars and notifications, states and skeletons, status badges, progress and gauges, tasks and logs, dialogs, and flyouts and tooltips.',
        subs: [
          { id: 'feedback-info', title: '提示与通知', titleEn: 'Info & Notifications' },
          { id: 'feedback-state', title: '状态与骨架屏', titleEn: 'States & Skeletons' },
          { id: 'feedback-status', title: '状态标签', titleEn: 'Status Badges' },
          { id: 'feedback-progress', title: '进度与仪表', titleEn: 'Progress & Gauges' },
          { id: 'feedback-tasks', title: '任务与日志', titleEn: 'Tasks & Logs' },
          { id: 'feedback-dialog', title: '对话框', titleEn: 'Dialogs' },
          { id: 'feedback-flyout', title: '浮出与提示', titleEn: 'Flyouts & Tooltips' }
        ]
      },
      {
        id: 'icons',
        pageId: 'basic-icons',
        title: '图标',
        titleEn: 'Icons',
        lead: '图标库与图标浏览指南。',
        leadEn: 'Icon libraries and icon browser/guide.',
        subs: [
          { id: 'icons-library', title: '图标库', titleEn: 'Icon Libraries' },
          { id: 'icons-browser', title: '图标浏览与指南', titleEn: 'Icon Browser & Guide' }
        ]
      },
      {
        id: 'appearance',
        pageId: 'basic-appearance',
        title: '外观与标签',
        titleEn: 'Appearance & Labels',
        lead: '文本标签、图标、头像与图片控件。',
        leadEn: 'Text labels, icons, avatars, and image widgets.',
        subs: [
          { id: 'appearance-text', title: '文本标签', titleEn: 'Text Labels' },
          { id: 'appearance-icon', title: '图标、头像、图片', titleEn: 'Icons, Avatars & Images' }
        ]
      },
      {
        id: 'multimedia',
        pageId: 'basic-multimedia',
        title: '多媒体',
        titleEn: 'Multimedia',
        lead: '播放器、图片工具、音频与文件拖放、轮播与时间线及其他媒体控件。',
        leadEn: 'Media players, image tools, audio and file drop, carousels and timelines, and other media widgets.',
        subs: [
          { id: 'multimedia-player', title: '播放器', titleEn: 'Media Players' },
          { id: 'multimedia-image-tools', title: '图片工具', titleEn: 'Image Tools' },
          { id: 'multimedia-audio-drop', title: '音频与文件拖放', titleEn: 'Audio & File Drop' },
          { id: 'multimedia-carousel-timeline', title: '轮播与时间线', titleEn: 'Carousels & Timelines' },
          { id: 'multimedia-other', title: '其他', titleEn: 'Other' }
        ]
      },
      {
        id: 'charts',
        pageId: 'basic-charts',
        title: '图表',
        titleEn: 'Charts',
        lead: 'ECharts 图表控件与折线、面积、柱状、饼图、环形、散点、雷达、仪表、K 线、树图、地图与三维图表预设。',
        leadEn: 'ECharts chart widgets and line, area, bar, pie, donut, scatter, radar, gauge, candlestick, treemap, map, and 3D chart presets.',
        subs: [
          { id: 'charts-widgets', title: '图表控件', titleEn: 'Chart Widgets' },
          { id: 'charts-line-area', title: '折线图与面积图', titleEn: 'Line & Area Charts' },
          { id: 'charts-bar', title: '柱状图', titleEn: 'Bar Charts' },
          { id: 'charts-part', title: '饼图与环形图', titleEn: 'Pie & Donut Charts' },
          { id: 'charts-stat', title: '散点、雷达与仪表', titleEn: 'Scatter, Radar & Gauge Charts' },
          { id: 'charts-advanced', title: 'K 线、树图、地图与三维', titleEn: 'Candlestick, Treemap, Map & 3D Charts' }
        ]
      },
      {
        id: 'drawing',
        pageId: 'basic-drawing',
        title: '绘图与三维',
        titleEn: 'Drawing & 3D',
        lead: '2D/3D 画布、三维格式读取（图片、PCD、PLY、STL、GLB）与场景面板和辅助工具。',
        leadEn: '2D/3D canvases, 3D asset readers (image, PCD, PLY, STL, GLB), scene panels, and view helpers.',
        subs: [
          { id: 'drawing-canvas', title: '2D/3D 画布', titleEn: '2D/3D Canvases' },
          { id: 'drawing-assets', title: '三维格式读取', titleEn: '3D Asset Readers' },
          { id: 'drawing-scene-panel', title: '场景面板与辅助', titleEn: 'Scene Panels & Helpers' }
        ]
      },
      {
        id: 'ai',
        pageId: 'basic-ai',
        title: '对话与 AI',
        titleEn: 'Conversation & AI',
        lead: '原生对话与 Web 流式对话、助手面板、AI 卡片、附件引用与内容解析。',
        leadEn: 'Native and Web streaming conversations, the assistant panel, AI cards, attachments and citations, and content parsing.',
        subs: [
          { id: 'ai-native-chat', title: '原生对话', titleEn: 'Native Conversation' },
          { id: 'ai-web-chat', title: 'Web 对话', titleEn: 'Web Conversation' },
          { id: 'ai-assistant', title: '助手面板', titleEn: 'Assistant Panel' },
          { id: 'ai-cards', title: 'AI 卡片', titleEn: 'AI Cards' },
          { id: 'ai-attachments', title: '附件与引用', titleEn: 'Attachments & Citations' },
          { id: 'ai-parsing', title: '内容解析', titleEn: 'Content Parsing' }
        ]
      }
    ]
  },
  {
    id: 'material',
    title: '材质与主题',
    titleEn: 'Materials & Theme',
    categories: [
      {
        id: 'material',
        pageId: 'materials',
        title: '材质与主题',
        titleEn: 'Materials & Theme',
        lead: '窗口材质、Acrylic 材质适配控件、主题与样式。',
        leadEn: 'Window materials, acrylic material-adapted controls, and themes and styling.',
        subs: [
          { id: 'material-window', title: '窗口材质', titleEn: 'Window Materials' },
          { id: 'material-adapted', title: '材质适配控件', titleEn: 'Material-Adapted Controls' },
          { id: 'material-theme', title: '主题与样式', titleEn: 'Theme & Styling' }
        ]
      }
    ]
  },
  {
    id: 'engineering',
    title: '工程化组件',
    titleEn: 'Engineering Components',
    categories: [
      {
        id: 'eng-data',
        pageId: 'engineering-data',
        title: '数据工作区与业务组合',
        titleEn: 'Data Workspace & Business Composition',
        lead: '异步请求治理与业务组合页。',
        leadEn: 'Async request governance and business composition pages.',
        subs: [
          { id: 'eng-data-a5-request', title: '异步请求治理', titleEn: 'Async Request Governance' },
          { id: 'eng-data-a6-workflow', title: '业务组合页', titleEn: 'Business Composition Pages' }
        ]
      },
      {
        id: 'eng-workspace',
        pageId: 'engineering-workspace',
        title: '工作区与停靠外壳',
        titleEn: 'Workspace & Docking Shell',
        lead: '工作区管理、停靠与自动隐藏、撤销重做与工作区辅助。',
        leadEn: 'Workspace management, docking and auto-hide, undo and redo, and workspace helpers.',
        subs: [
          { id: 'eng-workspace-b1-doc-tabs', title: '文档记录与关闭决策', titleEn: 'Document Records & Close Decisions' },
          { id: 'eng-workspace-b2-workspace', title: '工作区管理', titleEn: 'Workspace Management' },
          { id: 'eng-workspace-b3-dock', title: '停靠与自动隐藏', titleEn: 'Docking & Auto-Hide' },
          { id: 'eng-workspace-b4-undo', title: '撤销重做', titleEn: 'Undo & Redo' },
          { id: 'eng-workspace-b5-task', title: '工作区辅助', titleEn: 'Workspace Helpers' }
        ]
      },
      {
        id: 'eng-drawing',
        pageId: 'engineering-drawing',
        title: '绘图与三维工作台',
        titleEn: 'Drawing & 3D Workbench',
        lead: 'DrawingView 工作台、三维文件查看器、场景流式视图、数据模型与扩展协议。',
        leadEn: 'DrawingView workbench, 3D file viewer, streaming scene view, and data models and extension protocols.',
        subs: [
          { id: 'eng-drawing-c2-workbench', title: '工作台', titleEn: 'Workbench' },
          { id: 'eng-drawing-c3-scene', title: '三维场景', titleEn: '3D Scenes' },
          { id: 'eng-drawing-c5-model-protocol', title: '数据模型与扩展协议', titleEn: 'Data Models & Extension Protocols' }
        ]
      },
      {
        id: 'eng-ai',
        pageId: 'engineering-ai',
        title: 'AI 协作工作台',
        titleEn: 'AI Collaboration Workbench',
        lead: '多会话工作区与宿主适配。',
        leadEn: 'Multi-session workspace and host adapters.',
        subs: [
          { id: 'eng-ai-d4-multi-session', title: '多会话工作区', titleEn: 'Multi-Session Workspace' },
          { id: 'eng-ai-d5-adapters', title: '宿主适配', titleEn: 'Host Adapters' }
        ]
      },
      {
        id: 'eng-charts',
        pageId: 'engineering-charts',
        title: '图表管理',
        titleEn: 'Chart Management',
        lead: 'ECharts 图表实例的统一生命周期管理。',
        leadEn: 'Unified lifecycle management for ECharts chart instances.',
        subs: [
          { id: 'eng-charts-manager', title: '图表管理', titleEn: 'Chart Management' }
        ]
      }
    ]
  }
];

const GUIDE_ORDER = [
  'about', 'quick-start', 'source-install', 'theme', 'config', 'i18n',
  'designer', 'icon', 'changelog', 'differences', 'faq'
];

const PAGE_DEFAULTS = {
  buttons: 'input-buttons',
  selection: 'input-selection',
  combos: 'input-combobox',
  sliders: 'input-numeric',
  'text-inputs': 'input-text',
  'labels-icons': 'appearance-icon',
  'cards-layout': 'layout-containers',
  windows: 'windows-fluent',
  'navigation-widgets': 'nav-sidebar',
  feedback: 'feedback-info',
  'flyout-menu': 'feedback-flyout',
  progress: 'feedback-progress',
  'data-views': 'data-table',
  'tabs-scroll': 'nav-tabs-pager',
  'date-time': 'input-datetime',
  dialogs: 'feedback-dialog',
  settings: 'cards-setting',
  'material-media': 'material-adapted',
  'common-utils': 'material-theme',
  'top-navigation': 'windows-top-nav',
  'drawer-window': 'windows-drawer',
  'hybrid-window': 'windows-hybrid',
  splitter: 'layout-split-master',
  'menu-bar': 'menu-menu',
  'command-bar': 'menu-command-bar',
  'tool-panel': 'menu-tool-panel',
  'color-pickers': 'input-color',
  vispy: 'drawing-canvas',
  echarts: 'charts-widgets',
  'chat-streaming': 'ai-web-chat',
  'chat-native': 'ai-native-chat',
  'extra-icons': 'icons-library',
  'data-workspace': 'data-remote-select',
  'workspace-tools': 'eng-workspace-b1-doc-tabs',
  'ai-conversations': 'eng-ai-d4-multi-session',
  'liber-input': 'input-numeric',
  'liber-data': 'basic-data',
  'liber-navigation': 'skip',
  'liber-command': 'skip',
  'liber-windows': 'skip',
  'liber-layout': 'layout-containers',
  'liber-feedback': 'feedback-state',
  'liber-icons': 'icons-library',
  'liber-drawing': 'drawing-canvas',
  'liber-charts': 'skip',
  'liber-ai': 'ai-assistant'
};

const OVERRIDES = {
  // labels & icons
  'labels-icons/Labels': 'appearance-text',
  'labels-icons/IconWidget': 'appearance-icon',
  'labels-icons/PixmapLabel': 'appearance-icon',
  // cards & layout
  'cards-layout/CardWidget': 'cards-cards',
  'cards-layout/CardSeparator': 'layout-containers',
  'cards-layout/VBoxLayout': 'layout-containers',
  'cards-layout/WaterfallLayout': 'layout-containers',
  'cards-layout/AccentCardWidget': 'cards-cards',
  'cards-layout/DashboardCardWidget': 'cards-cards',
  'cards-layout/ContentDashboardCardWidget': 'cards-cards',
  // windows
  'windows/GuideWindow': 'windows-aux',
  // navigation
  'navigation-widgets/Pivot': 'nav-top-segment',
  'navigation-widgets/BreadcrumbBar': 'nav-top-segment',
  'navigation-widgets/BreadcrumbWidget': 'nav-top-segment',
  'navigation-widgets/BreadcrumbItem': 'nav-top-segment',
  'navigation-widgets/PivotItem': 'nav-top-segment',
  'navigation-widgets/SegmentedItem': 'nav-top-segment',
  'navigation-widgets/SegmentedToolItem': 'nav-top-segment',
  'navigation-widgets/ExclusiveLiteFilter': 'nav-lite-filter',
  'navigation-widgets/MultiSelectionLiteFilter': 'nav-lite-filter',
  'navigation-widgets/OutlinedExclusiveLiteFilter': 'nav-lite-filter',
  'navigation-widgets/OutlinedMultiSelectionLiteFilter': 'nav-lite-filter',
  // feedback
  'feedback/NoInternetStatusWidget': 'feedback-state',
  'feedback/ArticleSkeleton': 'feedback-state',
  'feedback/CirclePersonaSkeleton': 'feedback-state',
  'feedback/SquarePersonaSkeleton': 'feedback-state',
  'feedback/StarWidget': 'feedback-progress',
  'feedback/SingleScoreWidget': 'feedback-progress',
  'feedback/MultiScoreWidget': 'feedback-progress',
  // flyout / menu
  'flyout-menu/ToolTipFilter': 'feedback-flyout',
  'flyout-menu/ToolTip': 'feedback-flyout',
  'flyout-menu/RoundMenu': 'menu-menu',
  'flyout-menu/CompleterMenu': 'menu-menu',
  'flyout-menu/TextEditMenu': 'menu-menu',
  'flyout-menu/FlyoutMenuHelpers': 'feedback-flyout',
  // data views
  'data-views/ListAndTree': 'data-list-tree',
  'data-views/TableWidget': 'data-table',
  'data-views/SortableTableWidget': 'data-table',
  'data-views/RoundListWidget': 'data-list-tree',
  'data-views/RoundListView': 'data-list-tree',
  'data-views/TransparentRoundListWidget': 'data-list-tree',
  'data-views/TransparentRoundListView': 'data-list-tree',
  'data-views/CategoryCardListWidget': 'data-list-tree',
  'data-views/CategoryCardListView': 'data-list-tree',
  'data-views/RoundTableWidget': 'data-table',
  'data-views/RoundTableView': 'data-table',
  'data-views/LineTableWidget': 'data-table',
  'data-views/LineTableView': 'data-table',
  'data-views/GridTableWidget': 'data-table',
  'data-views/GridTableView': 'data-table',
  'data-views/ViewDelegates': { sub: 'data-list-tree', componentSub: { TableItemDelegate: 'data-table' } },
  // tabs & scroll
  'tabs-scroll/TabBar': 'nav-tabs-pager',
  'tabs-scroll/SmoothScrollArea': 'layout-scroll',
  'tabs-scroll/SmoothScroll': 'layout-scroll',
  'tabs-scroll/SmoothScrollDelegate': 'layout-scroll',
  'tabs-scroll/FlipAndPager': 'nav-tabs-pager',
  'tabs-scroll/FlipImageDelegate': 'nav-tabs-pager',
  'tabs-scroll/ScrollBar': 'layout-scroll',
  'tabs-scroll/SmoothScrollBar': 'layout-scroll',
  'tabs-scroll/ScrollDisplayModes': { sub: 'layout-scroll', componentSub: { PipsScrollButtonDisplayMode: 'nav-tabs-pager' } },
  'tabs-scroll/RoundTabBar': 'nav-tabs-pager',
  'tabs-scroll/RoundTabWidget': 'nav-tabs-pager',
  'tabs-scroll/Pager': 'data-pager',
  'tabs-scroll/HorizontalCarousel': 'multimedia-carousel-timeline',
  'tabs-scroll/VerticalCarousel': 'multimedia-carousel-timeline',
  'tabs-scroll/SqueezeCarousel': 'multimedia-carousel-timeline',
  'tabs-scroll/TimeLineWidget': 'multimedia-carousel-timeline',
  'tabs-scroll/TimeLineCard': 'multimedia-carousel-timeline',
  'tabs-scroll/ToolBox': 'multimedia-other',
  // dialogs
  'dialogs/ShortcutPicker': 'input-path-shortcut',
  // settings
  'settings/AcrylicComboBoxSettingCard': 'material-adapted',
  'settings/MultiSelectionComboBoxSettingCard': 'cards-setting',
  'settings/ShortcutSettingCard': 'cards-setting',
  'settings/ColorPaletteSettingCard': 'cards-color-setting',
  'settings/CustomColorPaletteSettingCard': 'cards-color-setting',
  'settings/ColorPickerSettingCard': 'cards-color-setting',
  'settings/CustomColorPickerSettingCard': 'cards-color-setting',
  'settings/ColorPickerButton': 'input-color',
  // material & media
  'material-media/Acrylic': 'material-adapted',
  'material-media/AcrylicBrush': 'material-adapted',
  'material-media/AcrylicWidget': 'material-adapted',
  'material-media/Multimedia': 'multimedia-player',
  'material-media/AcrylicCheckableMenu': 'material-adapted',
  'material-media/AcrylicSystemTrayMenu': 'material-adapted',
  'material-media/AcrylicCheckableSystemTrayMenu': 'material-adapted',
  'material-media/AcrylicCompleterMenu': 'material-adapted',
  'material-media/AcrylicLineEditMenu': 'material-adapted',
  'material-media/MediaPlayerBase': 'multimedia-player',
  'material-media/MediaPlayBarBase': 'multimedia-player',
  'material-media/MediaPlayBarButton': 'multimedia-player',
  'material-media/VolumeView': 'multimedia-player',
  'material-media/GraphicsVideoItem': 'multimedia-player',
  'material-media/AcrylicFlyoutView': 'material-adapted',
  'material-media/AvatarPicker': 'multimedia-image-tools',
  'material-media/ImageCropper': 'multimedia-image-tools',
  'material-media/ImageComparisonSlider': 'multimedia-image-tools',
  'material-media/ImageMagnifierWidget': 'multimedia-image-tools',
  'material-media/TextWatermarkWidget': 'multimedia-image-tools',
  'material-media/ImageWatermarkWidget': 'multimedia-image-tools',
  'material-media/AudiowaveformWidget': 'multimedia-audio-drop',
  'material-media/DropSingleFileWidget': 'multimedia-audio-drop',
  'material-media/DropMultiFilesWidget': 'multimedia-audio-drop',
  'material-media/DropSingleFolderWidget': 'multimedia-audio-drop',
  'material-media/DropMultiFoldersWidget': 'multimedia-audio-drop',
  // common utils / material
  'common-utils/ThemeAndConfig': 'material-theme',
  'common-utils/WindowMaterialAPIs': 'material-window',
  'common-utils/DesignTokensAndStyleHelpers': 'material-theme',
  // top navigation
  'top-navigation/TopNavigationFluentWindow': 'windows-top-nav',
  'top-navigation/TopNavigationBar': 'nav-top-segment',
  // vispy / drawing
  'vispy/VispyWidget2D': 'drawing-canvas',
  'vispy/VispyWidget3D': 'drawing-canvas',
  'vispy/InteractiveDrawingWidget': 'drawing-canvas',
  'vispy/DrawingViewWorkbench': 'eng-drawing-c2-workbench',
  'vispy/DrawingViewWorkbenchBlank': 'eng-drawing-c2-workbench',
  'vispy/VispyCoreModels': 'eng-drawing-c5-model-protocol',
  'vispy/DrawingWorkbenchAPI': 'eng-drawing-c5-model-protocol',
  'vispy/VispyM15Extensions': 'eng-drawing-c5-model-protocol',
  // echarts / chat
  'echarts/EChartsWidget': 'charts-widgets',
  'echarts/ChartManager': 'eng-charts-manager',
  'chat-streaming/StreamingChatView': 'ai-web-chat',
  'chat-native/ChatConversationView': 'ai-native-chat',
  'chat-native/ChatMessageWidget': 'ai-native-chat',
  'extra-icons/AntDesignIcon': 'skip',
  // data workspace
  'data-workspace/RemoteSearchSelector': 'data-remote-select',
  'data-workspace/AsyncFormWizard': 'data-async-wizard',
  'data-workspace/FluentTreeGrid': { sub: 'data-table', componentSub: { FluentTreeGrid: 'data-grid-virtual', LazyTreeGridModel: 'data-models', GroupedDataModel: 'data-models' } },
  'data-workspace/VirtualListView': { sub: 'data-grid-virtual', componentSub: { PagedDataGridModel: 'data-models', PagedDataSourceController: 'data-models' } },
  'data-workspace/FilterBuilder': 'data-filter-binding',
  'data-workspace/PropertyInspector': 'data-filter-binding',
  'data-workspace/RequestEpochGuard': 'eng-data-a5-request',
  'data-workspace/AppWorkflows': 'eng-data-a6-workflow',
  // workspace tools
  'workspace-tools/DocumentTabView': { sub: 'eng-workspace-b1-doc-tabs', componentSub: { DocumentTabView: 'nav-tabs-pager' } },
  'workspace-tools/WorkspaceManager': 'eng-workspace-b2-workspace',
  'workspace-tools/ResponsiveWorkspace': 'layout-responsive',
  'workspace-tools/AutoHideDockManager': { sub: 'eng-workspace-b3-dock', componentSub: { FluentDockHost: 'layout-responsive' } },
  'workspace-tools/UndoRedoManager': 'eng-workspace-b4-undo',
  'workspace-tools/TaskCenter': 'feedback-tasks',
  'workspace-tools/WorkspaceUtils': 'eng-workspace-b5-task',
  // ai conversations
  'ai-conversations/ConversationWorkspace': 'eng-ai-d4-multi-session',
  'ai-conversations/VirtualMessageList': 'eng-ai-d4-multi-session',
  'ai-conversations/ExtendedToolCallCard': 'ai-cards',
  'ai-conversations/SuggestionCardGroup': { sub: 'ai-cards', componentSub: { 'Diff 解析模型': 'ai-parsing', 'Diff Parsing Models': 'ai-parsing' } },
  'ai-conversations/AttachmentChip': 'ai-attachments',
  'ai-conversations/ConversationCoordinator': 'eng-ai-d4-multi-session',
  'ai-conversations/ConversationAdapters': 'eng-ai-d5-adapters',
  'ai-conversations/StreamingMarkdownParser': 'ai-parsing',
  // liber input
  'liber-input/number-box': 'input-numeric',
  'liber-input/unit-spin-box': 'input-numeric',
  'liber-input/path-picker': 'input-path-shortcut',
  'liber-input/chat-input': 'input-text',
  'liber-input/enhanced-inputs': 'skip',
  'liber-input/color-pickers': 'skip',
  // liber data
  'liber-data/file-manager-page': 'eng-data-a6-workflow',
  'liber-data/sortable-table': 'skip',
  'liber-data/fluent-data-grid': 'data-table',
  'liber-data/property-grid': 'data-property-form',
  'liber-data/fluent-form': 'data-property-form',
  // liber command
  'liber-command/command-bar': 'skip',
  'liber-command/command-palette': 'menu-command-bar',
  'liber-command/command-bar-variants': 'skip',
  'liber-command/tool-panel': 'skip',
  // liber layout
  'liber-layout/adaptive-layout': 'layout-containers',
  'liber-layout/list-details-view': 'layout-split-master',
  'liber-layout/fluent-dock-widget': 'layout-dock',
  'liber-layout/fluent-splitter': 'skip',
  // liber feedback
  'liber-feedback/state-feedback': 'feedback-state',
  'liber-feedback/status-indicators': 'feedback-status',
  // liber icons
  'liber-icons/extra-icons': 'icons-library',
  // liber drawing
  'liber-drawing/scene-viewer-page': 'eng-drawing-c3-scene',
  'liber-drawing/scene-property-panel': 'drawing-scene-panel',
  'liber-drawing/scene-overlays-measure': 'drawing-scene-panel',
  'liber-drawing/vispy-2d-3d-drawing': 'skip',
  // liber charts
  'liber-charts/echarts-chart': 'skip',
  // liber ai
  'liber-ai/assistant-panel': 'ai-assistant',
  'liber-ai/ai-cards-diff': 'ai-cards',
  'liber-ai/chat-streaming-web': 'skip',
  'liber-ai/chat-native': 'skip'
};

const SPECIAL_COMPONENTS = {
  'sliders/SpinBox': [
    { zh: 'SpinBox', en: 'SpinBox' },
    { zh: 'DoubleSpinBox', en: 'DoubleSpinBox' },
    { zh: 'CompactSpinBox', en: 'CompactSpinBox' },
    { zh: 'CompactDoubleSpinBox', en: 'CompactDoubleSpinBox' }
  ],
  'settings/SettingCardGroup': [
    { zh: 'SettingCardGroup', en: 'SettingCardGroup' },
    { zh: 'SettingCard', en: 'SettingCard' },
    { zh: 'SwitchSettingCard', en: 'SwitchSettingCard' },
    { zh: 'ComboBoxSettingCard', en: 'ComboBoxSettingCard' },
    { zh: 'RangeSettingCard', en: 'RangeSettingCard' },
    { zh: 'ColorSettingCard', en: 'ColorSettingCard' },
    { zh: 'PushSettingCard', en: 'PushSettingCard' },
    { zh: 'OptionsSettingCard', en: 'OptionsSettingCard' }
  ],
  'tool-panel/VerticalToolPanelView': [
    { zh: 'VerticalToolPanelView', en: 'VerticalToolPanelView' },
    { zh: 'HorizontalToolPanelView', en: 'HorizontalToolPanelView' },
    { zh: 'ScrollableToolPanelView', en: 'ScrollableToolPanelView' },
    { zh: 'ResponsiveToolPanelView', en: 'ResponsiveToolPanelView' }
  ],
  'vispy/VispyM15Extensions': [
    { zh: 'StreamingSceneView', en: 'StreamingSceneView' },
    { zh: 'SurfacePicker', en: 'SurfacePicker' },
    { zh: 'SceneProject', en: 'SceneProject' },
    { zh: 'io_ext', en: 'io_ext' }
  ],
  'liber-drawing/scene-overlays-measure': [
    { zh: 'LayerPanel', en: 'LayerPanel' },
    { zh: 'AxisIndicator', en: 'AxisIndicator' },
    { zh: 'ViewCube', en: 'ViewCube' },
    { zh: 'ScaleBar', en: 'ScaleBar' },
    { zh: 'MeasureTool', en: 'MeasureTool' }
  ],
  'data-workspace/AppWorkflows': [
    { zh: '完整业务工作流示例', en: 'End-to-End Business Workflow Examples', id: 'AppWorkflows' }
  ],
  'data-workspace/FilterBuilder': [
    { zh: 'FilterBuilder', en: 'FilterBuilder' }
  ],
  'echarts/ChartManager': [
    { zh: 'ChartManager', en: 'ChartManager' }
  ],
  'ai-conversations/StreamingMarkdownParser': [
    { zh: 'StreamingMarkdownParser', en: 'StreamingMarkdownParser' }
  ],
  'hybrid-window/HybridSplashScreen': [
    { zh: 'HybridSplashScreen', en: 'HybridSplashScreen', aliases: ['QmlSplashScreen'] }
  ]
};

const COMPONENT_ID_OVERRIDES = {
  'FlyoutAnimation*': 'FlyoutAnimation',
  'Menu*Delegate': 'MenuDelegate'
};

const SKIP_COMPONENTS = new Set(['Separator']);

const ENHANCED_OVERRIDES = new Set([
  'MultiSelectionComboBox',
  'MultiSelectionTreeComboBox',
  'MultiSelectionComboBoxSettingCard',
  'ShortcutSettingCard'
]);

const EXTRA_WIDGETS = {
  'input-datetime': [
    { name: 'DateEdit', en: 'DateEdit', origin: 'official', summary: '带日历弹层的日期编辑框，支持键盘输入与格式化显示。', summaryEn: 'Date edit field with a calendar flyout, keyboard input, and formatted display.' },
    { name: 'TimeEdit', en: 'TimeEdit', origin: 'official', summary: '带时间滚轮弹层的时间编辑框。', summaryEn: 'Time edit field with a time spinner flyout.' },
    { name: 'DateTimeEdit', en: 'DateTimeEdit', origin: 'official', summary: '同时编辑日期与时间的组合编辑框。', summaryEn: 'Combined date and time edit field.' }
  ],
  'layout-containers': [
    { name: 'AdaptivePanel', en: 'AdaptivePanel', origin: 'official', summary: '根据可用宽度自适应排列子项的容器面板。', summaryEn: 'Container panel that adapts item layout to available width.' }
  ],
  'nav-top-segment': [
    { name: 'SegmentedToggleToolWidget', en: 'SegmentedToggleToolWidget', origin: 'official', summary: '带图标的可切换分段工具条组件。', summaryEn: 'Toggleable segmented tool widget with icons.' }
  ],
  'nav-tabs-pager': [
    { name: 'HorizontalPipsPager', en: 'HorizontalPipsPager', origin: 'official', summary: '水平排列的圆点翻页指示器。', summaryEn: 'Horizontal pips pager indicator.' },
    { name: 'HorizontalFlipView', en: 'HorizontalFlipView', origin: 'official', summary: '水平方向轮播视图。', summaryEn: 'Horizontal flip view carousel.' },
    { name: 'VerticalFlipView', en: 'VerticalFlipView', origin: 'official', summary: '垂直方向轮播视图。', summaryEn: 'Vertical flip view carousel.' }
  ],
  'appearance-text': [
    { name: 'SubtitleLabel', en: 'SubtitleLabel', origin: 'official', summary: '副标题样式的 Fluent 文本标签。', summaryEn: 'Subtitle-style Fluent text label.' },
    { name: 'StrongBodyLabel', en: 'StrongBodyLabel', origin: 'official', summary: '加粗正文样式的 Fluent 文本标签。', summaryEn: 'Strong body-style Fluent text label.' },
    { name: 'CaptionLabel', en: 'CaptionLabel', origin: 'official', summary: '说明文字样式的 Fluent 文本标签。', summaryEn: 'Caption-style Fluent text label.' }
  ],
  'icons-browser': [
    { name: '图标库浏览器', en: 'Icon Library Browser', id: 'icon-browser', origin: 'official', summary: '在统一桌面 Gallery 中检索并预览 FluentIcon、AntDesignIcon 与 DrawIcon 图标。', summaryEn: 'Browse and preview FluentIcon, AntDesignIcon, and DrawIcon icons in the unified desktop Gallery.' },
    { name: '图标指南', en: 'Icon Guide', id: 'icon-guide', origin: 'official', summary: '图标命名规则、尺寸与在按钮、导航、菜单中的使用方式。', summaryEn: 'Icon naming rules, sizes, and usage in buttons, navigation, and menus.' }
  ],
  'material-window': [
    { name: 'WindowMaterialController', en: 'WindowMaterialController', origin: 'official', summary: '窗口材质控制器，统一设置 Solid、Mica、Mica Alt 与 Acrylic 材质。', summaryEn: 'Window material controller for Solid, Mica, Mica Alt, and Acrylic materials.' },
    { name: 'material_surface', en: 'material_surface', origin: 'official', summary: '材质表面解析辅助函数，用于判断控件所在窗口的材质表面类型。', summaryEn: 'Material surface resolver that detects the material surface type of a widget window.' },
    { name: 'WindowMaterial', en: 'WindowMaterial', origin: 'official', summary: '窗口材质枚举，可选 Solid、Mica、Mica Alt、Acrylic 与高对比度模式。', summaryEn: 'Window material enum covering Solid, Mica, Mica Alt, Acrylic, and high-contrast modes.' },
    { name: '窗口材质验收页', en: 'Window Material Acceptance Page', id: 'window-material-acceptance', origin: 'custom', summary: '窗口材质与透明背景的验收演示页。', summaryEn: 'Acceptance demo page for window materials and transparent backgrounds.' }
  ],
  'material-theme': [
    { name: 'Theme Designer', en: 'Theme Designer', id: 'theme-designer', origin: 'official', summary: '可视化主题设计器，用于调整主题色、亮暗模式与三档密度。', summaryEn: 'Visual theme designer for accent color, light/dark modes, and three density levels.' },
    { name: 'QConfig', en: 'QConfig', origin: 'official', summary: '全局配置单例，管理主题模式、主题色、字体、语言与动画开关。', summaryEn: 'Global configuration singleton for theme mode, accent color, font, language, and animation switches.' },
    { name: '主题与样式指南', en: 'Theme & Styling Guide', id: 'theme-style-guide', origin: 'official', summary: '主题令牌、样式表与自定义样式的使用指南。', summaryEn: 'Guide to theme tokens, stylesheets, and custom styling.' }
  ],
  'eng-data-a6-workflow': [
    { name: '分页数据工作区', en: 'Paged Data Workspace', id: 'paged-data-workspace', origin: 'custom', summary: '结合分页模型、过滤、选择与异步请求治理的分页数据工作区组合示例。', summaryEn: 'Paged data workspace example combining paging models, filtering, selection, and async request governance.' }
  ],
  'eng-workspace-b3-dock': [
    { name: '多文档工作区', en: 'Multi-Document Workspace', id: 'multi-document-workspace', origin: 'custom', summary: '结合文档标签、工作区管理与停靠外壳的多文档工作区组合。', summaryEn: 'Multi-document workspace combining document tabs, workspace management, and a dock shell.' }
  ],
  'charts-line-area': [
    { name: 'LineChart', en: 'LineChart', id: 'LineChart', origin: 'custom', previewFactory: 'basic_line_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_line_chart' }, summary: '基于 `basic_line_chart` 预设的折线图，展示序列趋势与坐标轴。', summaryEn: 'Line chart built on the `basic_line_chart` preset showing series trend and axes.' },
    { name: 'AreaChart', en: 'AreaChart', id: 'AreaChart', origin: 'custom', previewFactory: 'area_chart', api: { importPath: 'from fluentkit.components.charts.presets import area_chart' }, summary: '基于 `area_chart` 预设的面积图，展示填充区域与平滑趋势。', summaryEn: 'Area chart built on the `area_chart` preset showing filled area and trend.' }
  ],
  'charts-bar': [
    { name: 'BarChart', en: 'BarChart', id: 'BarChart', origin: 'custom', previewFactory: 'basic_bar_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_bar_chart' }, summary: '基于 `basic_bar_chart` 预设的柱状图，对比各类别数值。', summaryEn: 'Bar chart built on the `basic_bar_chart` preset comparing category values.' }
  ],
  'charts-part': [
    { name: 'PieChart', en: 'PieChart', id: 'PieChart', origin: 'custom', previewFactory: 'rounded_pie_chart', api: { importPath: 'from fluentkit.components.charts.presets import rounded_pie_chart' }, summary: '基于 `rounded_pie_chart` 预设的圆角饼图，展示占比分布。', summaryEn: 'Rounded pie chart built on the `rounded_pie_chart` preset showing proportions.' },
    { name: 'DonutChart', en: 'DonutChart', id: 'DonutChart', origin: 'custom', previewFactory: 'donut_chart', api: { importPath: 'from fluentkit.components.charts.presets import donut_chart' }, summary: '基于 `donut_chart` 预设的环形图，带图例展示各类占比。', summaryEn: 'Donut chart built on the `donut_chart` preset with legend proportions.' }
  ],
  'charts-stat': [
    { name: 'ScatterChart', en: 'ScatterChart', id: 'ScatterChart', origin: 'custom', previewFactory: 'basic_scatter_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_scatter_chart' }, summary: '基于 `basic_scatter_chart` 预设的散点图，展示二维数值分布。', summaryEn: 'Scatter chart built on the `basic_scatter_chart` preset showing 2D point distribution.' },
    { name: 'RadarChart', en: 'RadarChart', id: 'RadarChart', origin: 'custom', previewFactory: 'basic_radar_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_radar_chart' }, summary: '基于 `basic_radar_chart` 预设的雷达图，多维指标对比。', summaryEn: 'Radar chart built on the `basic_radar_chart` preset comparing multi-dimensional indicators.' },
    { name: 'GaugeChart', en: 'GaugeChart', id: 'GaugeChart', origin: 'custom', previewFactory: 'basic_gauge_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_gauge_chart' }, summary: '基于 `basic_gauge_chart` 预设的仪表盘，展示当前数值进度。', summaryEn: 'Gauge chart built on the `basic_gauge_chart` preset showing the current value.' }
  ],
  'charts-advanced': [
    { name: 'CandlestickChart', en: 'CandlestickChart', id: 'CandlestickChart', origin: 'custom', previewFactory: 'basic_candlestick_chart', api: { importPath: 'from fluentkit.components.charts.presets import basic_candlestick_chart' }, summary: '基于 `basic_candlestick_chart` 预设的 K 线图，带缩放区间与十字光标。', summaryEn: 'Candlestick chart built on the `basic_candlestick_chart` preset with zoom and crosshair.' },
    { name: 'TreemapChart', en: 'TreemapChart', id: 'TreemapChart', origin: 'custom', previewFactory: 'treemap_chart', api: { importPath: 'from fluentkit.components.charts.presets import treemap_chart' }, summary: '基于 `treemap_chart` 预设的矩形树图，按面积展示层级占比。', summaryEn: 'Treemap chart built on the `treemap_chart` preset showing hierarchical area proportions.' },
    { name: 'MapChart', en: 'MapChart', id: 'MapChart', origin: 'custom', previewFactory: 'geo_scatter_chart', api: { importPath: 'from fluentkit.components.charts.presets import geo_scatter_chart' }, summary: '基于 `geo_scatter_chart` 预设的地理散点图，叠加区域地图展示点位权重。', summaryEn: 'Geographic scatter chart built on the `geo_scatter_chart` preset overlaying regions and weighted points.' },
    { name: 'Chart3D', en: 'Chart3D', id: 'Chart3D', origin: 'custom', previewFactory: 'bar_3d_chart', api: { importPath: 'from fluentkit.components.charts.presets import bar_3d_chart' }, summary: '基于 `bar_3d_chart` 预设的三维柱状图，展示三维数据柱体。', summaryEn: '3D bar chart built on the `bar_3d_chart` preset rendering 3D data columns.' }
  ],
  'drawing-canvas': [
    { name: 'VispySceneView', en: 'VispySceneView', id: 'VispySceneView', origin: 'custom', previewFactory: 'vispy_scene_view', summary: '多格式三维场景视图，支持加载 PCD/STL/PLY/GLB/图片、图层管理与相机适配。', summaryEn: 'Multi-format 3D scene view supporting PCD/STL/PLY/GLB/image loading, layer management, and camera fitting.' }
  ],
  'drawing-assets': [
    { name: 'ImageAsset', en: 'ImageAsset', id: 'ImageAsset', origin: 'custom', previewFactory: 'image_asset', api: { importPath: 'from fluentkit import read_asset' }, summary: '通过 `read_asset` 读取 PNG/JPG/BMP 图像资源并渲染为图像平面。', summaryEn: 'Reads PNG/JPG/BMP image assets via `read_asset` and renders an image plane.' },
    { name: 'PcdAsset', en: 'PcdAsset', id: 'PcdAsset', origin: 'custom', previewFactory: 'pcd_asset', api: { importPath: 'from fluentkit import read_asset' }, summary: '通过 `read_asset` 读取 PCD 点云并渲染为场景点云图层。', summaryEn: 'Reads PCD point clouds via `read_asset` and renders a point-cloud layer.' },
    { name: 'PlyAsset', en: 'PlyAsset', id: 'PlyAsset', origin: 'custom', previewFactory: 'ply_asset', api: { importPath: 'from fluentkit import read_asset' }, summary: '通过 `read_asset` 读取 PLY 网格与顶点色并渲染场景网格。', summaryEn: 'Reads PLY meshes and vertex colors via `read_asset` and renders a mesh layer.' },
    { name: 'StlAsset', en: 'StlAsset', id: 'StlAsset', origin: 'custom', previewFactory: 'stl_asset', api: { importPath: 'from fluentkit import read_asset' }, summary: '通过 `read_asset` 读取 STL 三角网格并渲染场景网格。', summaryEn: 'Reads STL triangle meshes via `read_asset` and renders a mesh layer.' },
    { name: 'GlbAsset', en: 'GlbAsset', id: 'GlbAsset', origin: 'custom', previewFactory: 'glb_asset', api: { importPath: 'from fluentkit import read_asset' }, summary: '通过 `read_asset` 读取 GLB 层级节点、子网格与内嵌纹理并渲染场景。', summaryEn: 'Reads GLB nodes, sub-meshes, and embedded textures via `read_asset` and renders the scene.' }
  ],
  'drawing-scene-panel': [
    { name: 'ColorBar', en: 'ColorBar', id: 'ColorBar', origin: 'custom', previewFactory: 'color_bar', api: { importPath: 'from fluentkit.components.vispy import ColorBar' }, summary: '随选中图层标量场同步更新的伪彩梯度色阶条。', summaryEn: 'Pseudo-color gradient color bar synced with the selected layer scalar field.' }
  ]
};

function buildSubcatIndex() {
  const subIndex = new Map();
  const catIndex = new Map();
  const sectionIndex = new Map();
  for (const sec of IA_TREE) {
    sectionIndex.set(sec.id, sec);
    for (const cat of sec.categories) {
      catIndex.set(cat.id, { ...cat, section: sec });
      for (const sub of cat.subs) {
        subIndex.set(sub.id, { ...sub, cat: { ...cat, section: sec } });
      }
    }
  }
  return { subIndex, catIndex, sectionIndex };
}
const INDEX = buildSubcatIndex();

function resolvePlan(pageId, widgetId) {
  const key = `${pageId}/${widgetId}`;
  let raw = OVERRIDES[key];
  if (raw === undefined) raw = PAGE_DEFAULTS[pageId];
  if (raw === undefined) throw new Error(`No IA assignment for ${key}`);
  if (raw === 'skip') return { skip: true };
  if (typeof raw === 'string') return { sub: raw, key };
  return { ...raw, key };
}

function expandPair(zhName, enName) {
  const zh = cleanM(zhName);
  const en = cleanM(enName || zhName);
  const tokenMap = [
    ['Compact 系列', 'Compact Series', ['CompactSpinBox', 'CompactDoubleSpinBox']],
    ['SettingCard 系列', 'SettingCard Series', ['SettingCard', 'SwitchSettingCard', 'ComboBoxSettingCard', 'RangeSettingCard', 'ColorSettingCard', 'PushSettingCard', 'OptionsSettingCard']],
    ['视角辅助', 'View Aids', ['AxisIndicator', 'ViewCube', 'ScaleBar']],
    ['测量工具', 'Measure Tool', ['MeasureTool']]
  ];
  for (const [zt, et, list] of tokenMap) {
    if (zh === zt || en === et) {
      return list.map(name => ({ zh: name, en: name }));
    }
  }
  return [{ zh, en }];
}

function splitComponentPairs(key, zhName, enName) {
  const special = SPECIAL_COMPONENTS[key];
  if (special) return special.map(c => ({ ...c }));
  if (!/ \/ /.test(zhName)) {
    const zh = cleanM(zhName);
    const en = cleanM(enName || zhName);
    return expandPair(zh, en);
  }
  const zhParts = zhName.split(' / ').map(s => cleanM(s)).filter(Boolean);
  const enParts = (enName || zhName).split(' / ').map(s => cleanM(s)).filter(Boolean);
  const pairs = [];
  const n = Math.max(zhParts.length, enParts.length);
  for (let i = 0; i < n; i++) {
    const zp = zhParts[i] || zhParts[zhParts.length - 1] || '';
    const ep = enParts[i] || enParts[enParts.length - 1] || zp;
    if (SKIP_COMPONENTS.has(zp) || SKIP_COMPONENTS.has(ep)) continue;
    for (const expanded of expandPair(zp, ep)) pairs.push(expanded);
  }
  return pairs;
}

function widgetIdFor(component) {
  if (component.id) return component.id;
  if (COMPONENT_ID_OVERRIDES[component.zh]) return COMPONENT_ID_OVERRIDES[component.zh];
  if (COMPONENT_ID_OVERRIDES[component.en]) return COMPONENT_ID_OVERRIDES[component.en];
  const en = component.en || '';
  if (/^[A-Za-z_][A-Za-z0-9_.-]*$/.test(en)) return en;
  const zh = component.zh || '';
  if (/^[A-Za-z_][A-Za-z0-9_.-]*$/.test(zh)) return zh;
  return slugify(en || zh);
}

function classifyOrigin(widget, groupTitle, componentName) {
  if (ENHANCED_OVERRIDES.has(componentName)) return 'enhanced';
  if (widget.origin === 'official') return 'official';
  if (widget.origin === 'enhanced') return 'enhanced';
  if (/PRO/i.test(groupTitle || '')) return 'pro';
  return 'custom';
}

function flattenOldWidgets(data) {
  const map = new Map();
  const pages = [];
  const lists = [
    ['official', data.official],
    ['custom', data.custom],
    ['liber', data.liber]
  ];
  for (const [source, pageList] of lists) {
    for (const page of pageList || []) {
      pages.push({ source, page });
      const seen = new Map();
      if (Array.isArray(page.widgetGroups)) {
        for (const grp of page.widgetGroups) {
          for (const w of grp.widgets || []) {
            if (!seen.has(w.id)) seen.set(w.id, { widget: w, groupTitle: grp.title || '' });
          }
        }
      }
      for (const w of page.widgets || []) {
        if (!seen.has(w.id)) seen.set(w.id, { widget: w, groupTitle: '' });
      }
      map.set(page.id, { page, widgets: seen });
    }
  }
  return { map, pages };
}

function previewFactoryMap() {
  const map = new Map();
  const sandbox = { window: {} };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(SITE_DIR, 'data-liber.js'), 'utf8'), sandbox);
  for (const p of sandbox.window.DOCS_LIBER || []) {
    for (const w of p.widgets || []) {
      const id = String(w.id || '');
      if (id) map.set(w.name, id.replace(/-/g, '_'));
    }
  }
  return map;
}

function makeWidgetRecord(lang, parent, groupTitle, component, subId, opts) {
  const origin = classifyOrigin(parent, groupTitle, component.en || component.zh);
  const name = lang === 'en' ? (component.en || component.zh) : component.zh;
  const subMeta = INDEX.subIndex.get(subId);
  if (!subMeta) throw new Error(`Unknown subcategory ${subId}`);
  const cat = subMeta.cat;
  const images = (opts.images || []).map(img => {
    if (opts.isSplit) {
      return { src: img.src, alt: lang === 'en' ? `${name} widget preview` : `${name} 控件预览`, caption: name };
    }
    return {
      src: img.src,
      alt: cleanM(img.alt || name),
      caption: cleanM(img.caption || img.alt || name)
    };
  });
  const expectedImage = `assets/widgets/${cat.id}/${opts.id}.png`;
  const dedicatedExists = fs.existsSync(path.join(SITE_DIR, expectedImage));
  if (opts.legacyImages) opts.legacyImages.set(opts.id, images.length ? images[0].src : null);
  const dedicatedImages = dedicatedExists
    ? [{
        src: expectedImage,
        alt: lang === 'en' ? `${name} widget screenshot` : `${name} 控件截图`,
        caption: name
      }]
    : images;
  const record = {
    id: opts.id,
    name,
    origin,
    tag: ORIGIN_TAG[origin][lang],
    section: cat.section.id,
    category: cat.id,
    categoryTitle: txt(lang, cat.title, cat.titleEn),
    subcategory: subId,
    subcategoryTitle: txt(lang, subMeta.title, subMeta.titleEn),
    image: dedicatedImages.length ? dedicatedImages[0].src : null,
    expectedImage,
    previewFactory: opts.previewFactory
  };
  if (dedicatedImages.length) record.images = dedicatedImages;
  const copyFields = ['summary', 'difference', 'api', 'keywords', 'notes', 'code', 'codeKind', 'codeTitle', 'extraDep', 'examples', 'aliases'];
  for (const f of copyFields) {
    if (parent[f] !== undefined) record[f] = deepCleanM(parent[f]);
  }
  if (opts.aliases && opts.aliases.length) {
    record.aliases = Array.from(new Set([...(record.aliases || []), ...opts.aliases]));
  }
  if (record.codeTitle && opts.isSplit) {
    record.codeTitle = lang === 'en' ? `${name} example` : `${name} 示例`;
  }
  if (!record.summary) {
    record.summary = lang === 'en'
      ? `${name} widget provided by PySide6-Fluent-Kit.`
      : `PySide6-Fluent-Kit 提供的 ${name} 控件。`;
  }
  if (!record.images && record.image) {
    record.images = [{ src: record.image, alt: name, caption: name }];
  }
  return record;
}

function buildLanguage(lang) {
  const legacy = loadLegacy(lang);
  const legacyEn = lang === 'en' ? legacy : loadLegacy('en');
  const flat = flattenOldWidgets(legacy);
  const flatEn = flattenOldWidgets(legacyEn);
  const factoryMap = previewFactoryMap();
  const widgetsBySub = new Map();
  for (const sec of IA_TREE) {
    for (const cat of sec.categories) {
      for (const sub of cat.subs) widgetsBySub.set(sub.id, []);
    }
  }
  const usedIds = new Map();
  const legacyImages = new Map();
  const legacyRoutes = {};
  const legacyWidgetRoutes = {};
  const pageFirstTarget = {};
  const splitSource = new Map();

  function register(subId, widget) {
    if (usedIds.has(widget.id)) {
      throw new Error(`Duplicate widget id "${widget.id}" (new ${subId}, previous ${usedIds.get(widget.id)})`);
    }
    usedIds.set(widget.id, subId);
    widgetsBySub.get(subId).push(widget);
    return widget;
  }

  for (const { page } of flat.pages) {
    const oldPage = flat.map.get(page.id);
    if (!oldPage) continue;
    const oldPageEn = flatEn.map.get(page.id);
    for (const [oldWidgetId, entry] of oldPage.widgets.entries()) {
      const plan = resolvePlan(page.id, oldWidgetId);
      if (plan.skip) continue;
      const key = `${page.id}/${oldWidgetId}`;
      const parentZh = lang === 'en' ? ((oldPageEn && oldPageEn.widgets.get(oldWidgetId)?.widget) || entry.widget) : entry.widget;
      const parentEn = (oldPageEn && oldPageEn.widgets.get(oldWidgetId)?.widget) || entry.widget;
      const pairs = splitComponentPairs(key, parentZh.name, parentEn.name);
      if (!pairs.length) continue;
      const isSplit = pairs.length > 1;
      const parentImages = Array.isArray(parentZh.images) ? parentZh.images : [];
      pairs.forEach((component, idx) => {
        const compZh = component.zh;
        const compEn = component.en || component.zh;
        const subId = (plan.componentSub && (plan.componentSub[compZh] || plan.componentSub[compEn])) || plan.sub;
        if (!subId || subId === 'skip') return;
        const parent = lang === 'en' ? parentEn : parentZh;
        const images = isSplit && parentImages.length === pairs.length
          ? [parentImages[idx]]
          : parentImages.slice(0, 1);
        let id = component.id || (pairs.length === 1 && !component.id && parentZh.id && /^[A-Za-z0-9_.-]+$/.test(parentZh.id) ? parentZh.id : widgetIdFor(component));
        if (pairs.length === 1 && !component.id && parentZh.id && /^[A-Za-z0-9_.-]+$/.test(parentZh.id) && !isSplit) {
          id = parentZh.id;
        }
        // Make sure each identity has a clean unique id.
        if (usedIds.has(id)) {
          id = widgetIdFor(component);
        }
        // Windows/macOS filesystems are case-insensitive: keep the legacy
        // `qconfig` singleton distinct from the `QConfig` class screenshot.
        if (id === 'qconfig') id = 'qconfig-singleton';
        const name = lang === 'en' ? compEn : compZh;
        const factoryName = (factoryMap.get(parentZh.name) && !isSplit)
          ? factoryMap.get(parentZh.name)
          : (factoryMap.get(compZh) || toFactory(name));
        const record = makeWidgetRecord(lang, parent, entry.groupTitle, component, subId, {
          images,
          previewFactory: factoryName,
          isSplit,
          aliases: component.aliases || [],
          id,
          legacyImages
        });
        register(subId, record);
        if (!pageFirstTarget[page.id]) {
          pageFirstTarget[page.id] = { pageId: INDEX.subIndex.get(subId).cat.pageId, subId };
        }
        if (!legacyWidgetRoutes[`${page.id}/${oldWidgetId}`]) {
          legacyWidgetRoutes[`${page.id}/${oldWidgetId}`] = {
            pageId: INDEX.subIndex.get(subId).cat.pageId,
            anchor: record.id
          };
        }
        splitSource.set(record.id, `${page.id}/${oldWidgetId}`);
      });
    }
  }

  for (const [subId, extras] of Object.entries(EXTRA_WIDGETS)) {
    const existingNames = new Set((widgetsBySub.get(subId) || []).map(w => w.name));
    for (const extra of extras) {
      const name = lang === 'en' ? extra.en : extra.name;
      if (existingNames.has(extra.name) || existingNames.has(extra.en)) continue;
      if (lang === 'zh' && existingNames.has(extra.en)) continue;
      const id = extra.id || (extra.name && /^[A-Za-z_][A-Za-z0-9_.-]*$/.test(extra.name) ? extra.name : extra.en);
      const safeId = /^[A-Za-z_][A-Za-z0-9_.-]*$/.test(id) ? id : slugify(extra.en || extra.name);
      if (usedIds.has(safeId)) continue;
      const origin = extra.origin || 'custom';
      const extraCat = INDEX.subIndex.get(subId).cat;
      const expectedImage = `assets/widgets/${extraCat.id}/${safeId}.png`;
      const extraDedicated = fs.existsSync(path.join(SITE_DIR, expectedImage));
      const record = {
        id: safeId,
        name,
        origin,
        tag: ORIGIN_TAG[origin][lang],
        section: extraCat.section.id,
        category: extraCat.id,
        categoryTitle: txt(lang, extraCat.title, extraCat.titleEn),
        subcategory: subId,
        subcategoryTitle: txt(lang, INDEX.subIndex.get(subId).title, INDEX.subIndex.get(subId).titleEn),
        image: extraDedicated ? expectedImage : null,
        expectedImage,
        previewFactory: extra.previewFactory || toFactory(extra.en || name),
        summary: lang === 'en' ? extra.summaryEn : extra.summary
      };
      if (extraDedicated) {
        record.images = [{
          src: expectedImage,
          alt: lang === 'en' ? `${name} widget screenshot` : `${name} 控件截图`,
          caption: name
        }];
      }
      if (extra.api) {
        record.api = extra.api;
      } else if (/^[A-Za-z_][A-Za-z0-9_]*$/.test(extra.name)) {
        record.api = { importPath: `from fluentkit import ${extra.name}` };
      }
      register(subId, record);
      splitSource.set(record.id, 'extra');
    }
  }

  const explicitLegacyPages = {
    'material-media': 'materials',
    'common-utils': 'materials',
    settings: 'basic-cards',
    'cards-layout': 'basic-cards',
    dialogs: 'basic-feedback',
    'data-workspace': 'engineering-data',
    'workspace-tools': 'engineering-workspace',
    'ai-conversations': 'engineering-ai',
    vispy: 'basic-drawing',
    'liber-drawing': 'engineering-drawing',
    echarts: 'basic-charts',
    'liber-charts': 'basic-charts',
    'chat-streaming': 'basic-ai',
    'chat-native': 'basic-ai',
    'liber-ai': 'basic-ai'
  };
  function catHasWidget(cat) {
    return cat.subs.some(s => (widgetsBySub.get(s.id) || []).length > 0);
  }
  for (const { page } of flat.pages) {
    const first = pageFirstTarget[page.id];
    let pageId = explicitLegacyPages[page.id] || (first ? first.pageId : 'basic-input');
    const catMeta = [...INDEX.catIndex.values()].find(c => c.pageId === pageId);
    if (!catMeta) pageId = 'basic-input';
    const anchor = first && catHasWidget(INDEX.catIndex.get(catMeta.id)) ? first.subId : '';
    legacyRoutes[page.id] = { pageId, anchor };
  }

  const pages = [];
  for (const sec of IA_TREE) {
    for (const cat of sec.categories) {
      pages.push({
        id: cat.pageId,
        title: txt(lang, cat.title, cat.titleEn),
        category: txt(lang, sec.title, sec.titleEn),
        section: sec.id,
        sectionTitle: txt(lang, sec.title, sec.titleEn),
        pageType: 'category',
        filters: FILTERS.slice(),
        lead: txt(lang, cat.lead, cat.leadEn),
        widgetGroups: cat.subs.map(sub => ({
          id: sub.id,
          title: txt(lang, sub.title, sub.titleEn),
          subcategory: sub.id,
          widgets: (widgetsBySub.get(sub.id) || []).slice()
        }))
      });
    }
  }

  const guideById = new Map((legacy.guides || []).map(p => [p.id, p]));
  const navGroups = [{
    id: 'grp-start',
    title: txt(lang, '开始', 'Getting Started'),
    kind: 'guide',
    sectionId: 'guide',
    items: GUIDE_ORDER.filter(id => guideById.has(id)).map(id => ({
      pageId: id,
      label: cleanM(guideById.get(id).title)
    }))
  }];
  for (const sec of IA_TREE) {
    navGroups.push({
      id: `sec-${sec.id}`,
      title: txt(lang, sec.title, sec.titleEn),
      kind: 'section',
      sectionId: sec.id,
      categories: sec.categories.map(cat => ({
        id: cat.id,
        pageId: cat.pageId,
        label: txt(lang, cat.title, cat.titleEn),
        subcategories: cat.subs.map(sub => ({
          id: sub.id,
          label: txt(lang, sub.title, sub.titleEn)
        }))
      }))
    });
  }

  const data = {
    version: 1,
    lang,
    generatedBy: 'docs/site/scripts/build_ia_data.mjs',
    sections: IA_TREE.map(sec => ({
      id: sec.id,
      title: txt(lang, sec.title, sec.titleEn),
      categories: sec.categories.map(cat => ({
        id: cat.id,
        title: txt(lang, cat.title, cat.titleEn),
        pageId: cat.pageId,
        subcategories: cat.subs.map(sub => ({
          id: sub.id,
          title: txt(lang, sub.title, sub.titleEn)
        }))
      }))
    })),
    nav: { groups: navGroups },
    pages,
    legacyRoutes,
    legacyWidgetRoutes
  };
  return { data, widgetsBySub, splitSource, legacyImages };
}

function main() {
  const zh = buildLanguage('zh');
  const en = buildLanguage('en');
  for (const cat of zh.data.pages) {
    const enCat = en.data.pages.find(p => p.id === cat.id);
    if (!enCat) throw new Error(`Missing EN page ${cat.id}`);
    for (let i = 0; i < cat.widgetGroups.length; i++) {
      const zg = cat.widgetGroups[i];
      const eg = enCat.widgetGroups[i];
      const zids = zg.widgets.map(w => w.id);
      const eids = eg.widgets.map(w => w.id);
      if (JSON.stringify(zids) !== JSON.stringify(eids)) {
        throw new Error(`ZH/EN widget id mismatch in ${cat.id}/${zg.id}: ${zids.join(',')} vs ${eids.join(',')}`);
      }
    }
  }
  const zhOut = [
    '// Auto-generated by docs/site/scripts/build_ia_data.mjs',
    '// Do not edit manually; edit the mapping in build_ia_data.mjs and re-run it.',
    `window.DOCS_IA = ${JSON.stringify(zh.data, null, 2)};`,
    ''
  ].join('\n');
  const enOut = [
    '// Auto-generated by docs/site/scripts/build_ia_data.mjs',
    '// Do not edit manually; edit the mapping in build_ia_data.mjs and re-run it.',
    `window.DOCS_IA_EN = ${JSON.stringify(en.data, null, 2)};`,
    ''
  ].join('\n');
  fs.writeFileSync(path.join(SITE_DIR, 'data-ia.js'), zhOut, 'utf8');
  fs.writeFileSync(path.join(SITE_DIR, 'data-ia.en.js'), enOut, 'utf8');

  const enWidgets = new Map();
  for (const page of en.data.pages) {
    for (const grp of page.widgetGroups) {
      for (const w of grp.widgets) enWidgets.set(w.id, w);
    }
  }
  const manifestWidgets = [];
  for (const page of zh.data.pages) {
    for (const grp of page.widgetGroups) {
      for (const w of grp.widgets) {
        const enW = enWidgets.get(w.id);
        manifestWidgets.push({
          id: w.id,
          name: w.name,
          nameEn: enW ? enW.name : w.name,
          origin: w.origin,
          tag: ORIGIN_TAG[w.origin].zh,
          tagEn: ORIGIN_TAG[w.origin].en,
          section: w.section,
          category: w.category,
          categoryTitle: w.categoryTitle,
          subcategory: w.subcategory,
          subcategoryTitle: w.subcategoryTitle,
          expectedPath: w.expectedImage,
          previewFactory: w.previewFactory,
          fallbackImage: zh.legacyImages.get(w.id) || (w.image && w.image !== w.expectedImage ? w.image : null),
          fallbackFrom: zh.splitSource.get(w.id) || null,
          needsDedicatedScreenshot: true
        });
      }
    }
  }
  const manifest = {
    schema: 1,
    generatedBy: 'docs/site/scripts/build_ia_data.mjs',
    pathConvention: 'assets/widgets/<category-slug>/<widget-id>.png',
    widgetCount: manifestWidgets.length,
    widgets: manifestWidgets
  };
  fs.writeFileSync(
    path.join(SITE_DIR, 'widget-screenshot-manifest.json'),
    JSON.stringify(manifest, null, 2) + '\n',
    'utf8'
  );
  console.log(`Generated data-ia.js, data-ia.en.js (${zh.data.pages.length} pages) and widget-screenshot-manifest.json (${manifestWidgets.length} widgets).`);
}

main();
