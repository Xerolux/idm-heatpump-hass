/* Browsers that block site data throw on any storage access. Preferences are a
   convenience, so every read and write goes through these helpers. */
const readStore = (store, key) => {
  try {
    return window[store].getItem(key);
  } catch {
    return null;
  }
};

const writeStore = (store, key, value) => {
  try {
    window[store].setItem(key, value);
  } catch {
    /* The preference just does not persist. */
  }
};

const root = document.documentElement;
const article = document.querySelector('[data-article]');
const navigation = document.querySelector('[data-navigation]');
const breadcrumbs = document.querySelector('[data-breadcrumbs]');
const toc = document.querySelector('[data-toc]');
const tocAside = document.querySelector('.docs-toc');
const pageNavigation = document.querySelector('[data-page-navigation]');
const editLink = document.querySelector('[data-edit-link]');
const brandLink = document.querySelector('.docs-brand');
const sidebar = document.querySelector('[data-sidebar]');
const overlay = document.querySelector('[data-overlay]');
const menuButton = document.querySelector('[data-menu]');
const themeButton = document.querySelector('[data-theme-toggle]');
const languageButton = document.querySelector('[data-language]');
const contentLanguage = document.querySelector('[data-content-language]');
const progressBar = document.querySelector('[data-progress]');
const searchInput = document.querySelector('[data-search]');
const mobileSearchInput = document.querySelector('[data-search-mobile]');
const mobileSearchResults = document.querySelector('[data-mobile-results]');
const searchResults = document.querySelector('[data-search-results]');
const toast = document.querySelector('[data-toast]');
const docsScript = document.querySelector('script[src*="docs.js"]');
const docsRootUrl = new URL('./', docsScript.src);
const docsBasePath = docsRootUrl.pathname;
const siteRootPath = new URL('../', docsRootUrl).pathname;

const GROUPS = [
  {
    id: 'start',
    de: 'Erste Schritte',
    en: 'Getting started',
    icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M4 10h12M10 4l6 6-6 6"/></svg>',
  },
  {
    id: 'entities',
    de: 'Entitäten & Geräte',
    en: 'Entities & devices',
    icon: '<svg viewBox="0 0 20 20" fill="none"><rect x="3" y="3" width="5" height="5" rx="1"/><rect x="12" y="3" width="5" height="5" rx="1"/><rect x="3" y="12" width="5" height="5" rx="1"/><rect x="12" y="12" width="5" height="5" rx="1"/></svg>',
  },
  {
    id: 'automation',
    de: 'Automation',
    en: 'Automation',
    icon: '<svg viewBox="0 0 20 20" fill="none"><path d="m11 2-7 9h5l-1 7 8-10h-5V2Z"/></svg>',
  },
  {
    id: 'operation',
    de: 'Betrieb & Wartung',
    en: 'Operation & maintenance',
    icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M10 3a7 7 0 1 0 7 7M10 6v4l3 2"/></svg>',
  },
  {
    id: 'development',
    de: 'Entwicklung',
    en: 'Development',
    icon: '<svg viewBox="0 0 20 20" fill="none"><path d="m7 5-5 5 5 5m6-10 5 5-5 5"/></svg>',
  },
];

const PAGES = [
  { slug: 'home', file: 'Home.md', group: 'start', de: 'Übersicht', en: 'Overview' },
  { slug: 'installation-and-setup', file: 'Installation-and-Setup.md', group: 'start', de: 'Installation & Einrichtung', en: 'Installation & setup' },
  { slug: 'installer-checklist', file: 'Installer-Checklist.md', group: 'start', de: 'Installateur-Checkliste', en: 'Installer checklist' },
  { slug: 'configuration-walkthrough', file: 'Configuration-Walkthrough.md', group: 'start', de: 'Video & Einrichtung', en: 'Setup video & walkthrough' },
  { slug: 'configuration', file: 'Configuration.md', group: 'start', de: 'Konfiguration', en: 'Configuration' },
  { slug: 'entities', file: 'Entities.md', group: 'entities', de: 'Alle Entitäten', en: 'All entities' },
  { slug: 'supported-devices', file: 'Supported-Devices.md', group: 'entities', de: 'Unterstützte Geräte', en: 'Supported devices' },
  { slug: 'compatibility-matrix', file: 'Compatibility-Matrix.md', group: 'entities', de: 'Kompatibilitätsmatrix', en: 'Compatibility matrix' },
  { slug: 'time-programs', file: 'Time-Programs.md', group: 'entities', de: 'Zeitprogramme des Reglers', en: 'Controller time programs' },
  { slug: 'services', file: 'Services.md', group: 'automation', de: 'Aktionen & Dienste', en: 'Actions & services' },
  { slug: 'examples', file: 'Examples.md', group: 'automation', de: 'Beispiel-Automationen', en: 'Example automations' },
  { slug: 'automation-blueprints', file: 'Automation-Blueprints.md', group: 'automation', de: 'Automation-Blueprints', en: 'Automation blueprints' },
  { slug: 'knx-bridge', file: 'KNX-Bridge.md', group: 'automation', de: 'KNX-Bridge', en: 'KNX bridge' },
  { slug: 'knx-generator', file: 'KNX-Generator.md', group: 'automation', de: 'KNX-Gruppenadressen-Generator', en: 'KNX group address generator' },
  { slug: 'experimental-ai-adviser', file: 'Experimental-AI-Adviser.md', group: 'automation', de: 'KI-Anlagenberater (experimentell)', en: 'AI Adviser (experimental)' },
  { slug: 'predictive-advisor', file: 'Predictive-Advisor.md', group: 'automation', de: 'Predictive Advisor', en: 'Predictive Advisor' },
  { slug: 'local-ollama', file: 'Local-Ollama.md', group: 'automation', de: 'Lokale Ollama-Einrichtung', en: 'Local Ollama setup' },
  { slug: 'smart-energy-and-comfort', file: 'Smart-Energy-and-Comfort.md', group: 'automation', de: 'Smart Energy & Comfort', en: 'Smart Energy & Comfort' },
  { slug: 'grid-operator-control', file: 'Grid-Operator-Control.md', group: 'automation', de: 'Steuerung durch den Netzbetreiber', en: 'Grid-operator control' },
  { slug: 'telemetry', file: 'Telemetry.md', group: 'operation', de: 'Freiwillige Anlagentelemetrie', en: 'Optional plant telemetry' },
  { slug: 'heat-pump-models', file: 'Heat-Pump-Models.md', group: 'operation', de: 'IDM-Wärmepumpen-Modelle', en: 'IDM heat pump models' },
  { slug: 'protocol-capabilities', file: 'Protocol-Capabilities.md', group: 'operation', de: 'Protokollfähigkeiten', en: 'Protocol capabilities' },
  { slug: 'findings-and-documentation', file: 'Findings-and-Documentation.md', group: 'operation', de: 'Erkenntnisse & Dokumentation', en: 'Findings and documentation' },
  { slug: 'data-update', file: 'Data-Update.md', group: 'operation', de: 'Datenaktualisierung', en: 'Data update' },
  { slug: 'local-web-interface', file: 'Local-Web-Interface.md', group: 'operation', de: 'Lokale Web-Schnittstelle', en: 'Local web interface' },
  { slug: 'navigator-technician-reference', file: 'Navigator-Technician-Reference.md', group: 'operation', de: 'Fachmannebene im Navigator 10', en: 'Navigator 10 technician settings' },
  { slug: 'known-limitations', file: 'Known-Limitations.md', group: 'operation', de: 'Bekannte Einschränkungen', en: 'Known limitations' },
  { slug: 'troubleshooting', file: 'Troubleshooting.md', group: 'operation', de: 'Fehlerbehebung', en: 'Troubleshooting' },
  { slug: 'modbus-register', file: 'Modbus-Register.md', group: 'operation', de: 'Modbus-Register', en: 'Modbus registers' },
  { slug: 'stability-and-release-readiness', file: 'Stability-and-Release-Readiness.md', group: 'operation', de: 'Stabilität & Releases', en: 'Stability & releases' },
  { slug: 'navigator-protocol-analysis', file: 'Navigator-Protocol-Analysis.md', group: 'operation', de: 'Navigator-Protokollanalyse', en: 'Navigator protocol analysis' },
  { slug: 'community', file: 'Community.md', group: 'development', de: 'Community & Hilfe', en: 'Community & support' },
  { slug: 'contributing', file: 'Contributing.md', group: 'development', de: 'Mitwirken', en: 'Contributing' },
  { slug: 'changelog', file: 'Changelog.md', group: 'development', de: 'Änderungsverlauf', en: 'Changelog' },
];

const I18N = {
  de: {
    docs: 'Dokumentation', edit: 'Auf GitHub bearbeiten', onThisPage: 'Auf dieser Seite',
    needHelp: 'Hilfe benötigt?', reportIssue: 'Problem auf GitHub melden',
    footer: 'Mit Sorgfalt für die Home-Assistant- und Wärmepumpen-Community dokumentiert.',
    search: 'Dokumentation durchsuchen …', searchResults: 'Suchergebnisse', noResults: 'Keine passenden Inhalte gefunden.',
    previous: 'Vorherige Seite', next: 'Nächste Seite', copied: 'Code kopiert', loading: 'Dokumentation wird geladen …',
    error: 'Diese Seite konnte nicht geladen werden.', contentEnglish: 'Inhalt: Englisch',
    enableLight: 'Helles Design aktivieren', enableDark: 'Dunkles Design aktivieren', changeLanguage: 'Sprache wechseln',
    skip: 'Zum Inhalt springen', homeLink: 'Start', supportLink: 'Hilfe',
    searchAria: 'Dokumentation durchsuchen', openNav: 'Menü öffnen', closeNav: 'Navigation schließen',
    breadcrumb: 'Seitenpfad', pageNav: 'Seitennavigation', homeAria: 'IDM Heatpump Startseite',
    tocAria: 'Auf dieser Seite', titleSuffix: 'IDM Heatpump Dokumentation',
  },
  en: {
    docs: 'Documentation', edit: 'Edit on GitHub', onThisPage: 'On this page',
    needHelp: 'Need help?', reportIssue: 'Report a problem on GitHub',
    footer: 'Documented with care for the Home Assistant and heat pump community.',
    search: 'Search documentation …', searchResults: 'Search results', noResults: 'No matching content found.',
    previous: 'Previous page', next: 'Next page', copied: 'Code copied', loading: 'Loading documentation …',
    error: 'This page could not be loaded.', contentEnglish: '',
    enableLight: 'Enable light theme', enableDark: 'Enable dark theme', changeLanguage: 'Change language',
    skip: 'Skip to content', homeLink: 'Home', supportLink: 'Support',
    searchAria: 'Search documentation', openNav: 'Open navigation', closeNav: 'Close navigation',
    breadcrumb: 'Breadcrumb', pageNav: 'Page navigation', homeAria: 'IDM Heatpump home page',
    tocAria: 'On this page', titleSuffix: 'IDM Heatpump Documentation',
  },
};

const pageCache = new Map();
const currentPathLanguage = () => {
  const route = location.pathname.startsWith(docsBasePath)
    ? location.pathname.slice(docsBasePath.length)
    : '';
  return route.replace(/^\/+|\/+$/g, '').split('/')[0] === 'de' ? 'de' : 'en';
};
let language = currentPathLanguage();
let currentSlug = '';
let headingObserver;

const titleFor = (page) => page[language] || page.en;
const groupFor = (id) => GROUPS.find((group) => group.id === id);
const pageFor = (slug) => PAGES.find((page) => page.slug === slug) || PAGES[0];
const escapeHtml = (value) => value.replace(/[&<>'"]/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' })[character]);

const slugify = (value) => value
  .toLowerCase()
  .replace(/<[^>]+>/g, '')
  .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  .replace(/[^a-z0-9]+/g, '-')
  .replace(/^-|-$/g, '');

const parseRoute = () => {
  const legacyRoute = location.hash.match(/^#\/?([^/]+)?(?:\/(.*))?$/);
  if (legacyRoute && location.hash.startsWith('#/')) {
    return { slug: pageFor(legacyRoute[1] || 'home').slug, anchor: legacyRoute[2] || '', legacy: true };
  }
  const route = location.pathname.startsWith(docsBasePath)
    ? location.pathname.slice(docsBasePath.length).replace(/^\/+|\/+$/g, '')
    : '';
  const segments = route.split('/');
  const routeLanguage = segments[0] === 'de' ? 'de' : 'en';
  const [slug = 'home'] = routeLanguage === 'de' ? segments.slice(1) : segments;
  return { language: routeLanguage, slug: pageFor(slug || 'home').slug, anchor: decodeURIComponent(location.hash.slice(1)), legacy: false };
};

const routeHref = (slug, anchor = '', linkLanguage = language) => `${docsBasePath}${linkLanguage === 'de' ? 'de/' : ''}${slug === 'home' ? '' : `${slug}/`}${anchor ? `#${anchor}` : ''}`;

const rewriteInternalHref = (href) => {
  if (!href || /^(https?:|mailto:|tel:)/i.test(href)) return href;
  if (href.startsWith('#')) return routeHref(currentSlug || 'home', href.slice(1));
  const [rawPage, anchor = ''] = href.split('#');
  const normalized = rawPage.replace(/^\.\//, '').replace(/\.md$/i, '');
  const target = PAGES.find((page) => page.file.replace(/\.md$/i, '').toLowerCase() === normalized.toLowerCase());
  if (target) return routeHref(target.slug, anchor);
  if (normalized.startsWith('../')) return `https://github.com/Xerolux/idm-heatpump-hass/blob/main/${normalized.replace(/^\.\.\//, '')}${anchor ? `#${anchor}` : ''}`;
  return href;
};

const loadPageRecord = async (page, pageLanguage) => {
  const contentBase = pageLanguage === 'de' ? 'content/de/' : 'content/';
  let response = await fetch(new URL(`${contentBase}${page.file}`, docsRootUrl));
  let fallback = false;
  if (!response.ok && pageLanguage === 'de') {
    /* A missing German page falls back to the English content. */
    response = await fetch(new URL(`content/${page.file}`, docsRootUrl));
    fallback = true;
  }
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const markdown = await response.text();
  const text = markdown.replace(/```[\s\S]*?```/g, ' ').replace(/<[^>]+>/g, ' ').replace(/[#>*_`|\[\]()-]/g, ' ').replace(/\s+/g, ' ').trim();
  return { markdown, fallback, text };
};

const fetchPage = async (page, pageLanguage = language) => {
  const cacheKey = `${pageLanguage}:${page.slug}`;
  if (pageCache.has(cacheKey)) return pageCache.get(cacheKey);
  const record = await loadPageRecord(page, pageLanguage);
  pageCache.set(cacheKey, record);
  return record;
};

const decorateContent = (html, page) => {
  const template = document.createElement('template');
  template.innerHTML = html;
  const headings = [];
  const usedIds = new Map();

  template.content.querySelectorAll('h1, h2, h3, h4').forEach((heading) => {
    let id = slugify(heading.textContent) || 'section';
    const count = usedIds.get(id) || 0;
    usedIds.set(id, count + 1);
    if (count) id = `${id}-${count + 1}`;
    heading.id = id;
    if (heading.tagName !== 'H1') {
      headings.push({ id, text: heading.textContent, level: Number(heading.tagName[1]) });
      const anchor = document.createElement('a');
      anchor.className = 'heading-anchor';
      anchor.href = routeHref(page.slug, id);
      anchor.setAttribute('aria-label', `${language === 'de' ? 'Link zu' : 'Link to'} ${heading.textContent}`);
      anchor.textContent = '#';
      heading.append(anchor);
    }
  });

  template.content.querySelectorAll('a[href]').forEach((link) => {
    const original = link.getAttribute('href');
    const rewritten = rewriteInternalHref(original);
    link.setAttribute('href', rewritten);
    if (/^https?:/i.test(rewritten)) {
      link.target = '_blank';
      link.rel = 'noreferrer';
    }
  });

  template.content.querySelectorAll('table').forEach((table) => {
    const wrapper = document.createElement('div');
    wrapper.className = 'table-wrap';
    table.replaceWith(wrapper);
    wrapper.append(table);
  });

  template.content.querySelectorAll('pre').forEach((pre) => {
    if (pre.classList.contains('mermaid')) return; /* diagrams are not copyable code */
    const wrapper = document.createElement('div');
    wrapper.className = 'code-wrap';
    const button = document.createElement('button');
    button.className = 'copy-code';
    button.type = 'button';
    button.textContent = language === 'de' ? 'Kopieren' : 'Copy';
    button.addEventListener('click', async () => {
      await navigator.clipboard.writeText(pre.textContent);
      showToast(I18N[language].copied);
    });
    pre.replaceWith(wrapper);
    wrapper.append(pre, button);
  });

  template.content.querySelectorAll('img').forEach((image) => {
    const src = image.getAttribute('src') || '';
    if (src.startsWith('../images/')) image.src = new URL(`images/${src.split('/').pop()}`, docsRootUrl).href;
    image.loading = 'lazy';
  });

  return { fragment: template.content, headings };
};

const renderNavigation = () => {
  navigation.innerHTML = GROUPS.map((group) => {
    const links = PAGES.filter((page) => page.group === group.id).map((page) => `
      <a class="nav-item${page.slug === currentSlug ? ' is-active' : ''}" href="${routeHref(page.slug)}" data-page="${page.slug}">
        <span>${escapeHtml(titleFor(page))}</span>
      </a>`).join('');
    return `<section class="nav-group"><h2 class="nav-group-title">${group.icon}<span>${escapeHtml(group[language])}</span></h2>${links}</section>`;
  }).join('');
};

const renderBreadcrumbs = (page) => {
  const group = groupFor(page.group);
  breadcrumbs.innerHTML = `<a href="${siteRootPath}">IDM Heatpump</a><i>›</i><a href="${routeHref(PAGES.find((item) => item.group === page.group).slug)}">${escapeHtml(group[language])}</a><i>›</i><span>${escapeHtml(titleFor(page))}</span>`;
};

const renderToc = (headings) => {
  const visible = headings.filter((heading) => heading.level <= 3);
  toc.innerHTML = visible.map((heading) => `<a class="toc-link" data-level="${heading.level}" href="${routeHref(currentSlug, heading.id)}" data-toc-id="${heading.id}">${escapeHtml(heading.text)}</a>`).join('');
  headingObserver?.disconnect();
  if (!visible.length) return;
  headingObserver = new IntersectionObserver((entries) => {
    const intersecting = entries.filter((entry) => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
    if (!intersecting) return;
    toc.querySelectorAll('.toc-link').forEach((link) => link.classList.toggle('is-active', link.dataset.tocId === intersecting.target.id));
  }, { rootMargin: '-90px 0px -72% 0px' });
  visible.forEach((heading) => {
    const element = document.getElementById(heading.id);
    if (element) headingObserver.observe(element);
  });
};

const renderPageNavigation = (page) => {
  const index = PAGES.indexOf(page);
  const previous = PAGES[index - 1];
  const next = PAGES[index + 1];
  pageNavigation.innerHTML = `
    ${previous ? `<a class="page-nav-link previous" href="${routeHref(previous.slug)}"><span>←</span><p><small>${I18N[language].previous}</small><strong>${escapeHtml(titleFor(previous))}</strong></p></a>` : '<span></span>'}
    ${next ? `<a class="page-nav-link next" href="${routeHref(next.slug)}"><p><small>${I18N[language].next}</small><strong>${escapeHtml(titleFor(next))}</strong></p><span>→</span></a>` : '<span></span>'}`;
};

/* ```mermaid fences become render targets for the vendored mermaid build;
   every other language keeps the default code block. The same override runs
   at build time in scripts/render_pages_markdown.cjs. */
marked.use({
  gfm: true,
  renderer: {
    code({ text, lang }) {
      if (lang && lang.trim().toLowerCase() === 'mermaid') {
        return `<pre class="mermaid">${escapeHtml(String(text))}</pre>`;
      }
      return false;
    },
  },
});

/* The mermaid library is loaded only when a page actually contains a diagram.
   Diagrams are drawn for the dark default theme; the light theme inverts
   them in CSS. */
let mermaidPromise;
const ensureMermaid = () => {
  if (!mermaidPromise) {
    mermaidPromise = new Promise((resolve) => {
      const ownScript = document.querySelector('script[src*="docs.js"]');
      const base = ownScript ? ownScript.getAttribute('src').replace(/docs\.js.*$/, '') : '';
      const script = document.createElement('script');
      script.src = `${base}vendor/mermaid.min.js`;
      script.onload = () => {
        const mermaid = window.mermaid;
        if (!mermaid) { resolve(null); return; }
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: 'strict',
          theme: 'base',
          themeVariables: {
            background: 'transparent',
            fontFamily: 'inherit',
            fontSize: '14px',
            primaryColor: '#20362a',
            primaryTextColor: '#e8f1ec',
            primaryBorderColor: '#7bb661',
            lineColor: '#9db8a6',
            textColor: '#dce9e2',
            edgeLabelBackground: '#0a1510',
          },
          flowchart: { curve: 'basis', useMaxWidth: true },
        });
        resolve(mermaid);
      };
      script.onerror = () => resolve(null);
      document.head.appendChild(script);
    });
  }
  return mermaidPromise;
};

const renderMermaidDiagrams = async () => {
  const blocks = document.querySelectorAll('pre.mermaid');
  if (!blocks.length) return;
  const mermaid = await ensureMermaid();
  if (!mermaid) return;
  try {
    await mermaid.run({ nodes: Array.from(blocks) });
  } catch {
    /* A diagram that fails to parse keeps its source text visible. */
  }
};

const loadRoute = async () => {
  const parsed = parseRoute();
  const page = pageFor(parsed.slug);
  if (parsed.language && parsed.language !== language) {
    language = parsed.language;
    updateLanguage();
  }
  if (parsed.legacy) history.replaceState(null, '', routeHref(page.slug, parsed.anchor));
  currentSlug = page.slug;
  renderNavigation();
  renderBreadcrumbs(page);
  renderPageNavigation(page);
  editLink.href = `https://github.com/Xerolux/idm-heatpump-hass/edit/main/docs/wiki/${language === 'de' ? 'de/' : ''}${page.file}`;
  contentLanguage.hidden = true;
  if (article.dataset.renderedSlug !== page.slug) {
    article.innerHTML = `<div class="article-loading"><i></i><span>${I18N[language].loading}</span></div>`;
  }
  closeMenu();

  try {
    const record = await fetchPage(page);
    const rendered = marked.parse(record.markdown, { gfm: true });
    const { fragment, headings } = decorateContent(rendered, page);
    article.innerHTML = '';
    article.append(fragment);
    article.dataset.renderedSlug = page.slug;
    renderMermaidDiagrams();
    renderToc(headings);
    document.title = `${titleFor(page)} | ${I18N[language].titleSuffix}`;
    contentLanguage.hidden = !record.fallback;
    contentLanguage.textContent = I18N[language].contentEnglish;
    if (parsed.anchor) {
      requestAnimationFrame(() => document.getElementById(parsed.anchor)?.scrollIntoView());
    } else {
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
  } catch (error) {
    article.innerHTML = `<div class="article-error"><strong>${I18N[language].error}</strong><span>${escapeHtml(error.message)}</span></div>`;
    toc.innerHTML = '';
  }
};

const updateMenuLabel = () => {
  menuButton.setAttribute('aria-label', sidebar.classList.contains('is-open') ? I18N[language].closeNav : I18N[language].openNav);
};

const updateLanguage = () => {
  root.lang = language;
  languageButton.textContent = language === 'de' ? 'EN' : 'DE';
  languageButton.setAttribute('aria-label', I18N[language].changeLanguage);
  document.querySelectorAll('[data-i18n]').forEach((element) => {
    const value = I18N[language][element.dataset.i18n];
    if (value) element.textContent = value;
  });
  searchInput.placeholder = I18N[language].search;
  mobileSearchInput.placeholder = I18N[language].search;
  searchInput.setAttribute('aria-label', I18N[language].searchAria);
  mobileSearchInput.setAttribute('aria-label', I18N[language].searchAria);
  brandLink.setAttribute('aria-label', I18N[language].homeAria);
  navigation.setAttribute('aria-label', I18N[language].docs);
  overlay.setAttribute('aria-label', I18N[language].closeNav);
  breadcrumbs.setAttribute('aria-label', I18N[language].breadcrumb);
  pageNavigation.setAttribute('aria-label', I18N[language].pageNav);
  tocAside.setAttribute('aria-label', I18N[language].tocAria);
  updateMenuLabel();
  updateThemeLabel();
};

const closeMenu = () => {
  sidebar.classList.remove('is-open');
  overlay.classList.remove('is-visible');
  menuButton.setAttribute('aria-expanded', 'false');
  document.body.classList.remove('menu-open');
  updateMenuLabel();
};

const showToast = (message, duration = 1800) => {
  toast.textContent = message;
  toast.classList.add('is-visible');
  setTimeout(() => toast.classList.remove('is-visible'), duration);
};

const indexAllPages = async () => {
  await Promise.all(PAGES.map((page) => fetchPage(page).catch(() => null)));
};

const makeSnippet = (text, term) => {
  const lower = text.toLowerCase();
  const index = Math.max(0, lower.indexOf(term.toLowerCase()));
  const start = Math.max(0, index - 65);
  const end = Math.min(text.length, index + term.length + 100);
  let snippet = `${start ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`;
  const safe = escapeHtml(snippet);
  return safe.replace(new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'ig'), '<mark>$1</mark>');
};

const search = async (query, target = searchResults) => {
  const term = query.trim();
  if (term.length < 2) {
    target.hidden = true;
    return;
  }
  await indexAllPages();
  const words = term.toLowerCase().split(/\s+/).filter(Boolean);
  const matches = PAGES.map((page) => {
    const record = pageCache.get(page.slug);
    if (!record) return null;
    const title = `${page.de} ${page.en}`.toLowerCase();
    const body = record.text.toLowerCase();
    let score = 0;
    words.forEach((word) => {
      if (title.includes(word)) score += 12;
      score += Math.min(7, body.split(word).length - 1);
    });
    return score ? { page, record, score } : null;
  }).filter(Boolean).sort((a, b) => b.score - a.score).slice(0, 8);

  target.innerHTML = matches.length
    ? `<div class="search-heading">${I18N[language].searchResults}</div>${matches.map(({ page, record }) => `<a class="search-result" href="${routeHref(page.slug)}"><strong>${escapeHtml(titleFor(page))}</strong><p>${makeSnippet(record.text, words[0])}</p></a>`).join('')}`
    : `<div class="search-empty">${I18N[language].noResults}</div>`;
  target.hidden = false;
};

const savedTheme = readStore('localStorage', 'idm-theme');
root.dataset.theme = savedTheme || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
const updateThemeLabel = () => {
  const light = root.dataset.theme === 'light';
  themeButton.setAttribute('aria-label', light ? I18N[language].enableDark : I18N[language].enableLight);
  document.querySelector('meta[name="theme-color"]').content = light ? '#f6f9f6' : '#07110f';
};
updateThemeLabel();
updateLanguage();

themeButton.addEventListener('click', () => {
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  writeStore('localStorage', 'idm-theme', root.dataset.theme);
  updateThemeLabel();
});

languageButton.addEventListener('click', () => {
  /* Languages live in the URL (/docs/ vs /docs/de/); the button navigates. */
  const target = language === 'de' ? 'en' : 'de';
  const anchor = decodeURIComponent(location.hash.slice(1));
  location.href = routeHref(currentSlug, anchor, target);
});

menuButton.addEventListener('click', () => {
  const opening = !sidebar.classList.contains('is-open');
  sidebar.classList.toggle('is-open', opening);
  overlay.classList.toggle('is-visible', opening);
  menuButton.setAttribute('aria-expanded', String(opening));
  document.body.classList.toggle('menu-open', opening);
  updateMenuLabel();
});
overlay.addEventListener('click', closeMenu);

let searchTimer;
searchInput.addEventListener('input', () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => search(searchInput.value), 120);
});
mobileSearchInput.addEventListener('input', async () => {
  searchInput.value = mobileSearchInput.value;
  await search(mobileSearchInput.value, mobileSearchResults);
});

document.addEventListener('keydown', (event) => {
  if (event.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
    event.preventDefault();
    searchInput.focus();
  }
  if (event.key === 'Escape') {
    searchResults.hidden = true;
    mobileSearchResults.hidden = true;
    closeMenu();
  }
});
document.addEventListener('click', (event) => {
  if (!event.target.closest('[data-search-wrap]')) searchResults.hidden = true;
});
searchResults.addEventListener('click', () => { searchResults.hidden = true; searchInput.value = ''; });
mobileSearchResults.addEventListener('click', () => {
  mobileSearchResults.hidden = true;
  mobileSearchInput.value = '';
  closeMenu();
});

window.addEventListener('popstate', loadRoute);
window.addEventListener('resize', () => { if (innerWidth > 760) closeMenu(); });
window.addEventListener('scroll', () => {
  const max = document.documentElement.scrollHeight - innerHeight;
  progressBar.style.width = `${max > 0 ? Math.min(100, (scrollY / max) * 100) : 0}%`;
}, { passive: true });

loadRoute();
if ('requestIdleCallback' in window) {
  window.requestIdleCallback(() => indexAllPages());
} else {
  window.setTimeout(() => indexAllPages(), 250);
}
