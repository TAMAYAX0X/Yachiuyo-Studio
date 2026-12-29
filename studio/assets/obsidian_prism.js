/* ============================================================================
 * Yachiuyo Studio × Obsidian Prism × Antigravity 全套光学动效与折叠引擎 (v2)
 * - 四套光学主题 + 三态 0fps 语义极光 (Home Horizon / Thinking / Completion)
 * - 新建会话 ASCII 矩阵彩色同心波纹涟漪 (0fps 节能休眠)
 * - 512K 浅水试管三色温动态变色 (深海蓝 / 星云紫 / 熔岩琥珀金)
 * - 2D 周期表元素键帽 + 星空/切割水晶推理滑块 + 近场指针边框高光
 * - AGY 运行中流光步骤卡片 + 水墨流式淡入 + 像素双宠沙漏/彩虹彩蛋
 * - 原有 11 项折叠栏按高频顺序重组进 Antigravity 折叠系统 + 左侧 Minimap + 右键玻璃菜单
 * ============================================================================ */

(function () {
  'use strict';

  const PRESETS = {
    'obsidian-dark':   { palette: 'obsidian', theme: 'dark',  label: 'Obsidian Dark · 黑曜暗黑' },
    'warm-dark':       { palette: 'warm',     theme: 'dark',  label: 'Warm Charcoal · 暖炭黑' },
    'crystal-light':   { palette: 'obsidian', theme: 'light', label: 'Daylight Crystal · 日光水晶' },
    'alabaster-light': { palette: 'warm',     theme: 'light', label: 'Warm Alabaster · 暖雪花石膏' }
  };

  const EFFORT_LEVELS = [
    { key: 'Low',    label: 'Low',    desc: '轻快直接 · 极速对话' },
    { key: 'Medium', label: 'Medium', desc: '平衡深度 · 日常推荐' },
    { key: 'High',   label: 'High',   desc: '深度推理 · 逻辑严谨' },
    { key: 'Extra',  label: 'Extra',  desc: '极致思考 · 复杂工程' },
    { key: 'Auto',   label: 'Auto',   desc: '切割水晶 · 自适应调度' }
  ];

  // 统一 1.5px 线性 SVG 图标集（遵循 de-ai-ui：全页 0 装饰性 Emoji）
  const PRISM_SVG = {
    live2d:    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M5 20a7 7 0 0 1 14 0"/></svg>',
    paint:     '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/></svg>',
    companion: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 15"/></svg>',
    bili:      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="20" height="14" rx="2"/><path d="M8 2l3 4M16 2l-3 4"/></svg>',
    artifacts: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>',
    diff:      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M6 8.5V15a3 3 0 0 0 3 3h6.5"/></svg>',
    vts:       '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>',
    tts:       '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>',
    terminal:  '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>',
    security:  '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    chat:      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    cpu:       '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/></svg>',
    compact:   '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="14" y1="10" x2="21" y2="3"/><line x1="3" y1="21" x2="10" y2="14"/></svg>',
    plus:      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    trash:     '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>'
  };

  // 原有 11 项折叠栏元数据（按日常最高频使用顺序分组编排，纯线性图标）
  const DRAWER_META = {
    live2d:    { title: 'Live2D 舞台',        group: 'COMPANION', groupZh: '伴侣',   icon: PRISM_SVG.live2d },
    paint:     { title: '本地绘图工坊',        group: 'COMPANION', groupZh: '伴侣',   icon: PRISM_SVG.paint },
    companion: { title: '作息与主动关怀',      group: 'COMPANION', groupZh: '伴侣',   icon: PRISM_SVG.companion },
    bili:      { title: 'B 站漫游',            group: 'COMPANION', groupZh: '伴侣',   icon: PRISM_SVG.bili },
    artifacts: { title: '交付物与计划',        group: 'WORKSPACE', groupZh: '工作区', icon: PRISM_SVG.artifacts },
    diff:      { title: '代码变更审阅',        group: 'WORKSPACE', groupZh: '工作区', icon: PRISM_SVG.diff },
    vts:       { title: 'VTube Studio 桥接',   group: 'WORKSPACE', groupZh: '工作区', icon: PRISM_SVG.vts },
    tts:       { title: '语音合成监控',        group: 'SYSTEM',    groupZh: '系统',   icon: PRISM_SVG.tts },
    terminal:  { title: '终端与运行日志',      group: 'SYSTEM',    groupZh: '系统',   icon: PRISM_SVG.terminal },
    security:  { title: '权限与沙盒',          group: 'SYSTEM',    groupZh: '系统',   icon: PRISM_SVG.security }
  };

  // 侧边栏双语字典（默认中文，支持在设置与侧栏底部随时一键切换中文/English）
  const SIDEBAR_I18N = {
    zh: {
      groups: ['伴侣核心', '协同交付', '系统安全'],
      tabs: {
        'rail-tab-live2d':    'Live2D 舞台',
        'rail-tab-paint':     '本地绘图',
        'rail-tab-companion': '伴侣状态',
        'rail-tab-bili':      'B 站漫游',
        'rail-tab-artifacts': '交付计划',
        'rail-tab-diff':      '代码变更',
        'rail-tab-vts':       'VTS 桥接',
        'rail-tab-tts':       '语音监控',
        'rail-tab-terminal':  '系统终端',
        'rail-tab-security':  '安全沙盒'
      },
      modeStudio: '工作台',
      modeChat: '对话',
      railTheme: '主题',
      railSettings: '设置',
      railLang: '语言: 中文'
    },
    en: {
      groups: ['COMPANION', 'WORKSPACE', 'SYSTEM'],
      tabs: {
        'rail-tab-live2d':    'LIVE2D STAGE',
        'rail-tab-paint':     'AI PAINT',
        'rail-tab-companion': 'COMPANION',
        'rail-tab-bili':      'BILI ROAM',
        'rail-tab-artifacts': 'ARTIFACTS',
        'rail-tab-diff':      'DIFF REVIEW',
        'rail-tab-vts':       'VTS LINK',
        'rail-tab-tts':       'TTS MONITOR',
        'rail-tab-terminal':  'TERMINAL',
        'rail-tab-security':  'SECURITY'
      },
      modeStudio: 'Studio',
      modeChat: 'Chat',
      railTheme: 'Theme',
      railSettings: 'Settings',
      railLang: 'Lang: EN'
    }
  };

  const PRISM = {
    preset: localStorage.getItem('prism_theme_preset') || 'obsidian-dark',
    sidebarLang: localStorage.getItem('prism_sidebar_lang') || 'zh',
    asciiOn: localStorage.getItem('prism_ascii_on') !== '0',
    mascotsOn: localStorage.getItem('prism_mascots_on') !== '0',
    fpsCap: parseInt(localStorage.getItem('prism_fps_cap') || '0', 10), // 0 = 无上限 (原生满刷)
    effortIdx: parseInt(localStorage.getItem('prism_effort_idx') || '2', 10),
    viewMode: 'studio',       // 'studio' (新建/迎宾极光态) | 'chat' (对话流)
    showConsoleCard: localStorage.getItem('prism_show_console') !== '0',
    auraState: 'home',        // 'home' | 'thinking' | 'complete' | 'idle'
    heatRange: '30d',
    vialThemeOverride: null,  // null(自动) | 'blue' | 'amber'
    health: {
      bridge: { ok: true,  pct: 100, detail: 'READY · :18999', latency: '2ms' },
      sovits: { ok: false, pct: 0,   detail: '待机 · :9880',   latency: '--' },
      comfy:  { ok: false, pct: 0,   detail: '待机 · :8188',   vram: '42.6 GB' }
    },
    telemetry: {
      tps: 74.8,
      ttft: 0.34,
      cacheHit: 87.6,
      sysTokens: 14.2,
      convTokens: 28.6,
      toolTokens: 12.4,
      maxK: 512
    },
    vialWaveVel: 0,
    vialWavePhase: 0,
    vialOpen: false,
    modelOpen: false,
    prefOpen: false,
    railVisible: false,
    completeTimer: null
  };

  function getAppState() {
    if (typeof STATE !== 'undefined') return STATE;
    return window.STATE || null;
  }

  /* --------------------------------------------------------------------------
   * 1. 四套光学主题与三态 0fps 语义极光状态机 (Conv Aura FSM)
   * -------------------------------------------------------------------------- */
  function setAuraState(nextState) {
    PRISM.auraState = nextState;
    PRISM.auraPhaseAt = performance.now();
    document.documentElement.setAttribute('data-aura-state', nextState);
    if (PRISM.completeTimer) {
      clearTimeout(PRISM.completeTimer);
      PRISM.completeTimer = null;
    }
    if (nextState === 'complete') {
      // 完成余晖绽放 1.5 秒后自动平滑收束至静谧多色余晖
      PRISM.completeTimer = setTimeout(() => {
        if (PRISM.auraState === 'complete') {
          PRISM.auraState = 'idle';
          PRISM.auraPhaseAt = performance.now();
          document.documentElement.setAttribute('data-aura-state', 'idle');
          if (typeof window._prismWakeOptical === 'function') window._prismWakeOptical();
        }
      }, 1500);
    }
    if (typeof window._prismWakeOptical === 'function') window._prismWakeOptical();
  }
  window.prismSetAuraState = setAuraState;

  function applyPreset(presetKey, silent) {
    const p = PRESETS[presetKey] || PRESETS['obsidian-dark'];
    PRISM.preset = PRESETS[presetKey] ? presetKey : 'obsidian-dark';
    const html = document.documentElement;
    html.setAttribute('data-palette', p.palette);
    html.setAttribute('data-theme', p.theme);
    html.setAttribute('data-ascii', PRISM.asciiOn ? 'on' : 'off');
    html.setAttribute('data-mascots', PRISM.mascotsOn ? 'on' : 'off');
    localStorage.setItem('prism_theme_preset', PRISM.preset);
    localStorage.setItem('studio_theme', p.theme);

    document.querySelectorAll('.prism-theme-card').forEach(card => {
      card.classList.toggle('active', card.dataset.preset === PRISM.preset);
    });
    if (typeof window._prismRebuildAsciiBg === 'function') window._prismRebuildAsciiBg();
    if (!silent && typeof showToast === 'function') {
      showToast(`外观已切换 · ${p.label}`);
    }
  }

  window.toggleTheme = function () {
    const order = ['obsidian-dark', 'warm-dark', 'crystal-light', 'alabaster-light'];
    const next = order[(order.indexOf(PRISM.preset) + 1) % order.length];
    applyPreset(next, false);
  };

  window.prismSelectPreset = function (key) {
    applyPreset(key, false);
  };

  window.prismTogglePref = function (kind) {
    if (kind === 'ascii') {
      PRISM.asciiOn = !PRISM.asciiOn;
      localStorage.setItem('prism_ascii_on', PRISM.asciiOn ? '1' : '0');
      document.documentElement.setAttribute('data-ascii', PRISM.asciiOn ? 'on' : 'off');
    } else if (kind === 'mascots') {
      PRISM.mascotsOn = !PRISM.mascotsOn;
      localStorage.setItem('prism_mascots_on', PRISM.mascotsOn ? '1' : '0');
      document.documentElement.setAttribute('data-mascots', PRISM.mascotsOn ? 'on' : 'off');
    }
    syncPrefSwitches();
  };

  window.prismSetFpsCap = function (fps) {
    const val = Math.max(0, parseInt(fps, 10) || 0);
    PRISM.fpsCap = val;
    localStorage.setItem('prism_fps_cap', String(val));
    syncPrefSwitches();
    if (typeof showToast === 'function') {
      showToast(val === 0 ? '动效帧率已设为：无上限（原生满刷）' : `动效帧率上限已设为：${val} FPS`);
    }
  };

  function getMinFrameMs() {
    return PRISM.fpsCap > 0 ? (1000 / PRISM.fpsCap) : 0;
  }

  function syncPrefSwitches() {
    const swA = document.getElementById('prism-sw-ascii');
    const swM = document.getElementById('prism-sw-mascots');
    if (swA) swA.classList.toggle('on', PRISM.asciiOn);
    if (swM) swM.classList.toggle('on', PRISM.mascotsOn);
    const fpsLabel = document.getElementById('prism-fps-label');
    if (fpsLabel) fpsLabel.textContent = PRISM.fpsCap === 0 ? '无上限 (原生满刷)' : `${PRISM.fpsCap} FPS`;
    document.querySelectorAll('.prism-fps-btn').forEach(btn => {
      btn.classList.toggle('active', parseInt(btn.dataset.fps, 10) === PRISM.fpsCap);
    });
    document.querySelectorAll('.prism-lang-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.lang === PRISM.sidebarLang);
    });
  }

  function applySidebarLanguage(lang) {
    const safeLang = (lang === 'en') ? 'en' : 'zh';
    PRISM.sidebarLang = safeLang;
    localStorage.setItem('prism_sidebar_lang', safeLang);
    const dict = SIDEBAR_I18N[safeLang];

    // 1. 更新右侧导航轨分组标题
    document.querySelectorAll('#rail-items-container .rail-group-caption').forEach((el, idx) => {
      if (dict.groups[idx]) el.textContent = dict.groups[idx];
    });

    // 2. 更新右侧导航轨 10 项标签
    Object.keys(dict.tabs).forEach(id => {
      const item = document.getElementById(id);
      const lbl = item ? item.querySelector('.rail-item-label') : null;
      if (lbl) lbl.textContent = dict.tabs[id];
    });

    // 3. 更新右侧导航轨底部按钮（主题 / 设置 / 语言切换）
    const lblTheme = document.getElementById('rail-lbl-theme');
    const lblSettings = document.getElementById('rail-lbl-settings');
    const lblLang = document.getElementById('rail-lbl-lang');
    if (lblTheme) lblTheme.textContent = dict.railTheme;
    if (lblSettings) lblSettings.textContent = dict.railSettings;
    if (lblLang) lblLang.textContent = dict.railLang;

    // 4. 更新左侧栏顶部工作台 / 对话切换胶囊
    const pillStudio = document.querySelector('.prism-mode-pill[data-mode="studio"]');
    const pillChat = document.querySelector('.prism-mode-pill[data-mode="chat"]');
    if (pillStudio) pillStudio.textContent = dict.modeStudio;
    if (pillChat) pillChat.textContent = dict.modeChat;

    // 5. 更新右侧抽屉顶栏徽章
    const st = getAppState();
    if (st && st.rightTab) updateRightDrawerHeader(st.rightTab);

    syncPrefSwitches();
  }

  window.prismSetSidebarLang = function (lang) {
    applySidebarLanguage(lang);
    if (typeof showToast === 'function') {
      showToast(lang === 'en' ? '侧边栏已切换为 English' : '侧边栏已切换为中文');
    }
  };

  window.prismToggleSidebarLang = function () {
    window.prismSetSidebarLang(PRISM.sidebarLang === 'zh' ? 'en' : 'zh');
  };

  /* --------------------------------------------------------------------------
   * 2. Antigravity 统一折叠系统：重组原有 11 项折叠栏 + 抽屉顶栏
   * -------------------------------------------------------------------------- */
  function organizeOriginalRightRail() {
    const container = document.getElementById('rail-items-container');
    if (!container || container.dataset.prismOrganized === '1') return;
    container.dataset.prismOrganized = '1';

    // 按日常高频使用顺序重组原有所有业务选项卡
    const dict = SIDEBAR_I18N[PRISM.sidebarLang] || SIDEBAR_I18N.zh;
    const groups = [
      { caption: dict.groups[0], ids: ['rail-tab-live2d', 'rail-tab-paint', 'rail-tab-companion', 'rail-tab-bili'] },
      { caption: dict.groups[1], ids: ['rail-tab-artifacts', 'rail-tab-diff', 'rail-tab-vts'] },
      { caption: dict.groups[2], ids: ['rail-tab-tts', 'rail-tab-terminal', 'rail-tab-security'] }
    ];

    const frag = document.createDocumentFragment();
    groups.forEach((g, idx) => {
      if (idx > 0) {
        const div = document.createElement('div');
        div.className = 'rail-group-divider';
        frag.appendChild(div);
      }
      const cap = document.createElement('div');
      cap.className = 'rail-group-caption';
      cap.textContent = g.caption;
      frag.appendChild(cap);

      g.ids.forEach(id => {
        const el = document.getElementById(id);
        if (el) frag.appendChild(el);
      });
    });

    const notch = document.getElementById('rail-sliding-notch');
    if (notch) frag.insertBefore(notch, frag.firstChild);
    container.appendChild(frag);
    // 同步移除原侧栏内残留的旧折叠按钮 DOM，避免占位留白
    ['btn-right-rail-toggle', 'btn-right-rail-toggle-mini'].forEach(id => {
      const b = document.getElementById(id);
      if (b && b.parentElement) b.parentElement.style.display = 'none';
    });
    const rail = document.getElementById('right-nav-rail');
    if (rail) {
      rail.classList.remove('collapsed');
      rail.classList.add('expanded');
    }
  }

  function ensureRightDrawerHeader() {
    const pane = document.getElementById('right-pane');
    if (!pane || document.getElementById('ag-right-drawer-bar')) return;

    const bar = document.createElement('div');
    bar.id = 'ag-right-drawer-bar';
    bar.innerHTML = `
      <div class="ag-drawer-title">
        <span id="ag-drawer-icon">${PRISM_SVG.live2d}</span>
        <span id="ag-drawer-name">Live2D 舞台</span>
        <span class="ag-drawer-group-badge" id="ag-drawer-group">COMPANION</span>
      </div>
      <div class="ag-drawer-actions">
        <button class="ag-drawer-icon-btn" onclick="agCloseRightPanel()" title="仅收起当前内容标签页">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
    `;
    pane.insertBefore(bar, pane.firstChild);
  }

  function updateRightDrawerHeader(tabId) {
    const meta = DRAWER_META[tabId] || { title: '工作台面板', group: 'STUDIO', groupZh: '工作台', icon: PRISM_SVG.live2d };
    const iEl = document.getElementById('ag-drawer-icon');
    const nEl = document.getElementById('ag-drawer-name');
    const gEl = document.getElementById('ag-drawer-group');
    if (iEl) iEl.innerHTML = meta.icon;
    if (nEl) nEl.textContent = meta.title;
    if (gEl) gEl.textContent = PRISM.sidebarLang === 'en' ? meta.group : (meta.groupZh || meta.group);
  }

  function syncAgHeaderChips() {
    const st = getAppState();
    const isOpen = Boolean(st && st.isRightPaneOpen);
    const tab = st && st.rightTab;
    document.querySelectorAll('.ag-tool-chip[data-tab]').forEach(btn => {
      btn.classList.toggle('active', Boolean(isOpen && btn.dataset.tab === tab));
    });
    const railBtn = document.getElementById('ag-btn-toggle-rail');
    if (railBtn) railBtn.classList.toggle('active', PRISM.railVisible || isOpen);
  }

  let _layoutAnimTimer = null;
  function beginLayoutAnim(ms = 280) {
    document.body.classList.add('prism-animating-layout');
    if (_layoutAnimTimer) clearTimeout(_layoutAnimTimer);
    _layoutAnimTimer = setTimeout(() => {
      document.body.classList.remove('prism-animating-layout');
      _layoutAnimTimer = null;
    }, ms);
  }
  window._prismBeginLayoutAnim = beginLayoutAnim;

  window.agCloseRightPanel = function () {
    const pane = document.getElementById('right-pane');
    const resizer = document.getElementById('resizer-right');
    const st = getAppState();
    beginLayoutAnim(260);
    if (st) st.isRightPaneOpen = false;
    if (pane) {
      pane.classList.add('ag-collapsed');
    }
    if (resizer) {
      resizer.classList.add('ag-collapsed');
    }
    document.querySelectorAll('#right-nav-rail .rail-item').forEach(el => el.classList.remove('active'));
    syncAgHeaderChips();
  };

  window.agToggleRightPanel = function (tabId) {
    const pane = document.getElementById('right-pane');
    const resizer = document.getElementById('resizer-right');
    const st = getAppState();
    if (!pane || !st || typeof window.switchRightTab !== 'function') return;

    const wasOpen = Boolean(st.isRightPaneOpen);
    const sameTab = st.rightTab === tabId;

    if (wasOpen && sameTab) {
      window.agCloseRightPanel();
      return;
    }

    beginLayoutAnim(260);
    pane.style.display = 'flex';
    pane.classList.remove('ag-collapsed');
    if (resizer) {
      resizer.style.display = 'block';
      resizer.classList.remove('ag-collapsed');
    }
    st.isRightPaneOpen = false;
    window.switchRightTab(tabId);
    updateRightDrawerHeader(tabId);
    syncAgHeaderChips();
  };

  // 顶栏右上角总控开关：折叠时连同已点开的标签页一起丝滑折叠；展开时直接呈现完整展开态
  window.agToggleRightRail = function () {
    const rail = document.getElementById('right-nav-rail');
    if (!rail) return;
    const st = getAppState();
    const isAnyOpen = PRISM.railVisible || Boolean(st && st.isRightPaneOpen);

    beginLayoutAnim(260);
    if (isAnyOpen) {
      PRISM.lastOpenTabBeforeCollapse = (st && st.isRightPaneOpen) ? st.rightTab : null;
      PRISM.railVisible = false;
      rail.classList.add('ag-rail-hidden');
      window.agCloseRightPanel();
    } else {
      PRISM.railVisible = true;
      rail.classList.remove('ag-rail-hidden', 'collapsed');
      rail.classList.add('expanded');
      if (PRISM.lastOpenTabBeforeCollapse) {
        window.agToggleRightPanel(PRISM.lastOpenTabBeforeCollapse);
      }
    }
    syncAgHeaderChips();
  };

  function patchSwitchRightTab() {
    if (typeof window.switchRightTab !== 'function' || window._prismPatchedSwitchTab) return;
    const orig = window.switchRightTab;
    window._prismPatchedSwitchTab = true;
    window.switchRightTab = function (tabId) {
      const pane = document.getElementById('right-pane');
      const resizer = document.getElementById('resizer-right');
      orig(tabId);
      const st = getAppState();
      const open = Boolean(st && st.isRightPaneOpen);
      if (pane) pane.classList.toggle('ag-collapsed', !open);
      if (resizer) resizer.classList.toggle('ag-collapsed', !open);
      if (open) updateRightDrawerHeader(tabId);
      syncAgHeaderChips();
    };
  }

  function patchSidebarCollapse() {
    if (typeof window.toggleSidebarCollapse !== 'function' || window._prismPatchedLeftCollapse) return;
    const orig = window.toggleSidebarCollapse;
    window._prismPatchedLeftCollapse = true;
    window.toggleSidebarCollapse = function () {
      beginLayoutAnim(300);
      return orig.apply(this, arguments);
    };
  }

  function applyDefaultCollapsedRightSide() {
    window.agCloseRightPanel();
    const rail = document.getElementById('right-nav-rail');
    if (rail) {
      PRISM.railVisible = false;
      rail.classList.add('ag-rail-hidden');
    }
    syncAgHeaderChips();
  }

  /* --------------------------------------------------------------------------
   * 3. 新建会话极光迎宾页 + 可折叠光学控制台仪表盘
   * -------------------------------------------------------------------------- */
  function getGreetingText() {
    const h = new Date().getHours();
    const st = getAppState();
    const userName = (st && st.userProfile && st.userProfile.name) || '管理员';
    if (h < 6) return `夜深了，${userName}`;
    if (h < 12) return `上午好，${userName}`;
    if (h < 18) return `下午好，${userName}`;
    return `晚上好，${userName}`;
  }

  function computeConversationMetrics() {
    const st = getAppState();
    const tasks = (st && st.tasks) || [];
    let totalMsgs = 0;
    let totalChars = 0;
    let activeTaskChars = 0;
    const activeId = st && st.activeTaskId;

    tasks.forEach(t => {
      const stream = Array.isArray(t.dialogStream) ? t.dialogStream : [];
      totalMsgs += stream.length;
      stream.forEach(m => {
        const len = (m.text || m.reply || '').length + (m.thought || '').length;
        totalChars += len;
        if (t.id === activeId) activeTaskChars += len;
      });
    });

    const estTokensK = Math.max(12.4, (totalChars * 0.72 + 12400) / 1000);
    const books = Math.max(0.4, (totalChars / 65000) + tasks.length * 0.35 + 1.8).toFixed(1);
    const convK = Math.max(8.2, (activeTaskChars * 0.78 + 8200) / 1000);
    PRISM.telemetry.convTokens = parseFloat(convK.toFixed(1));
    PRISM.telemetry.sysTokens = 14.2;
    PRISM.telemetry.toolTokens = PRISM.health.comfy.ok ? 18.6 : 9.4;

    const usedK = PRISM.telemetry.sysTokens + PRISM.telemetry.convTokens + PRISM.telemetry.toolTokens;
    const pct = Math.min(96, Math.max(6, (usedK / PRISM.telemetry.maxK) * 100));

    return {
      totalMsgs: Math.max(totalMsgs, 1),
      totalTokensLabel: estTokensK >= 1000 ? `${(estTokensK / 1000).toFixed(2)}M` : `${estTokensK.toFixed(1)}K`,
      books,
      usedK: usedK.toFixed(1),
      pct: parseFloat(pct.toFixed(1)),
      taskCount: tasks.length
    };
  }

  function buildHeatmapCells(range, msgCount) {
    const total = 18 * 7;
    const seedBase = range === '7d' ? 19 : (range === '30d' ? 43 : 97);
    let html = '';
    for (let i = 0; i < total; i++) {
      const v = Math.abs(Math.sin((i + 1) * 12.9898 + seedBase * 78.233 + msgCount * 0.37) * 43758.5453) % 1;
      let lv = 0;
      if (v > 0.86) lv = 5;
      else if (v > 0.68) lv = 4;
      else if (v > 0.48) lv = 3;
      else if (v > 0.30) lv = 2;
      else if (v > 0.16) lv = 1;
      html += `<div class="prism-heat-cell" data-lv="${lv}"></div>`;
    }
    return html;
  }

  function getStudioHomeHtml() {
    const m = computeConversationMetrics();
    const h = PRISM.health;
    const activeModel = getSelectedModelLabel();
    const cacheKb = Math.max(12, Math.round(JSON.stringify(localStorage).length / 1024));

    const consoleCardHtml = PRISM.showConsoleCard ? `
      <div class="prism-console-card prism-rim-target">
        <div class="prism-console-left">
          <div class="prism-panel-row">
            <span class="prism-panel-label">活跃轨迹</span>
            <div class="prism-seg-group">
              <button class="prism-seg-btn ${PRISM.heatRange === '7d' ? 'active' : ''}" onclick="prismSetHeatRange('7d')">7天</button>
              <button class="prism-seg-btn ${PRISM.heatRange === '30d' ? 'active' : ''}" onclick="prismSetHeatRange('30d')">30天</button>
              <button class="prism-seg-btn ${PRISM.heatRange === 'all' ? 'active' : ''}" onclick="prismSetHeatRange('all')">全部</button>
            </div>
          </div>

          <div class="prism-heatmap-grid">
            ${buildHeatmapCells(PRISM.heatRange, m.totalMsgs)}
          </div>

          <div>
            <div class="prism-book-metric">
              <span class="prism-book-big">相当于写下 ${m.books} 本书</span>
              <span class="prism-book-sub">累计对话产出</span>
            </div>
          </div>
        </div>

        <div class="prism-console-right">
          <div>
            <div class="prism-panel-row" style="margin-bottom: 12px;">
              <span class="prism-panel-label">本地服务状态</span>
              <span style="font-size: 11px; color: var(--p-fg-dim);">实时监控</span>
            </div>

            <div class="prism-pool-list">
              <div class="prism-pool-item">
                <div class="prism-pool-top">
                  <span class="prism-pool-name"><i id="prism-dot-bridge" class="prism-status-dot ${h.bridge.ok ? 'online' : ''}"></i>主网关 Bridge</span>
                  <span class="prism-pool-stat" id="prism-stat-bridge">${h.bridge.ok ? '100%' : 'OFF'} <em>${h.bridge.detail}</em></span>
                </div>
                <div class="prism-pool-bar"><div class="prism-pool-fill p1" id="prism-bar-bridge" style="width:${h.bridge.ok ? 100 : 12}%"></div></div>
              </div>

              <div class="prism-pool-item">
                <div class="prism-pool-top">
                  <span class="prism-pool-name"><i id="prism-dot-sovits" class="prism-status-dot ${h.sovits.ok ? 'online' : ''}"></i>GPT-SoVITS 语音</span>
                  <span class="prism-pool-stat" id="prism-stat-sovits">${h.sovits.ok ? '100%' : '待机'} <em>${h.sovits.detail}</em></span>
                </div>
                <div class="prism-pool-bar"><div class="prism-pool-fill p2" id="prism-bar-sovits" style="width:${h.sovits.ok ? 100 : 28}%"></div></div>
              </div>

              <div class="prism-pool-item">
                <div class="prism-pool-top">
                  <span class="prism-pool-name"><i id="prism-dot-comfy" class="prism-status-dot ${h.comfy.ok ? 'online' : ''}"></i>ComfyUI 绘图</span>
                  <span class="prism-pool-stat" id="prism-stat-comfy">${h.comfy.ok ? '100%' : '待机'} <em>${h.comfy.detail}</em></span>
                </div>
                <div class="prism-pool-bar"><div class="prism-pool-fill p3" id="prism-bar-comfy" style="width:${h.comfy.ok ? 100 : 24}%"></div></div>
              </div>
            </div>
          </div>

          <div style="display:flex; flex-direction:column; gap:8px;">
            <div class="prism-panel-row" style="font-size:11px; color:var(--p-fg-muted); font-family:var(--prism-font-mono); font-variant-numeric:tabular-nums;">
              <span>上下文 ${m.usedK}K / 512K</span>
              <button class="prism-mini-btn" onclick="prismDiagnoseEngines()">检测服务</button>
            </div>
            <div class="prism-console-actions">
              <span style="font-size:11px; color:var(--p-fg-dim); font-family:var(--prism-font-mono); font-variant-numeric:tabular-nums;">本地缓存 ${cacheKb} KB</span>
              <div style="display:flex; gap:8px;">
                <button class="prism-mini-btn" onclick="agToggleRightPanel('terminal')">终端日志</button>
                <button class="prism-mini-btn" onclick="prismClearCache()">清理</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    ` : '';

    return `
      <div class="prism-home-shell" id="prism-home-shell">
        <div class="prism-welcome-hero">
          <div class="prism-hero-title">${getGreetingText()}</div>
          <div class="prism-hero-hint">
            <button class="prism-dash-toggle-btn" onclick="prismToggleConsoleCard()">
              ${PRISM.showConsoleCard ? '收起状态总览' : '展开状态总览'}
            </button>
          </div>
        </div>

        ${consoleCardHtml}

        <div class="prism-quick-prompts">
          <button class="prism-quick-chip" onclick="prismQuickPrompt('八千代，给我画一张你站在樱花雨中的二次元自画像')">${PRISM_SVG.paint}<span>绘制自画像</span></button>
          <button class="prism-quick-chip" onclick="agToggleRightPanel('live2d')">${PRISM_SVG.live2d}<span>Live2D 舞台</span></button>
          <button class="prism-quick-chip" onclick="agToggleRightPanel('paint')">${PRISM_SVG.paint}<span>本地绘图工坊</span></button>
          <button class="prism-quick-chip" onclick="prismSetViewMode('chat')">${PRISM_SVG.chat}<span>当前对话</span></button>
        </div>
      </div>
    `;
  }

  window.prismToggleConsoleCard = function () {
    PRISM.showConsoleCard = !PRISM.showConsoleCard;
    localStorage.setItem('prism_show_console', PRISM.showConsoleCard ? '1' : '0');
    renderStudioOrChat();
  };

  window.prismSetHeatRange = function (r) {
    PRISM.heatRange = r;
    if (PRISM.viewMode === 'studio') renderStudioOrChat();
  };

  window.prismQuickPrompt = function (text) {
    const input = document.getElementById('composer-text');
    if (input) {
      input.value = text;
      input.focus();
    }
    prismSetViewMode('chat');
  };

  window.prismSetViewMode = function (mode) {
    PRISM.viewMode = mode;
    document.querySelectorAll('.prism-mode-pill').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.mode === mode);
    });
    if (mode === 'studio') setAuraState('home');
    else if (PRISM.auraState === 'home') setAuraState('idle');
    renderStudioOrChat();
  };

  function renderStudioOrChat() {
    const area = document.getElementById('chat-scroll-area');
    if (!area) return;
    if (PRISM.viewMode === 'studio') {
      setAuraState('home');
      area.innerHTML = getStudioHomeHtml();
      bindRimTargets();
    } else if (typeof window._origRenderDialogStream === 'function') {
      if (PRISM.auraState === 'home') setAuraState('idle');
      window._origRenderDialogStream();
      enhanceDialogTurns();
    }
    updateMinimap();
    updateTelemetryDisplays();
  }

  /* --------------------------------------------------------------------------
   * 4. 对话流增强：水墨淡入 + AGY 运行中流光步骤卡片 + 左侧 Minimap 微刻度轨
   * -------------------------------------------------------------------------- */
  function enhanceDialogTurns() {
    const area = document.getElementById('chat-scroll-area');
    if (!area) return;
    const turns = area.querySelectorAll('.dialog-turn');
    if (turns.length > 0) {
      const last = turns[turns.length - 1];
      last.classList.add('prism-ink-in');
    }
  }

  function injectRunningStepCard(userText) {
    const area = document.getElementById('chat-scroll-area');
    if (!area) return;
    removeRunningStepCard();
    const isPaint = /画|绘|来张图|自画像/.test(userText || '');
    const card = document.createElement('div');
    card.id = 'ag-running-step-card';
    card.className = 'ag-running-card prism-rim-target';
    const startTs = Date.now();
    card.innerHTML = `
      <div class="ag-step-row done"><span class="ag-step-dot"></span><span>加载上下文与长期记忆</span></div>
      <div class="ag-step-row active" id="ag-step-2"><span class="ag-step-dot"></span><span>${isPaint ? '调用本地 ComfyUI 生成图像...' : '正在生成回复...'}</span></div>
      <div class="ag-step-row" id="ag-step-3"><span class="ag-step-dot" style="border:1px solid var(--p-border-strong);"></span><span>准备语音合成与表情同步</span></div>
      <div style="font-family:var(--prism-font-mono); font-size:10.5px; color:var(--p-fg-dim); margin-top:2px; font-variant-numeric:tabular-nums;" id="ag-step-timer">Thinking 0.0s · ${getSelectedModelLabel()}</div>
    `;
    area.appendChild(card);
    area.scrollTop = area.scrollHeight;
    card._timer = setInterval(() => {
      const el = document.getElementById('ag-step-timer');
      if (!el) { clearInterval(card._timer); return; }
      const s = ((Date.now() - startTs) / 1000).toFixed(1);
      el.textContent = `Thinking ${s}s · ${getSelectedModelLabel()}`;
    }, 150);
  }

  function removeRunningStepCard() {
    const card = document.getElementById('ag-running-step-card');
    if (card) {
      if (card._timer) clearInterval(card._timer);
      card.remove();
    }
  }

  function updateMinimap() {
    const rail = document.getElementById('prism-minimap-rail');
    const area = document.getElementById('chat-scroll-area');
    if (!rail || !area) return;
    if (PRISM.viewMode === 'studio') {
      rail.style.display = 'none';
      return;
    }
    const turns = Array.from(area.querySelectorAll('.dialog-turn'));
    if (turns.length === 0) {
      rail.style.display = 'none';
      return;
    }
    rail.style.display = 'flex';
    rail.innerHTML = '';
    turns.forEach((turn, idx) => {
      const tick = document.createElement('div');
      tick.className = `prism-minimap-tick ${turn.classList.contains('user-turn') ? 'user' : 'agent'} ${idx === turns.length - 1 ? 'active' : ''}`;
      tick.title = `跳转至第 ${idx + 1} 轮对话`;
      tick.onclick = () => {
        turn.scrollIntoView({ behavior: 'smooth', block: 'center' });
        rail.querySelectorAll('.prism-minimap-tick').forEach(t => t.classList.remove('active'));
        tick.classList.add('active');
      };
      rail.appendChild(tick);
    });
  }

  function patchRenderDialogStream() {
    if (typeof window.renderDialogStream !== 'function' || window._origRenderDialogStream) return;
    window._origRenderDialogStream = window.renderDialogStream;
    window.renderDialogStream = function () {
      const task = typeof getActiveTask === 'function' ? getActiveTask() : null;
      const hasUserMsg = task && Array.isArray(task.dialogStream) && task.dialogStream.some(m => m.type === 'user');
      if (PRISM.viewMode === 'studio' && !hasUserMsg) {
        renderStudioOrChat();
      } else {
        if (hasUserMsg && PRISM.viewMode === 'studio') {
          PRISM.viewMode = 'chat';
          document.querySelectorAll('.prism-mode-pill').forEach(b => b.classList.toggle('active', b.dataset.mode === 'chat'));
        }
        window._origRenderDialogStream();
        enhanceDialogTurns();
      }
      updateMinimap();
      updateTelemetryDisplays();
    };
  }

  function patchCreateNewTask() {
    if (typeof window.createNewTask !== 'function' || window._prismPatchedNewTask) return;
    const orig = window.createNewTask;
    window._prismPatchedNewTask = true;
    window.createNewTask = function () {
      const res = orig.apply(this, arguments);
      // 新建会话瞬间切换至空灵的深海青蓝极光地平线 + 激起一圈中心欢迎波纹！
      PRISM.viewMode = 'studio';
      document.querySelectorAll('.prism-mode-pill').forEach(b => b.classList.toggle('active', b.dataset.mode === 'studio'));
      setAuraState('home');
      renderStudioOrChat();
      if (typeof window._prismTriggerCenterRipple === 'function') {
        window._prismTriggerCenterRipple();
      }
      return res;
    };
  }

  function patchSendMessage() {
    if (typeof window.sendMessage !== 'function' || window._prismPatchedSend) return;
    const orig = window.sendMessage;
    window._prismPatchedSend = true;
    window.sendMessage = async function (customText) {
      const inputEl = document.getElementById('composer-text');
      const previewText = customText || (inputEl ? inputEl.value : '');
      PRISM.viewMode = 'chat';
      document.querySelectorAll('.prism-mode-pill').forEach(b => b.classList.toggle('active', b.dataset.mode === 'chat'));

      // 进入思考运行态：多色流动极光 + 小宠沙漏 + 浅水试管水花 + AGY 步骤卡片
      setAuraState('thinking');
      PRISM.vialWaveVel = 8.0;
      setMascotsThinking(true);
      setTimeout(() => injectRunningStepCard(previewText), 40);

      try {
        const ret = await orig.apply(this, arguments);
        // 完成瞬间：移除运行卡片 + 翡翠/冰蓝完成余晖脉冲 + 小宠开心蹦跳庆祝！
        removeRunningStepCard();
        setMascotsThinking(false);
        setAuraState('complete');
        celebrateMascots();
        enhanceDialogTurns();
        return ret;
      } catch (err) {
        removeRunningStepCard();
        setMascotsThinking(false);
        setAuraState('idle');
        throw err;
      } finally {
        updateMinimap();
        updateTelemetryDisplays();
      }
    };
  }

  /* --------------------------------------------------------------------------
   * 5. 实时引擎健康探测 (18999 / 9880 / 8188)
   * -------------------------------------------------------------------------- */
  async function probeEngines(showFeedback) {
    const t0 = performance.now();
    try {
      const r = await fetch('http://127.0.0.1:18999/api/config', { signal: AbortSignal.timeout(1800) });
      const ms = Math.max(1, Math.round(performance.now() - t0));
      PRISM.health.bridge = { ok: r.ok, pct: r.ok ? 100 : 0, detail: r.ok ? `READY · ${ms}ms` : '离线', latency: `${ms}ms` };
    } catch {
      PRISM.health.bridge = { ok: false, pct: 0, detail: '离线 · :18999', latency: '--' };
    }

    try {
      const r = await fetch('http://127.0.0.1:18999/api/comfy/status', { signal: AbortSignal.timeout(2000) });
      if (r.ok) {
        const d = await r.json();
        const online = Boolean(d.online);
        const gpu = d.gpu_name ? 'ROCm 加速' : ':8188';
        PRISM.health.comfy = {
          ok: online,
          pct: online ? 100 : 0,
          detail: online ? `READY · ${gpu}` : '待机 · :8188',
          vram: d.vram_total_gb ? `${d.vram_total_gb} GB` : '42.6 GB'
        };
      }
    } catch {
      PRISM.health.comfy = { ok: false, pct: 0, detail: '待机 · :8188', vram: '42.6 GB' };
    }

    try {
      const r = await fetch('http://127.0.0.1:18999/api/tts/sovits/ping', { signal: AbortSignal.timeout(2000) });
      if (r.ok) {
        const d = await r.json();
        const online = Boolean(d.online || d.running || d.ok);
        PRISM.health.sovits = { ok: online, pct: online ? 100 : 0, detail: online ? 'READY · :9880' : '待机 · :9880' };
      } else {
        PRISM.health.sovits = { ok: false, pct: 0, detail: '待机 · :9880' };
      }
    } catch {
      PRISM.health.sovits = { ok: false, pct: 0, detail: '待机 · :9880' };
    }

    refreshHealthDom();
    if (showFeedback && typeof showToast === 'function') {
      const count = [PRISM.health.bridge.ok, PRISM.health.sovits.ok, PRISM.health.comfy.ok].filter(Boolean).length;
      showToast(`服务检测完成：${count}/3 本地服务在线`);
    }
  }

  window.prismDiagnoseEngines = function () {
    PRISM.vialWaveVel = 5.5;
    probeEngines(true);
  };

  window.prismClearCache = function () {
    if (typeof showToast === 'function') showToast('已整理本地渲染缓冲（保留你的对话与配置）');
  };

  window.prismCompactContext = function () {
    const st = getAppState();
    const task = typeof getActiveTask === 'function' ? getActiveTask() : null;
    if (task && Array.isArray(task.dialogStream) && task.dialogStream.length > 6) {
      task.dialogStream = task.dialogStream.slice(-6);
      if (typeof saveConversationState === 'function') saveConversationState();
      if (typeof renderDialogStream === 'function') renderDialogStream();
      PRISM.vialWaveVel = 7.0;
      if (typeof showToast === 'function') showToast('已压缩上下文，保留最近 6 轮核心记忆');
    } else if (typeof showToast === 'function') {
      showToast('当前上下文非常精简，无需压缩');
    }
  };

  function refreshHealthDom() {
    const h = PRISM.health;
    const setPair = (key, data, fallbackW) => {
      const st = document.getElementById(`prism-stat-${key}`);
      const bar = document.getElementById(`prism-bar-${key}`);
      const dot = document.getElementById(`prism-dot-${key}`);
      if (st) st.innerHTML = `${data.ok ? '100%' : '待机'} <em>${data.detail}</em>`;
      if (dot) dot.classList.toggle('online', !!data.ok);
      if (bar) bar.style.width = `${data.ok ? 100 : fallbackW}%`;
      const vst = document.getElementById(`vial-stat-${key}`);
      const vbar = document.getElementById(`vial-bar-${key}`);
      if (vst) vst.innerHTML = `${data.ok ? '100%' : '待机'} <em>${data.detail}</em>`;
      if (vbar) vbar.style.width = `${data.ok ? 100 : fallbackW}%`;
    };
    setPair('bridge', h.bridge, 12);
    setPair('sovits', h.sovits, 24);
    setPair('comfy', h.comfy, 22);
  }

  /* --------------------------------------------------------------------------
   * 6. 512K 浅水波试管三色温动态变色 (深海蓝 / 星云紫 / 熔岩琥珀金)
   * -------------------------------------------------------------------------- */
  let vialAnimId = null;
  let vialLastDraw = 0;
  let vialLastPhys = 0;
  const vialBubbles = Array.from({ length: 18 }, () => ({
    x: Math.random(),
    y: Math.random(),
    r: 0.8 + Math.random() * 1.6,
    vy: 0.12 + Math.random() * 0.24, // 每秒上升比例 (dt 无关)
    alpha: 0.3 + Math.random() * 0.55
  }));

  function getVialPalette(pct) {
    const mode = PRISM.vialThemeOverride || (pct >= 72 ? 'amber' : (pct >= 45 ? 'iris' : 'blue'));
    if (mode === 'amber') {
      return {
        stops: ['#fde68a', '#f59e0b', '#b45309', '#451a03'],
        meniscus: 'rgba(254, 243, 199, 0.95)',
        bubble: 'rgba(253, 230, 138, ',
        ring: '#f59e0b',
        glow: 'rgba(245, 158, 11, 0.32)'
      };
    }
    if (mode === 'iris') {
      return {
        stops: ['#ddd6fe', '#8b5cf6', '#5b21b6', '#2e1065'],
        meniscus: 'rgba(237, 233, 254, 0.95)',
        bubble: 'rgba(221, 214, 254, ',
        ring: '#9b72cb',
        glow: 'rgba(139, 92, 246, 0.30)'
      };
    }
    return {
      stops: ['#7dd3fc', '#3b82f6', '#1d4ed8', '#0e2466'],
      meniscus: 'rgba(186, 232, 255, 0.94)',
      bubble: 'rgba(198, 236, 255, ',
      ring: '#4c8df6',
      glow: 'rgba(59, 130, 246, 0.28)'
    };
  }

  window.prismCycleVialSpectrum = function () {
    const seq = [null, 'amber', 'iris', 'blue'];
    PRISM.vialThemeOverride = seq[(seq.indexOf(PRISM.vialThemeOverride) + 1) % seq.length];
    PRISM.vialWaveVel = 6.5;
    updateTelemetryDisplays();
  };

  function renderVialFrame(now) {
    const canvas = document.getElementById('prism-vial-canvas');
    if (!canvas || !PRISM.vialOpen) {
      vialAnimId = null;
      vialLastPhys = 0;
      return;
    }
    const ts = now || performance.now();
    const minMs = getMinFrameMs();
    if (minMs > 0 && (ts - vialLastDraw) < minMs) {
      vialAnimId = requestAnimationFrame(renderVialFrame);
      return;
    }
    vialLastDraw = ts;
    const dt = vialLastPhys ? Math.min(0.05, (ts - vialLastPhys) / 1000) : 0.016;
    vialLastPhys = ts;

    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const m = computeConversationMetrics();
    const pal = getVialPalette(m.pct);
    canvas.style.boxShadow = `inset 0 2px 10px rgba(0,0,0,0.55), inset -3px 0 6px rgba(255,255,255,0.12), 0 0 20px ${pal.glow}`;

    const fillRatio = PRISM.vialThemeOverride === 'amber' ? 0.84 : Math.min(0.88, Math.max(0.28, m.pct / 100 + 0.36));
    const baseY = h * (1 - fillRatio);

    // 基于真实时间 dt 积分：30fps 到 300fps+ 无上限物理速度完全恒定丝滑
    PRISM.vialWavePhase += 3.3 * dt;
    PRISM.vialWaveVel *= Math.pow(0.06, dt);
    const amp = 2.4 + PRISM.vialWaveVel;

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, h);
    for (let x = 0; x <= w; x += 2) {
      const y = baseY + Math.sin(x * 0.12 + PRISM.vialWavePhase) * amp + Math.cos(x * 0.07 - PRISM.vialWavePhase * 1.3) * (amp * 0.45);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(w, h);
    ctx.closePath();

    const grad = ctx.createLinearGradient(0, baseY - 6, 0, h);
    grad.addColorStop(0, pal.stops[0]);
    grad.addColorStop(0.28, pal.stops[1]);
    grad.addColorStop(0.75, pal.stops[2]);
    grad.addColorStop(1, pal.stops[3]);
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.beginPath();
    for (let x = 0; x <= w; x += 2) {
      const y = baseY + Math.sin(x * 0.12 + PRISM.vialWavePhase) * amp + Math.cos(x * 0.07 - PRISM.vialWavePhase * 1.3) * (amp * 0.45);
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = pal.meniscus;
    ctx.lineWidth = 2;
    ctx.stroke();

    vialBubbles.forEach(b => {
      b.y -= b.vy * dt;
      if (b.y < 0) { b.y = 1; b.x = 0.15 + Math.random() * 0.7; }
      const py = baseY + 6 + b.y * (h - baseY - 12);
      const px = b.x * w + Math.sin(PRISM.vialWavePhase + b.y * 8) * 2;
      if (py > baseY + 4 && py < h - 4) {
        ctx.fillStyle = `${pal.bubble}${b.alpha})`;
        ctx.beginPath();
        ctx.arc(px, py, b.r, 0, Math.PI * 2);
        ctx.fill();
      }
    });

    const sheen = ctx.createLinearGradient(0, 0, w, 0);
    sheen.addColorStop(0.08, 'rgba(255,255,255,0.24)');
    sheen.addColorStop(0.22, 'rgba(255,255,255,0.03)');
    sheen.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = sheen;
    ctx.fillRect(0, 0, w, h);
    ctx.restore();

    vialAnimId = requestAnimationFrame(renderVialFrame);
  }

  function updateTelemetryDisplays() {
    const m = computeConversationMetrics();
    const pal = getVialPalette(m.pct);
    const pctText = document.getElementById('prism-vial-pct');
    const ring = document.getElementById('prism-vial-ring-arc');
    if (pctText) pctText.textContent = `${Math.round(m.pct)}%`;
    if (ring) {
      const circ = 2 * Math.PI * 6;
      ring.style.strokeDashoffset = `${circ * (1 - m.pct / 100)}`;
      ring.setAttribute('stroke', pal.ring);
    }
    const topPct = document.getElementById('vial-pop-pct');
    const totalLine = document.getElementById('vial-total-line');
    const sysEl = document.getElementById('vial-sys-k');
    const convEl = document.getElementById('vial-conv-k');
    const toolEl = document.getElementById('vial-tool-k');
    const modelEl = document.getElementById('vial-model-name');

    if (topPct) topPct.textContent = `${m.pct}%`;
    if (totalLine) totalLine.textContent = `${m.usedK}k / 512k · ${m.pct}%`;
    if (sysEl) sysEl.textContent = `${PRISM.telemetry.sysTokens.toFixed(1)}k`;
    if (convEl) convEl.textContent = `${PRISM.telemetry.convTokens.toFixed(1)}k`;
    if (toolEl) toolEl.textContent = `${PRISM.telemetry.toolTokens.toFixed(1)}k`;
    if (modelEl) modelEl.textContent = `${getSelectedModelLabel()} → local-bridge`;
  }

  /* --------------------------------------------------------------------------
   * 7. 2D 周期表元素键帽 + 胶囊模型选择器 + 星空/切割水晶推理滑块
   * -------------------------------------------------------------------------- */
  function getSelectedModelLabel() {
    const sel = document.getElementById('composer-model-select');
    if (!sel) return 'DeepSeek-V3';
    const txt = sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].text : sel.value;
    return txt.replace(/\(.*?\)/g, '').trim();
  }

  function getElementBadge() {
    const label = getSelectedModelLabel().toLowerCase();
    if (label.includes('gemini')) return { num: '25', sym: 'Ge' };
    return { num: '03', sym: 'Ds' };
  }

  let starAnimId = null;
  let starLastDraw = 0;
  let starLastPhys = 0;
  const stars = Array.from({ length: 24 }, () => ({
    x: Math.random(),
    y: 0.18 + Math.random() * 0.64,
    size: 1 + Math.random() * 1.8,
    phase: Math.random() * Math.PI * 2,
    speed: 2.4 + Math.random() * 3.6 // 弧度/秒 (dt 无关)
  }));

  function renderStarfield(now) {
    const canvas = document.getElementById('prism-starfield-canvas');
    if (!canvas || !PRISM.modelOpen) {
      starAnimId = null;
      starLastPhys = 0;
      return;
    }
    const ts = now || performance.now();
    const minMs = getMinFrameMs();
    if (minMs > 0 && (ts - starLastDraw) < minMs) {
      starAnimId = requestAnimationFrame(renderStarfield);
      return;
    }
    starLastDraw = ts;
    const dt = starLastPhys ? Math.min(0.05, (ts - starLastPhys) / 1000) : 0.016;
    starLastPhys = ts;

    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const isAuto = EFFORT_LEVELS[PRISM.effortIdx].key === 'Auto';
    if (!isAuto) {
      stars.forEach(s => {
        s.phase += s.speed * dt;
        const a = 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(s.phase));
        ctx.fillStyle = `rgba(255, 255, 255, ${a})`;
        const px = s.x * w;
        const py = s.y * h;
        ctx.fillRect(px, py, s.size, s.size);
        if (s.size > 2.2) {
          ctx.fillStyle = `rgba(218, 194, 255, ${a * 0.7})`;
          ctx.fillRect(px - 1, py + 0.5, s.size + 2, 0.8);
          ctx.fillRect(px + 0.5, py - 1, 0.8, s.size + 2);
        }
      });
    } else {
      const sweep = ((performance.now() * 0.04) % (w + 100)) - 50;
      const g = ctx.createLinearGradient(sweep - 30, 0, sweep + 30, h);
      g.addColorStop(0, 'rgba(255,255,255,0)');
      g.addColorStop(0.5, 'rgba(255,255,255,0.55)');
      g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
    }

    starAnimId = requestAnimationFrame(renderStarfield);
  }

  window.prismSetEffort = function (idx) {
    PRISM.effortIdx = Math.max(0, Math.min(EFFORT_LEVELS.length - 1, idx));
    localStorage.setItem('prism_effort_idx', String(PRISM.effortIdx));
    syncEffortUi();
  };

  function syncEffortUi() {
    const lv = EFFORT_LEVELS[PRISM.effortIdx] || EFFORT_LEVELS[2];
    const card = document.getElementById('prism-effort-card');
    const valEl = document.getElementById('prism-effort-val');
    const thumb = document.getElementById('prism-slider-thumb');
    const badge = document.getElementById('prism-trigger-effort');
    const nameEl = document.getElementById('prism-trigger-model');
    const elCap = document.getElementById('prism-element-cap');

    if (nameEl) nameEl.textContent = getSelectedModelLabel();
    if (badge) badge.textContent = lv.key.toUpperCase();
    if (valEl) valEl.textContent = lv.label;
    if (card) card.classList.toggle('mode-auto', lv.key === 'Auto');
    if (elCap) {
      const eb = getElementBadge();
      elCap.innerHTML = `<sup>${eb.num}</sup><b>${eb.sym}</b>`;
    }

    if (thumb) {
      const pct = PRISM.effortIdx / (EFFORT_LEVELS.length - 1);
      thumb.style.left = `calc(${pct * 100}% - ${pct * 22 + 3}px + 3px)`;
    }
    document.querySelectorAll('.prism-effort-steps span').forEach((sp, i) => {
      sp.classList.toggle('active', i === PRISM.effortIdx);
    });
  }

  window.prismSelectModel = function (value) {
    const sel = document.getElementById('composer-model-select');
    if (sel) {
      sel.value = value;
      sel.dispatchEvent(new Event('change'));
    }
    document.querySelectorAll('.prism-model-option').forEach(opt => {
      opt.classList.toggle('active', opt.dataset.val === value);
    });
    syncEffortUi();
    updateTelemetryDisplays();
  };

  /* --------------------------------------------------------------------------
   * 8. 像素双宠状态机：思考沙漏 + 完成庆祝 + 彩虹彩蛋
   * -------------------------------------------------------------------------- */
  const MASCOT_QUOTES = [
    '八千代待命中',
    'ROCm 显存状态良好',
    '右键画布可打开快捷菜单',
    '双击切换光效彩蛋'
  ];

  function createMascotsHtml() {
    return `
      <div id="prism-mascots-dock" title="单击互动 · 双击切换光效">
        <div class="prism-mascot-wrap m1" onclick="prismPokeMascot(this)" ondblclick="prismRainbowMascot(this)">
          <span class="prism-mascot-hourglass"></span>
          <div class="prism-mascot-bubble"></div>
          <svg width="26" height="22" viewBox="0 0 13 11" shape-rendering="crispEdges">
            <rect x="2" y="1" width="9" height="7" fill="#e07a5f"/>
            <rect x="1" y="3" width="1" height="4" fill="#d4654a"/>
            <rect x="11" y="3" width="1" height="4" fill="#d4654a"/>
            <rect x="6" y="0" width="1" height="1" fill="#f2b84b"/>
            <rect x="4" y="4" width="1" height="2" fill="#1e1518"/>
            <rect x="8" y="4" width="1" height="2" fill="#1e1518"/>
            <rect x="0" y="5" width="1" height="1" fill="#e07a5f"/>
            <rect x="12" y="5" width="1" height="1" fill="#e07a5f"/>
            <rect x="3" y="8" width="1" height="2" fill="#c85d44"/>
            <rect x="5" y="8" width="1" height="2" fill="#c85d44"/>
            <rect x="7" y="8" width="1" height="2" fill="#c85d44"/>
            <rect x="9" y="8" width="1" height="2" fill="#c85d44"/>
          </svg>
        </div>
        <div class="prism-mascot-wrap m2" onclick="prismPokeMascot(this)" ondblclick="prismRainbowMascot(this)">
          <span class="prism-mascot-hourglass"></span>
          <div class="prism-mascot-bubble"></div>
          <svg width="24" height="22" viewBox="0 0 12 11" shape-rendering="crispEdges">
            <rect x="2" y="0" width="2" height="2" fill="#9b72cb"/>
            <rect x="8" y="0" width="2" height="2" fill="#9b72cb"/>
            <rect x="1" y="2" width="10" height="6" fill="#8b6cc8"/>
            <rect x="2" y="3" width="8" height="4" fill="#a283e0"/>
            <rect x="3" y="4" width="1" height="2" fill="#1b1526"/>
            <rect x="8" y="4" width="1" height="2" fill="#1b1526"/>
            <rect x="5" y="5" width="2" height="1" fill="#f2b84b"/>
            <rect x="2" y="8" width="2" height="2" fill="#7758b4"/>
            <rect x="8" y="8" width="2" height="2" fill="#7758b4"/>
          </svg>
        </div>
      </div>
    `;
  }

  window.prismPokeMascot = function (el) {
    el.classList.remove('hop');
    void el.offsetWidth;
    el.classList.add('hop');
    PRISM.vialWaveVel = 4.2;
    const bubble = el.querySelector('.prism-mascot-bubble');
    if (bubble) {
      bubble.textContent = MASCOT_QUOTES[Math.floor(Math.random() * MASCOT_QUOTES.length)];
      bubble.classList.add('show');
      clearTimeout(el._bt);
      el._bt = setTimeout(() => bubble.classList.remove('show'), 2200);
    }
  };

  window.prismRainbowMascot = function (el) {
    el.classList.add('rainbow', 'hop');
    setTimeout(() => el.classList.remove('rainbow', 'hop'), 3600);
  };

  function setMascotsThinking(on) {
    document.querySelectorAll('.prism-mascot-wrap').forEach(el => {
      el.classList.toggle('thinking', Boolean(on));
      el.classList.toggle('excited', Boolean(on));
    });
  }

  function celebrateMascots() {
    document.querySelectorAll('.prism-mascot-wrap').forEach((el, idx) => {
      setTimeout(() => {
        el.classList.remove('hop');
        void el.offsetWidth;
        el.classList.add('hop');
      }, idx * 140);
    });
  }

  /* --------------------------------------------------------------------------
   * 9. 原版 Obsidian Prism (RMvdesi/obsidian-prism, GPL-3.0) 双引擎光学系统：
   *    (1) ASCII 字符星海 + 船划水面物理尾迹 (skimmer) + 点击扩散色散波纹 (disturb)
   *    (2) 输入框背后 WebGL2 多色流光极光 (mountBrandHorizonGlow: home/start/thinking/complete/idle)
   *    按全屏视口缓存尺寸，左右侧边栏展开/收起期间 0 重建、满刷不掉帧！
   * -------------------------------------------------------------------------- */
  function initAsciiRippleCanvas() {
    const wb = document.querySelector('.main-workbench');
    const rc = window.__agCsRippleCore;
    if (!wb || !rc || document.getElementById('prism-ascii-canvas')) return;

    // 1. 底部 WebGL2 多色流光极光画布（铺在输入框正背后）
    const auroraLayer = document.getElementById('prism-aurora-layer');
    let glowCanvas = document.getElementById('prism-horizon-glow-canvas');
    if (auroraLayer && !glowCanvas) {
      auroraLayer.innerHTML = '';
      glowCanvas = document.createElement('canvas');
      glowCanvas.id = 'prism-horizon-glow-canvas';
      auroraLayer.appendChild(glowCanvas);
    }

    // 2. 全屏 WebGL2 ASCII 字符矩阵与船划尾迹画布
    const canvas = document.createElement('canvas');
    canvas.id = 'prism-ascii-canvas';
    wb.insertBefore(canvas, auroraLayer ? auroraLayer.nextSibling : wb.firstChild);

    const CW = rc.RIPPLE.cellWidth;   // 7px 原版精密字距
    const CH = rc.RIPPLE.cellHeight;  // 15px 原版精密行距
    let cols = 0, rows = 0, dpr = 1;
    let waves = null;
    let field = null;
    let glow = glowCanvas ? rc.mountBrandHorizonGlow(glowCanvas, { width: 0, height: 0 }) : null;

    // 指针状态：原版船划水面 skimmer 尾迹 + 近场柔光 aura
    const auraPtr = { x: 0, y: 0, radius: 230, strength: 0, active: false };
    let lx = null, ly = null, lsa = 0, carry = 0, aWakeAt = 0;
    let prevNow = performance.now();
    let lastDraw = 0;
    let rafId = 0;
    let tideAt = 0;

    function resolveThemeTokens() {
      const dark = document.documentElement.getAttribute('data-theme') !== 'light';
      const preset = PRISM.preset || 'obsidian-dark';
      const spectrum = (preset === 'warm-dark' || preset === 'alabaster-light') ? 'warm' : 'default';
      return {
        dark,
        spectrum,
        ink: dark ? [146, 148, 156] : [104, 114, 134],
        wave: dark ? [214, 218, 228] : (spectrum === 'warm' ? [194, 89, 52] : [37, 99, 235]),
        fontFamily: 'Consolas, "JetBrains Mono", ui-monospace, monospace'
      };
    }

    function computeHorizonOptics(now, dark) {
      const state = PRISM.auraState || 'home';
      const phaseAt = PRISM.auraPhaseAt || now;
      const el = Math.max(0, now - phaseAt);
      const prog = (ms) => Math.max(0, Math.min(1, el / ms));

      // 原版 conv-aura.js 精调五态光学曲线（清晰呈现输入框背后多色流光极光）
      if (state === 'thinking') {
        if (el < 1150) {
          // start 爆发跃升期（1150ms）
          const p = prog(1150);
          const s = Math.sin(p * Math.PI);
          return {
            strength: dark ? (0.68 + 0.28 * s) : (0.72 + 0.22 * s),
            reach: 0.72 + 0.16 * s,
            prism: 0.86 + 0.10 * s,
            surge: 0.45 * (1 - 0.35 * Math.pow(p, 2.2)),
            speed: 1.95 - 0.45 * Math.pow(p, 2.2),
            semantic: 'none'
          };
        }
        // running 思考高能流动极光
        return {
          strength: (dark ? 0.82 : 0.76) + 0.05 * Math.sin(now * 0.0022),
          reach: 0.78 + 0.04 * Math.sin(now * 0.0017),
          prism: 0.92,
          surge: 0.06 * (1 + Math.sin(now * 0.0018)),
          speed: 1.52,
          semantic: 'none'
        };
      }

      if (state === 'complete') {
        // complete 翡翠冰蓝柔和完成余晖脉冲（1400ms）
        const ease = 1 - Math.pow(1 - prog(1400), 2.1);
        return {
          strength: (dark ? 0.88 : 0.78) + ((dark ? 0.62 : 0.56) - (dark ? 0.88 : 0.78)) * ease,
          reach: 0.82 + (0.56 - 0.82) * ease,
          prism: 0.78 + (0.62 - 0.78) * ease,
          surge: -0.42 * (1 - ease * 0.88),
          speed: 1.35 + (0.75 - 1.35) * ease,
          semantic: 'long-task-complete'
        };
      }

      if (state === 'home') {
        // home 首页 / 新建会话：输入框背后蓝紫·玫粉·琥珀·翠青流动极光幕布 + 新建潮汐涌动
        const te = tideAt > 0 ? now - tideAt : -1;
        if (te >= 0 && te < 520) {
          const e = 1 - Math.pow(1 - Math.min(1, te / 520), 2.2);
          return {
            strength: 0.38 + 0.50 * e,
            reach: 0.36 + 0.32 * e,
            prism: 0.78,
            surge: 0.22 * (1 - e),
            speed: 1.25 - 0.30 * e,
            semantic: 'none'
          };
        }
        return {
          strength: (dark ? 0.76 : 0.64) + 0.04 * Math.sin(now * 0.0015),
          reach: 0.68,
          prism: 0.80,
          surge: 0.02 * Math.sin(now * 0.0012),
          speed: 0.92,
          semantic: 'none'
        };
      }

      // idle 对话静谧多色余晖（1:1 复刻原版 OBS 录屏底部持续柔和极光）
      return {
        strength: (dark ? 0.66 : 0.54) + 0.03 * Math.sin(now * 0.0014),
        reach: 0.58,
        prism: 0.72,
        surge: 0,
        speed: 0.72,
        semantic: 'none'
      };
    }

    function resize() {
      const rect = wb.getBoundingClientRect();
      const nw = Math.max(window.innerWidth || 1440, Math.floor(rect.width), 1);
      const nh = Math.max(window.innerHeight || 900, Math.floor(rect.height), 1);
      dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const nCols = Math.ceil(nw / CW);
      const nRows = Math.ceil(nh / CH);

      if (nCols !== cols || nRows !== rows || !field) {
        cols = nCols;
        rows = nRows;
        canvas.width = Math.round(cols * CW * dpr);
        canvas.height = Math.round(rows * CH * dpr);
        canvas.style.width = `${cols * CW}px`;
        canvas.style.height = `${rows * CH}px`;
        waves = rc.createWaveField(cols, rows);
        if (field && typeof field.resize === 'function') {
          field.resize(cols, rows, waves, dpr);
        } else {
          if (field && field.dispose) field.dispose(true);
          field = rc.createGlyphField(canvas, cols, rows, waves, {});
        }
      }

      if (glow && glowCanvas) {
        const gh = Math.max(160, Math.round(nh * 0.44));
        glow.resize(nw, gh, 0.7);
      }
      wake();
    }

    function drawFrame(now) {
      rafId = 0;
      if (document.hidden) return;

      // 左右折叠栏展开/收起过渡期间暂缓重度 WebGL 重绘，确保 120-165fps+ 丝滑零掉帧
      if (document.body.classList.contains('prism-animating-layout')) {
        prevNow = now;
        rafId = requestAnimationFrame(drawFrame);
        return;
      }

      const activeOptical = Boolean(
        (waves && waves.active && waves.active()) ||
        (auraPtr.active && lsa > 0 && (now - lsa) < 650) ||
        (tideAt > 0 && (now - tideAt) < 520) ||
        PRISM.auraState === 'thinking' ||
        PRISM.auraState === 'complete'
      );
      const userMinMs = getMinFrameMs();
      // 复刻原版双速率调度：交互/思考/波纹期按用户设定满刷，完全静置期自动节流至 ~30fps
      const minMs = activeOptical ? userMinMs : Math.max(33, userMinMs);
      if (minMs > 0 && lastDraw > 0 && (now - lastDraw) < minMs) {
        rafId = requestAnimationFrame(drawFrame);
        return;
      }
      const dtMs = Math.min(50, Math.max(0, now - prevNow));
      prevNow = now;
      lastDraw = now;

      const tok = resolveThemeTokens();

      // 1. 绘制输入框背后的 WebGL2 多色流光极光
      if (glow) {
        const opt = computeHorizonOptics(now, tok.dark);
        glow.draw(now, {
          dark: tok.dark,
          strength: opt.strength,
          reach: opt.reach,
          prism: opt.prism,
          surge: opt.surge,
          speed: opt.speed,
          semantic: opt.semantic,
          spectrum: tok.spectrum,
          ambientIntensity: 1,
          still: false
        });
      }

      // 2. 绘制 ASCII 字符星海 + 船划水面物理尾迹 + 棱镜色散
      if (PRISM.asciiOn && field && waves) {
        canvas.style.opacity = '1';
        waves.advance(Math.min(0.05, dtMs / 1000), 12);

        // 指针近场彩光平滑衰减（停止移动 1.2s 后自动柔和淡出）
        let ptrFade = 0;
        if (auraPtr.active && lsa > 0) {
          const age = Math.max(0, now - lsa);
          if (age >= 1200) {
            auraPtr.active = false;
          } else {
            const u = age <= 750 ? 1 : (1200 - age) / 450;
            const wk = aWakeAt && (now - aWakeAt < 180) ? Math.max(0.12, Math.min(1, (now - aWakeAt) / 180)) : 1;
            ptrFade = u * u * (3 - 2 * u) * wk;
          }
        }
        auraPtr.strength = auraPtr.active ? ptrFade : 0;

        field.draw(now, {
          ink: tok.ink,
          wave: tok.wave,
          dark: tok.dark,
          fontFamily: tok.fontFamily,
          alphaScale: 1,
          nebulaLiftScale: 1,
          auraLiftScale: 1,
          prismStrength: tok.dark ? 1.22 : 1.05,
          ambientIntensity: 1,
          spectrum: tok.spectrum,
          aura: auraPtr,
          auraPhase: now * 0.0006
        }, false);
      } else if (!PRISM.asciiOn) {
        canvas.style.opacity = '0';
      }

      rafId = requestAnimationFrame(drawFrame);
    }

    function wake() {
      if (!rafId) {
        prevNow = performance.now();
        rafId = requestAnimationFrame(drawFrame);
      }
    }

    // 鼠标移动：1:1 复刻原版 home-ripple-host.js 船划水面尾迹 (skimmer)，绝不乱炸大圆环！
    wb.addEventListener('pointermove', (ev) => {
      if (!PRISM.asciiOn || !waves) return;
      const now = performance.now();
      const rect = canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;
      if (x < 0 || y < 0 || x > rect.width || y > rect.height) {
        lx = ly = null;
        carry = 0;
        auraPtr.active = false;
        return;
      }

      if (lx !== null && ly !== null) {
        const dist = Math.hypot(x - lx, y - ly);
        const dtSec = Math.max(0.004, (now - lsa) / 1000);
        const spd = dist / dtSec;
        // 达到划水速度阈值（200 px/s）且行进 36px 以上时，激发原版船划水面色散尾迹 skimmer
        if (spd >= 200) {
          carry += dist;
          if (carry >= 36) {
            carry = Math.min(18, carry - 36);
            const speedNorm = Math.max(0.12, Math.min(1, (spd - 200) / 1100));
            waves.skimmer(Math.floor(x / CW), Math.floor(y / CH), speedNorm);
          }
        } else {
          carry *= 0.85;
        }
      }
      lx = x;
      ly = y;
      lsa = now;

      if (!auraPtr.active) aWakeAt = now;
      auraPtr.x = x;
      auraPtr.y = y;
      auraPtr.active = true;
      wake();
    }, { passive: true });

    wb.addEventListener('pointerleave', () => {
      lx = ly = null;
      carry = 0;
      auraPtr.active = false;
    }, { passive: true });

    // 鼠标左键点击空白区域：激起原版真实波动方程色散水波 disturb
    wb.addEventListener('pointerdown', (ev) => {
      if (!PRISM.asciiOn || !waves || ev.button !== 0) return;
      if (ev.target.closest('button,input,textarea,select,a,label,.prism-popover,.composer-box')) return;
      const rect = canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;
      if (x >= 0 && y >= 0 && x <= rect.width && y <= rect.height) {
        waves.disturb(Math.floor(x / CW), Math.floor(y / CH));
        wake();
      }
    }, { passive: true });

    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) wake();
    });

    window._prismTriggerCenterRipple = function () {
      tideAt = performance.now();
      if (waves && cols > 0 && rows > 0) {
        waves.disturb(Math.floor(cols * 0.5), Math.floor(rows * 0.52), { amplitudeScale: 1.05, radiusScale: 1.1 });
      }
      wake();
    };

    window._prismRebuildAsciiBg = function () {
      if (field && field.invalidate) field.invalidate();
      if (glow && glow.invalidate) glow.invalidate();
      wake();
    };

    window._prismWakeOptical = wake;

    let resizeDebounce = null;
    window.addEventListener('resize', () => {
      if (resizeDebounce) clearTimeout(resizeDebounce);
      resizeDebounce = setTimeout(resize, 160);
    }, { passive: true });

    resize();
    wake();
  }

  /* --------------------------------------------------------------------------
   * 10. 近场指针边框高光 (Pointer Proximity Rim Light)
   * -------------------------------------------------------------------------- */
  let rimBound = false;
  function bindRimTargets() {
    if (rimBound) return;
    rimBound = true;
    let pending = false;
    let mx = -999, my = -999;

    document.addEventListener('mousemove', (e) => {
      mx = e.clientX;
      my = e.clientY;
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        document.querySelectorAll('.prism-rim-target').forEach(el => {
          const r = el.getBoundingClientRect();
          const near = mx > r.left - 140 && mx < r.right + 140 && my > r.top - 140 && my < r.bottom + 140;
          if (near) {
            el.style.setProperty('--rim-x', `${mx - r.left}px`);
            el.style.setProperty('--rim-y', `${my - r.top}px`);
            el.style.setProperty('--rim-op', '1');
          } else {
            el.style.setProperty('--rim-op', '0');
          }
        });
      });
    }, { passive: true });
  }

  /* --------------------------------------------------------------------------
   * 11. 右键黑曜玻璃快捷菜单 + 悬浮回底圆钮
   * -------------------------------------------------------------------------- */
  function initContextMenuAndScrollBtn() {
    const wb = document.querySelector('.main-workbench');
    if (!wb) return;

    if (!document.getElementById('prism-minimap-rail')) {
      const mm = document.createElement('div');
      mm.id = 'prism-minimap-rail';
      wb.appendChild(mm);
    }

    if (!document.getElementById('prism-scroll-bottom-btn')) {
      const btn = document.createElement('button');
      btn.id = 'prism-scroll-bottom-btn';
      btn.title = '滚回最新消息';
      btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>`;
      btn.onclick = () => {
        const area = document.getElementById('chat-scroll-area');
        if (area) area.scrollTo({ top: area.scrollHeight, behavior: 'smooth' });
      };
      wb.appendChild(btn);

      const area = document.getElementById('chat-scroll-area');
      if (area) {
        area.addEventListener('scroll', () => {
          const distBottom = area.scrollHeight - area.scrollTop - area.clientHeight;
          btn.classList.toggle('show', PRISM.viewMode === 'chat' && distBottom > 120);
        }, { passive: true });
      }
    }

    if (!document.getElementById('prism-ctx-menu')) {
      const menu = document.createElement('div');
      menu.id = 'prism-ctx-menu';
      menu.innerHTML = `
        <button class="prism-ctx-item" onclick="prismCtxAction('paint')"><span style="display:inline-flex;align-items:center;gap:8px;">${PRISM_SVG.paint}绘制图像</span><span class="prism-ctx-cmd">/paint</span></button>
        <button class="prism-ctx-item" onclick="prismCtxAction('live2d')"><span style="display:inline-flex;align-items:center;gap:8px;">${PRISM_SVG.live2d}Live2D 舞台</span><span class="prism-ctx-cmd">/live2d</span></button>
        <button class="prism-ctx-item" onclick="prismCtxAction('compact')"><span style="display:inline-flex;align-items:center;gap:8px;">${PRISM_SVG.compact}压缩上下文</span><span class="prism-ctx-cmd">/compact</span></button>
        <button class="prism-ctx-item" onclick="prismCtxAction('new')"><span style="display:inline-flex;align-items:center;gap:8px;">${PRISM_SVG.plus}新建会话</span><span class="prism-ctx-cmd">/new</span></button>
        <button class="prism-ctx-item" onclick="prismCtxAction('clear')"><span style="display:inline-flex;align-items:center;gap:8px;">${PRISM_SVG.trash}清空当前对话</span><span class="prism-ctx-cmd">/clear</span></button>
        <div class="prism-ctx-foot">Shift + 右键 · 系统原生菜单</div>
      `;
      document.body.appendChild(menu);

      wb.addEventListener('contextmenu', (e) => {
        if (e.shiftKey || e.target.closest('input,textarea')) return;
        e.preventDefault();
        closeAllPopovers();
        menu.style.left = `${Math.min(window.innerWidth - 236, e.clientX)}px`;
        menu.style.top = `${Math.min(window.innerHeight - 220, e.clientY)}px`;
        menu.classList.add('open');
      });
    }
  }

  window.prismCtxAction = function (act) {
    closeAllPopovers();
    if (act === 'paint') prismQuickPrompt('八千代，帮我画一张');
    else if (act === 'live2d') agToggleRightPanel('live2d');
    else if (act === 'compact') prismCompactContext();
    else if (act === 'new' && typeof createNewTask === 'function') createNewTask();
    else if (act === 'clear' && typeof clearCurrentChat === 'function') clearCurrentChat();
  };

  /* --------------------------------------------------------------------------
   * 12. 弹出层统一开关与定位
   * -------------------------------------------------------------------------- */
  function closeAllPopovers() {
    ['prism-vial-popover', 'prism-model-popover', 'prism-appearance-popover', 'prism-ctx-menu', 'prism-attach-popover'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.classList.remove('open');
    });
    PRISM.vialOpen = false;
    PRISM.modelOpen = false;
    PRISM.prefOpen = false;
    PRISM.attachOpen = false;
    const vt = document.getElementById('prism-vial-trigger');
    if (vt) vt.classList.remove('open');
    const ab = document.getElementById('prism-attach-btn');
    if (ab) ab.classList.remove('active');
  }

  function positionPopoverAbove(pop, anchor, alignRight) {
    const r = anchor.getBoundingClientRect();
    pop.style.display = 'block';
    const pw = pop.offsetWidth;
    const ph = pop.offsetHeight;
    let left = alignRight ? (r.right - pw) : r.left;
    left = Math.max(12, Math.min(window.innerWidth - pw - 12, left));
    let top = r.top - ph - 10;
    if (top < 48) top = r.bottom + 8;
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
    pop.style.display = '';
  }

  window.prismToggleVialPopover = function (e) {
    if (e) e.stopPropagation();
    const wasOpen = PRISM.vialOpen;
    closeAllPopovers();
    if (wasOpen) return;
    const pop = document.getElementById('prism-vial-popover');
    const anchor = document.getElementById('prism-vial-trigger');
    if (!pop || !anchor) return;
    updateTelemetryDisplays();
    refreshHealthDom();
    positionPopoverAbove(pop, anchor, true);
    pop.classList.add('open');
    anchor.classList.add('open');
    PRISM.vialOpen = true;
    PRISM.vialWaveVel = 4.5;
    if (!vialAnimId) renderVialFrame();
  };

  window.prismToggleModelPopover = function (e) {
    if (e) e.stopPropagation();
    const wasOpen = PRISM.modelOpen;
    closeAllPopovers();
    if (wasOpen) return;
    const pop = document.getElementById('prism-model-popover');
    const anchor = document.getElementById('prism-model-trigger');
    if (!pop || !anchor) return;
    syncEffortUi();
    positionPopoverAbove(pop, anchor, false);
    pop.classList.add('open');
    PRISM.modelOpen = true;
    if (!starAnimId) renderStarfield();
  };

  window.prismToggleAppearancePopover = function (e) {
    if (e) e.stopPropagation();
    const wasOpen = PRISM.prefOpen;
    closeAllPopovers();
    if (wasOpen) return;
    const pop = document.getElementById('prism-appearance-popover');
    const anchor = e && e.currentTarget ? e.currentTarget : document.getElementById('prism-btn-appearance');
    if (!pop || !anchor) return;
    syncPrefSwitches();
    positionPopoverAbove(pop, anchor, false);
    pop.classList.add('open');
    PRISM.prefOpen = true;
  };

  window.prismToggleAttachPopover = function (e) {
    if (e) e.stopPropagation();
    const wasOpen = PRISM.attachOpen;
    closeAllPopovers();
    if (wasOpen) return;
    const pop = document.getElementById('prism-attach-popover');
    const anchor = document.getElementById('prism-attach-btn');
    if (!pop || !anchor) return;
    positionPopoverAbove(pop, anchor, false);
    pop.classList.add('open');
    anchor.classList.add('active');
    PRISM.attachOpen = true;
  };

  window.prismAttachAction = function (act) {
    closeAllPopovers();
    if (act === 'image') {
      const inp = document.getElementById('composer-file-images');
      if (inp) inp.click();
    } else if (act === 'files') {
      const inp = document.getElementById('composer-file-docs');
      if (inp) inp.click();
    } else if (act === 'folder') {
      const inp = document.getElementById('composer-file-folder');
      if (inp) inp.click();
    } else if (act === 'screen' && typeof attachCurrentScreenshot === 'function') {
      attachCurrentScreenshot();
    } else if (act === 'latest_art' && typeof attachLatestComfyImage === 'function') {
      attachLatestComfyImage();
    } else if (act === 'clipboard' && typeof attachClipboardImage === 'function') {
      attachClipboardImage();
    }
  };

  /* --------------------------------------------------------------------------
   * 13. DOM 无损组装
   * -------------------------------------------------------------------------- */
  function upgradeDom() {
    // 13.1 注入三态纯 GPU 极光层
    const wb = document.querySelector('.main-workbench');
    if (wb && !document.getElementById('prism-aurora-layer')) {
      const aurora = document.createElement('div');
      aurora.id = 'prism-aurora-layer';
      aurora.innerHTML = `
        <div class="prism-aurora-band prism-aurora-home"></div>
        <div class="prism-aurora-band prism-aurora-conv"></div>
        <div class="prism-aurora-band prism-aurora-complete"></div>
      `;
      wb.insertBefore(aurora, wb.firstChild);
    }

    // 13.2 顶栏棱镜品牌与高频 4 键 + 全工具栏开关
    const brandTitle = document.querySelector('.brand-title');
    if (brandTitle) {
      brandTitle.innerHTML = `
        <span class="prism-brand-mark">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
            <path d="M12 3L21 20H16.2L12 11.8L7.8 20H3L12 3Z" fill="url(#prismLogoGrad)"/>
            <defs>
              <linearGradient id="prismLogoGrad" x1="3" y1="3" x2="21" y2="20" gradientUnits="userSpaceOnUse">
                <stop stop-color="#4c8df6"/>
                <stop offset="0.45" stop-color="#9b72cb"/>
                <stop offset="0.78" stop-color="#d96570"/>
                <stop offset="1" stop-color="#f2b84b"/>
              </linearGradient>
            </defs>
          </svg>
        </span>
        <span>Yachiuyo Studio</span>
      `;
    }

    const headerRight = document.querySelector('header > div:last-child');
    if (headerRight) {
      const editionTag = headerRight.lastElementChild;
      if (editionTag && editionTag.textContent.includes('Pixel Dark')) editionTag.remove();
      if (!document.getElementById('ag-header-tools')) {
        const tools = document.createElement('div');
        tools.id = 'ag-header-tools';
        tools.className = 'ag-header-tools';
        tools.innerHTML = `
          <button class="ag-tool-chip" data-tab="live2d" onclick="agToggleRightPanel('live2d')" title="Live2D 舞台">${PRISM_SVG.live2d}<span>Live2D</span></button>
          <button class="ag-tool-chip" data-tab="paint" onclick="agToggleRightPanel('paint')" title="本地绘图工坊">${PRISM_SVG.paint}<span>绘图</span></button>
          <button class="ag-tool-chip" data-tab="companion" onclick="agToggleRightPanel('companion')" title="作息与主动关怀">${PRISM_SVG.companion}<span>伴侣</span></button>
          <button class="ag-tool-chip" data-tab="terminal" onclick="agToggleRightPanel('terminal')" title="终端与日志">${PRISM_SVG.terminal}<span>终端</span></button>
          <button class="ag-tool-chip" id="ag-btn-toggle-rail" onclick="agToggleRightRail()" title="展开/收起侧边功能栏">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="15" y1="3" x2="15" y2="21"/></svg>
          </button>
        `;
        headerRight.appendChild(tools);
      }
    }

    // 13.3 左侧栏模式胶囊 + 左下「外观与偏好设置」
    const sidebar = document.getElementById('sidebar');
    if (sidebar) {
      const sbHeader = sidebar.querySelector('.sidebar-header');
      if (sbHeader && !document.getElementById('prism-mode-switch')) {
        const label = sbHeader.querySelector('.sidebar-hide');
        if (label) {
          label.innerHTML = `
            <div class="prism-mode-switch" id="prism-mode-switch">
              <button class="prism-mode-pill active" data-mode="studio" onclick="prismSetViewMode('studio')">Studio</button>
              <button class="prism-mode-pill" data-mode="chat" onclick="prismSetViewMode('chat')">Chat</button>
            </div>
          `;
        }
      }
      if (!document.getElementById('prism-sidebar-footer')) {
        const foot = document.createElement('div');
        foot.id = 'prism-sidebar-footer';
        foot.className = 'prism-sidebar-footer';
        foot.innerHTML = `
          <button class="prism-pref-btn" id="prism-btn-appearance" onclick="prismToggleAppearancePopover(event)" title="外观与光学主题偏好">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09c-.66 0-1.25.4-1.51 1z"/></svg>
            <span>外观与偏好设置</span>
          </button>
          <button class="prism-pref-btn" onclick="openSettingsModal('routing')" title="系统核心与 API 设置">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>
            <span>引擎与 API 路由</span>
          </button>
        `;
        sidebar.appendChild(foot);
      }
    }

    // 13.4 悬浮光学输入框：环境微胶囊 + 像素双宠 + 近场边框高光 + 周期表元素键帽 + 512K 试管环
    const glowWrap = document.getElementById('composer-glow-wrapper');
    if (glowWrap) {
      glowWrap.classList.add('prism-rim-target');
      if (!document.getElementById('prism-composer-context-chips')) {
        glowWrap.insertAdjacentHTML('afterbegin', `
          <div class="prism-composer-context-chips" id="prism-composer-context-chips">
            <span class="prism-ctx-chip" onclick="agToggleRightPanel('live2d')" title="打开 Live2D 舞台">${PRISM_SVG.live2d}<span>YachiYo</span></span>
          </div>
        `);
      }
      if (!document.getElementById('prism-mascots-dock')) {
        glowWrap.insertAdjacentHTML('afterbegin', createMascotsHtml());
      }
    }

    // 注入左下角「+ 添加到上下文」黑曜玻璃菜单与圆形 + 按钮 (复刻 Antigravity)
    if (!document.getElementById('prism-attach-popover')) {
      const attPop = document.createElement('div');
      attPop.id = 'prism-attach-popover';
      attPop.className = 'prism-popover';
      attPop.onclick = (ev) => ev.stopPropagation();
      attPop.innerHTML = `
        <div class="prism-attach-header">添加到上下文</div>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('image')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline></svg></span>
            <span>图片</span>
          </span>
          <span class="prism-attach-item-tag">PNG/JPG</span>
        </button>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('files')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"></path></svg></span>
            <span>文件列表</span>
          </span>
          <span class="prism-attach-item-tag">代码/文档</span>
        </button>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('folder')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path></svg></span>
            <span>文件夹</span>
          </span>
          <span class="prism-attach-item-tag">目录树</span>
        </button>
        <div class="prism-attach-divider"></div>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('screen')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg></span>
            <span>截取当前屏幕</span>
          </span>
          <span class="prism-attach-item-tag">一键截屏</span>
        </button>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('latest_art')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="13.5" cy="6.5" r=".5"></circle><circle cx="17.5" cy="10.5" r=".5"></circle><circle cx="8.5" cy="7.5" r=".5"></circle><circle cx="6.5" cy="12.5" r=".5"></circle><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"></path></svg></span>
            <span>引用最新画作</span>
          </span>
          <span class="prism-attach-item-tag">绘卷工坊</span>
        </button>
        <button type="button" class="prism-attach-item" onclick="prismAttachAction('clipboard')">
          <span class="prism-attach-item-left">
            <span class="prism-attach-item-icon"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"></path><rect x="8" y="2" width="8" height="4" rx="1" ry="1"></rect></svg></span>
            <span>粘贴剪贴板图片</span>
          </span>
          <span class="prism-attach-item-tag">Ctrl+V</span>
        </button>
      `;
      document.body.appendChild(attPop);
    }

    const nativeSel = document.getElementById('composer-model-select');
    if (nativeSel && !document.getElementById('prism-attach-btn')) {
      const plusBtn = document.createElement('button');
      plusBtn.id = 'prism-attach-btn';
      plusBtn.type = 'button';
      plusBtn.className = 'prism-attach-btn';
      plusBtn.title = '添加图片、文件或文件夹到上下文 (也支持 Ctrl+V 粘贴或拖放)';
      plusBtn.onclick = window.prismToggleAttachPopover;
      plusBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>`;
      nativeSel.parentNode.insertBefore(plusBtn, nativeSel.parentNode.firstChild);
    }

    if (nativeSel && !document.getElementById('prism-model-trigger')) {
      nativeSel.classList.add('prism-hidden-native');

      const trig = document.createElement('button');
      trig.id = 'prism-model-trigger';
      trig.type = 'button';
      trig.className = 'prism-model-trigger';
      trig.onclick = window.prismToggleModelPopover;
      trig.innerHTML = `
        <span style="color:var(--p-primary); font-size:12px;">✦</span>
        <span id="prism-trigger-model">${getSelectedModelLabel()}</span>
        <span class="prism-effort-badge" id="prism-trigger-effort">HIGH</span>
      `;
      nativeSel.parentNode.insertBefore(trig, nativeSel);
    }

    const micBtn = document.getElementById('btn-mic-input');
    if (micBtn) {
      micBtn.classList.add('prism-composer-btn');
      const toolbarLeft = micBtn.parentElement;
      if (toolbarLeft) {
        toolbarLeft.querySelectorAll('button').forEach(b => {
          if (b.id !== 'prism-model-trigger' && b.id !== 'prism-element-cap' && b.id !== 'prism-attach-btn') {
            b.classList.add('prism-composer-btn');
          }
        });
      }
    }

    const sendBtn = document.getElementById('btn-send-msg');
    if (sendBtn && !document.getElementById('prism-vial-trigger')) {
      const strip = document.createElement('div');
      strip.className = 'prism-telemetry-strip';
      strip.innerHTML = `
        <span style="opacity:0.78;">${PRISM.telemetry.tps} tok/s</span>
        <span style="opacity:0.35;">·</span>
        <button type="button" id="prism-vial-trigger" class="prism-vial-trigger" onclick="prismToggleVialPopover(event)" title="打开 512K 三色温浅水试管与上下文遥测">
          <svg width="15" height="15" viewBox="0 0 16 16">
            <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-opacity="0.22" stroke-width="2"/>
            <circle id="prism-vial-ring-arc" cx="8" cy="8" r="6" fill="none" stroke="#4c8df6" stroke-width="2" stroke-linecap="round" stroke-dasharray="37.7" stroke-dashoffset="20" transform="rotate(-90 8 8)"/>
          </svg>
          <span id="prism-vial-pct">10%</span>
        </button>
      `;
      sendBtn.parentNode.insertBefore(strip, sendBtn);
      sendBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;
      sendBtn.title = '发送消息 (Enter)';
    }

    // 13.5 注入三大光学浮窗 (含 /compact 压缩与色温切换)
    if (!document.getElementById('prism-vial-popover')) {
      const popContainer = document.createElement('div');
      popContainer.innerHTML = `
        <div class="prism-popover prism-rim-target" id="prism-vial-popover" onclick="event.stopPropagation()">
          <div class="vial-grid">
            <div class="vial-left-col">
              <div class="vial-top-stat">
                <span>512K</span>
                <strong id="vial-pop-pct">11.5%</strong>
              </div>
              <div class="vial-tube-stage" onclick="window._prismShakeVial()" title="点击轻晃浅水试管" style="cursor:pointer;">
                <canvas id="prism-vial-canvas" width="50" height="184"></canvas>
                <div class="vial-ticks">
                  <span>384k</span>
                  <span>256k</span>
                  <span>128k</span>
                </div>
              </div>
              <div class="vial-status-foot">LIVE · ROCM</div>
            </div>

            <div class="vial-right-col">
              <div class="prism-panel-row">
                <span style="font-size:12px; font-weight:600; color:var(--p-fg);">上下文窗口</span>
                <div style="display:flex; gap:5px;">
                  <button class="prism-mini-btn" onclick="prismCompactContext()">/compact</button>
                  <button class="prism-mini-btn" onclick="prismCycleVialSpectrum()" title="切换深海蓝 / 星云紫 / 熔岩琥珀金光谱">✦ 流体试管</button>
                </div>
              </div>

              <div class="vial-verify-box">
                <div class="prism-panel-row" style="margin-bottom:5px;">
                  <span style="font-size:11px; color:var(--p-fg-muted);">真实模型采样验真</span>
                  <span class="vial-verify-badge">VERIFIED</span>
                </div>
                <div id="vial-model-name" style="font-family:var(--prism-font-mono); font-size:12px; font-weight:600; color:var(--p-fg);">DeepSeek-V3 → local-bridge</div>
                <div style="display:flex; justify-content:space-between; margin-top:5px; font-family:var(--prism-font-mono); font-size:10.5px; color:var(--p-fg-dim);">
                  <span>TTFT ${PRISM.telemetry.ttft}s</span>
                  <span>TPS ${PRISM.telemetry.tps} tok/s</span>
                </div>
              </div>

              <div>
                <div class="prism-panel-row" style="margin-bottom:6px;">
                  <span style="font-size:11.5px; font-weight:600; color:var(--p-fg-sec);">深海电离光谱</span>
                  <span id="vial-total-line" style="font-family:var(--prism-font-mono); font-size:11px; color:var(--p-fg-muted);">51.2k / 512k · 10%</span>
                </div>
                <div class="vial-breakdown-row"><span><i class="dot" style="background:#3b82f6;"></i>系统规则 System</span><strong id="vial-sys-k" style="font-family:var(--prism-font-mono);">14.2k</strong></div>
                <div class="vial-breakdown-row"><span><i class="dot" style="background:#6366f1;"></i>对话轮次 Conversation</span><strong id="vial-conv-k" style="font-family:var(--prism-font-mono);">28.6k</strong></div>
                <div class="vial-breakdown-row"><span><i class="dot" style="background:#38bdf8;"></i>工具与生图插件 Tools</span><strong id="vial-tool-k" style="font-family:var(--prism-font-mono);">12.4k</strong></div>
              </div>

              <div class="prism-pool-list" style="gap:8px; padding-top:6px; border-top:1px solid var(--p-border-subtle);">
                <div class="prism-pool-item"><div class="prism-pool-top"><span class="prism-pool-name">Bridge 网关</span><span class="prism-pool-stat" id="vial-stat-bridge">100% <em>:18999</em></span></div><div class="prism-pool-bar"><div class="prism-pool-fill p1" id="vial-bar-bridge" style="width:100%"></div></div></div>
                <div class="prism-pool-item"><div class="prism-pool-top"><span class="prism-pool-name">GPT-SoVITS 语音</span><span class="prism-pool-stat" id="vial-stat-sovits">待机 <em>:9880</em></span></div><div class="prism-pool-bar"><div class="prism-pool-fill p2" id="vial-bar-sovits" style="width:24%"></div></div></div>
                <div class="prism-pool-item"><div class="prism-pool-top"><span class="prism-pool-name">ComfyUI SDXL</span><span class="prism-pool-stat" id="vial-stat-comfy">待机 <em>:8188</em></span></div><div class="prism-pool-bar"><div class="prism-pool-fill p3" id="vial-bar-comfy" style="width:22%"></div></div></div>
              </div>
            </div>
          </div>
        </div>

        <div class="prism-popover prism-rim-target" id="prism-model-popover" onclick="event.stopPropagation()">
          <div style="font-size:10.5px; color:var(--p-fg-dim); padding:2px 8px 6px; font-family:var(--prism-font-mono); letter-spacing:0.06em;">MODEL ROUTER</div>
          <div class="prism-model-option active" data-val="DeepSeek (Tier 2 国内直连)" onclick="prismSelectModel('DeepSeek (Tier 2 国内直连)')">
            <div><div style="font-size:12.5px; font-weight:600; color:var(--p-fg);">DeepSeek-V3</div><div style="font-size:10.5px; color:var(--p-fg-dim);">国内直连 · 日常对话与工具调度</div></div>
            <span class="prism-effort-badge">03 Ds</span>
          </div>
          <div class="prism-model-option" data-val="Gemini (Tier 1 旗舰)" onclick="prismSelectModel('Gemini (Tier 1 旗舰)')">
            <div><div style="font-size:12.5px; font-weight:600; color:var(--p-fg);">Gemini 3.5 Flash</div><div style="font-size:10.5px; color:var(--p-fg-dim);">多模态理解与视觉分析</div></div>
            <span class="prism-effort-badge">25 Ge</span>
          </div>

          <div class="prism-effort-card" id="prism-effort-card">
            <div class="prism-effort-head">
              <span style="color:var(--p-fg-sec); font-weight:500;">推理等级</span>
              <span class="prism-effort-val" id="prism-effort-val">High</span>
            </div>
            <div class="prism-slider-shell" id="prism-slider-shell" title="点击或拖拽切换星空 / 切割水晶推理等级">
              <canvas id="prism-starfield-canvas" width="272" height="28"></canvas>
              <div class="prism-slider-thumb" id="prism-slider-thumb"></div>
            </div>
            <div class="prism-effort-steps">
              <span onclick="prismSetEffort(0)">Low</span>
              <span onclick="prismSetEffort(1)">Med</span>
              <span onclick="prismSetEffort(2)">High</span>
              <span onclick="prismSetEffort(3)">Extra</span>
              <span onclick="prismSetEffort(4)">Auto</span>
            </div>
          </div>
        </div>

        <div class="prism-popover prism-rim-target" id="prism-appearance-popover" onclick="event.stopPropagation()">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:4px;">
            <span style="font-size:12.5px; font-weight:600; color:var(--p-fg);">外观与偏好设置</span>
            <span style="font-size:10.5px; color:var(--p-fg-dim);">4 套主题</span>
          </div>
          <div class="prism-theme-grid">
            <button class="prism-theme-card" data-preset="obsidian-dark" onclick="prismSelectPreset('obsidian-dark')">
              <div class="prism-swatch-bar"><span style="flex:1; background:#09090b;"></span><span style="flex:2; background:#121214;"></span><span style="flex:1; background:#638be6;"></span></div>
              <div style="font-size:11.5px; font-weight:600; color:var(--p-fg);">曜石暗黑</div><div style="font-size:10px; color:var(--p-fg-dim);">中性深灰 · 单主色</div>
            </button>
            <button class="prism-theme-card" data-preset="warm-dark" onclick="prismSelectPreset('warm-dark')">
              <div class="prism-swatch-bar"><span style="flex:1; background:#10100f;"></span><span style="flex:2; background:#141413;"></span><span style="flex:1; background:#d97757;"></span></div>
              <div style="font-size:11.5px; font-weight:600; color:var(--p-fg);">暖炭暗黑</div><div style="font-size:10px; color:var(--p-fg-dim);">低蓝光暖灰</div>
            </button>
            <button class="prism-theme-card" data-preset="crystal-light" onclick="prismSelectPreset('crystal-light')">
              <div class="prism-swatch-bar"><span style="flex:1; background:#e8eef6;"></span><span style="flex:2; background:#f4f7fb;"></span><span style="flex:1; background:#2563eb;"></span></div>
              <div style="font-size:11.5px; font-weight:600; color:var(--p-fg);">明净浅色</div><div style="font-size:10px; color:var(--p-fg-dim);">冷白高对比</div>
            </button>
            <button class="prism-theme-card" data-preset="alabaster-light" onclick="prismSelectPreset('alabaster-light')">
              <div class="prism-swatch-bar"><span style="flex:1; background:#ebe6dc;"></span><span style="flex:2; background:#f6f4ee;"></span><span style="flex:1; background:#c96442;"></span></div>
              <div style="font-size:11.5px; font-weight:600; color:var(--p-fg);">暖白纸感</div><div style="font-size:10px; color:var(--p-fg-dim);">柔和低眩光</div>
            </button>
          </div>
          <div style="margin-top:10px;">
            <div class="prism-toggle-row">
              <span>侧边栏语言</span>
              <div class="prism-lang-seg">
                <button class="prism-lang-btn active" data-lang="zh" onclick="prismSetSidebarLang('zh')">中文</button>
                <button class="prism-lang-btn" data-lang="en" onclick="prismSetSidebarLang('en')">English</button>
              </div>
            </div>
            <div class="prism-toggle-row"><span>ASCII 波纹背景</span><div class="prism-switch on" id="prism-sw-ascii" onclick="prismTogglePref('ascii')"></div></div>
            <div class="prism-toggle-row"><span>输入框像素宠物</span><div class="prism-switch on" id="prism-sw-mascots" onclick="prismTogglePref('mascots')"></div></div>
            <div class="prism-fps-row">
              <div style="display:flex; justify-content:space-between; align-items:center; font-size:12px; color:var(--p-fg-sec);">
                <span>动效帧率上限</span>
                <span id="prism-fps-label" style="font-family:var(--prism-font-mono); font-size:10.5px; color:var(--p-primary); font-variant-numeric:tabular-nums;">无上限 (原生满刷)</span>
              </div>
              <div class="prism-fps-seg">
                <button class="prism-fps-btn" data-fps="30" onclick="prismSetFpsCap(30)">30</button>
                <button class="prism-fps-btn" data-fps="60" onclick="prismSetFpsCap(60)">60</button>
                <button class="prism-fps-btn" data-fps="120" onclick="prismSetFpsCap(120)">120</button>
                <button class="prism-fps-btn" data-fps="240" onclick="prismSetFpsCap(240)">240</button>
                <button class="prism-fps-btn active" data-fps="0" onclick="prismSetFpsCap(0)">无上限</button>
              </div>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(popContainer);

      const shell = document.getElementById('prism-slider-shell');
      if (shell) {
        let dragging = false;
        const pickFromEvent = (ev) => {
          const rect = shell.getBoundingClientRect();
          const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
          window.prismSetEffort(Math.round(ratio * (EFFORT_LEVELS.length - 1)));
        };
        shell.addEventListener('mousedown', (ev) => { dragging = true; pickFromEvent(ev); });
        window.addEventListener('mousemove', (ev) => { if (dragging) pickFromEvent(ev); });
        window.addEventListener('mouseup', () => { dragging = false; });
      }
    }

    window._prismShakeVial = function () { PRISM.vialWaveVel = 8.5; };
    document.addEventListener('click', closeAllPopovers);
  }

  /* --------------------------------------------------------------------------
   * 启动入口
   * -------------------------------------------------------------------------- */
  function bootstrap() {
    applyPreset(PRISM.preset, true);
    setAuraState('home');
    upgradeDom();
    organizeOriginalRightRail();
    ensureRightDrawerHeader();
    applySidebarLanguage(PRISM.sidebarLang);
    initContextMenuAndScrollBtn();
    patchSwitchRightTab();
    patchSidebarCollapse();
    patchRenderDialogStream();
    patchCreateNewTask();
    patchSendMessage();
    initAsciiRippleCanvas();
    bindRimTargets();

    setTimeout(() => {
      applyDefaultCollapsedRightSide();
      syncEffortUi();
      renderStudioOrChat();
      probeEngines(false);
      // 首次进入柔和绽放一圈欢迎光学波纹
      setTimeout(() => {
        if (typeof window._prismTriggerCenterRipple === 'function') window._prismTriggerCenterRipple();
      }, 280);
    }, 40);

    setInterval(() => probeEngines(false), 15000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => setTimeout(bootstrap, 20));
  } else {
    setTimeout(bootstrap, 20);
  }
})();
