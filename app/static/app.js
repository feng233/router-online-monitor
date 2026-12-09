(() => {
  'use strict';

  const state = {
    date: null,
    today: null,
    routerId: 'all',
    showHidden: false,
    showOffline: true,
    sortMode: 'stable',
    search: '',
    data: null,
    availableDates: new Set(),
    requestSeq: 0,
    calMonth: null,
    dragId: null,
    timer: null,
  };

  const els = {};

  const I = {
    users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/></svg>',
    router: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="13.5" width="18" height="6.5" rx="2"/><path d="M7 16.7h.01M10.5 16.7h4"/><path d="M12 13.5V10"/><path d="M8.6 7.2a5 5 0 0 1 6.8 0"/><path d="M6 4.4a8.6 8.6 0 0 1 12 0"/></svg>',
    eyeOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3 3 18 18"/><path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/><path d="M9.9 5.2A9.8 9.8 0 0 1 12 5c7 0 10 7 10 7a17 17 0 0 1-2.2 3.2"/><path d="M6.3 6.3A17 17 0 0 0 2 12s3 7 10 7a10 10 0 0 0 4.1-.9"/></svg>',
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>',
    edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 9 19.4a1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09A1.7 1.7 0 0 0 15 4.6a1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.12.6.6 1 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1Z"/></svg>',
    plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/></svg>',
    empty: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="13.5" width="18" height="6.5" rx="2"/><path d="M7 16.7h.01M10.5 16.7h4"/><path d="M12 13.5V10"/><path d="M8.6 7.2a5 5 0 0 1 6.8 0"/><path d="M6 4.4a8.6 8.6 0 0 1 12 0"/></svg>',
    grip: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="9" cy="6" r="1.5"/><circle cx="15" cy="6" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="18" r="1.5"/><circle cx="15" cy="18" r="1.5"/></svg>',
    wifi: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3.5 9.5a13 13 0 0 1 17 0"/><path d="M6.8 13a8.2 8.2 0 0 1 10.4 0"/><path d="M10 16.4a3.4 3.4 0 0 1 4 0"/><circle cx="12" cy="19.5" r="1" fill="currentColor" stroke="none"/></svg>',
    wired: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3v6M16 3v6"/><path d="M6 9h12v3a6 6 0 0 1-12 0Z"/><path d="M12 18v3"/></svg>',
  };

  const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  const timeFmts = new Map();

  // ---------- helpers ----------
  function $(selector, root = document) {
    return root.querySelector(selector);
  }

  function $$(selector, root = document) {
    return Array.from(root.querySelectorAll(selector));
  }

  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[ch]));
  }

  function fmtDuration(seconds, compact = false) {
    const sec = Math.max(0, Math.round(Number(seconds) || 0));
    const hours = Math.floor(sec / 3600);
    const minutes = Math.floor((sec % 3600) / 60);
    if (compact) {
      if (hours) return `${hours}h ${String(minutes).padStart(2, '0')}m`;
      if (minutes) return `${minutes}m`;
      return sec > 0 ? '<1m' : '0m';
    }
    if (hours && minutes) return `${hours}小时${minutes}分`;
    if (hours) return `${hours}小时`;
    if (minutes) return `${minutes}分钟`;
    return sec > 0 ? '不足1分钟' : '0分钟';
  }

  function fmtTime(ts) {
    if (!ts) return '—';
    const tz = state.data?.timezone || 'Asia/Shanghai';
    let formatter = timeFmts.get(tz);
    if (!formatter) {
      formatter = new Intl.DateTimeFormat('zh-CN', {
        timeZone: tz,
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      });
      timeFmts.set(tz, formatter);
    }
    return formatter.format(new Date(Number(ts) * 1000));
  }

  function dateParts(dateStr) {
    const [year, month, day] = String(dateStr).split('-').map(Number);
    return { year, month, day, weekday: new Date(Date.UTC(year, month - 1, day)).getUTCDay() };
  }

  function adjacentAvailable(dateStr, direction) {
    const values = [...state.availableDates].sort();
    if (direction < 0) {
      return values.filter((value) => value < dateStr).pop() || null;
    }
    return values.find((value) => value > dateStr) || null;
  }

  function hashHue(mac) {
    let hash = 0;
    for (const ch of String(mac || '')) hash = (hash * 31 + ch.charCodeAt(0)) % 997;
    return 150 + (hash % 120);
  }

  function initials(name) {
    const chars = Array.from(String(name || '?').trim());
    return chars.length ? chars[0].toUpperCase() : '?';
  }

  function connectionLabel(client) {
    if (client.connectionType === 'wired') return '有线';
    if (client.connectionType === 'wifi') return client.band ? `WiFi ${client.band}` : 'WiFi';
    return '';
  }

  function connectionClass(client) {
    if (client.connectionType === 'wired') return 'wired';
    if (client.connectionType === 'wifi') return 'wifi';
    return 'unknown';
  }

  function connectionTypeLabel(client) {
    if (client.connectionType === 'wired') return '有线';
    if (client.connectionType === 'wifi') return 'WiFi';
    return '未知';
  }

  function signalLabel(value) {
    if (value === null || value === undefined || value === '') return '—';
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    return number > 0 ? `${number}%` : `${number} dBm`;
  }

  function rateLabel(client) {
    const rx = Number(client.rxRate);
    const tx = Number(client.txRate);
    const hasRx = Number.isFinite(rx) && rx > 0;
    const hasTx = Number.isFinite(tx) && tx > 0;
    if (hasRx && hasTx && rx !== tx) return `${rx} / ${tx} Mbps`;
    if (hasRx) return `${rx} Mbps`;
    if (hasTx) return `${tx} Mbps`;
    return '—';
  }

  function isClientOnlineNow(client) {
    const router = state.data?.routers.find((item) => item.id === client.routerId);
    const threshold = Math.max(90, Number(router?.intervalSec || 30) * 2.5);
    return Date.now() / 1000 - Number(client.lastSeen || 0) <= threshold;
  }

  function pctFor(ts, data = state.data) {
    if (!data) return 0;
    return ((Number(ts) - data.dayStart) / (data.dayEnd - data.dayStart)) * 100;
  }

  function debounce(fn, wait) {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), wait);
    };
  }

  function readPref(key, fallback) {
    try {
      const value = window.localStorage.getItem(key);
      return value === null ? fallback : value;
    } catch {
      return fallback;
    }
  }

  function writePref(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // localStorage may be unavailable in private contexts
    }
  }

  async function api(path, { method = 'GET', body } = {}) {
    const response = await fetch(path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      cache: 'no-store',
    });
    let payload = {};
    try {
      payload = await response.json();
    } catch {
      payload = {};
    }
    if (!response.ok) {
      throw new Error(payload.error || `请求失败（HTTP ${response.status}）`);
    }
    return payload;
  }

  function inRouter(client, routerId = state.routerId) {
    return routerId === 'all' || String(client.routerId) === String(routerId);
  }

  function matchesSearch(client) {
    const query = state.search.trim().toLowerCase();
    if (!query) return true;
    return [client.displayName, client.customName, client.hostname, client.ip, client.mac, client.routerName]
      .join(' ')
      .toLowerCase()
      .includes(query);
  }

  function scopedRouters() {
    if (!state.data) return [];
    if (state.routerId === 'all') return state.data.routers;
    return state.data.routers.filter((r) => String(r.id) === String(state.routerId));
  }

  function lastPollAt() {
    const values = scopedRouters().map((r) => r.lastPollAt).filter(Boolean);
    return values.length ? Math.max(...values) : null;
  }

  // ---------- data ----------
  async function loadDay({ date = state.date, silent = false } = {}) {
    const seq = ++state.requestSeq;
    if (!silent) {
      document.body.classList.add('is-refreshing');
    }
    try {
      const query = date ? `?date=${encodeURIComponent(date)}` : '';
      const data = await api(`/api/day${query}`);
      if (seq !== state.requestSeq) return;
      state.data = data;
      state.date = data.date;
      state.today = data.today;
      state.availableDates = new Set(data.availableDates || [data.today]);
      if (state.routerId !== 'all' && !data.routers.some((r) => String(r.id) === String(state.routerId))) {
        state.routerId = 'all';
      }
      render();
    } catch (error) {
      if (seq !== state.requestSeq) return;
      showToast(error.message || '加载失败', { error: true });
      if (!state.data) renderFatal(error.message || '加载失败');
    } finally {
      if (seq === state.requestSeq) {
        document.body.classList.remove('is-refreshing');
      }
    }
  }

  // ---------- render ----------
  function render() {
    if (!state.data) return;
    const data = state.data;
    const scrollLeft = els.timelineScroll.scrollLeft;
    renderRouterTabs();
    renderDate();
    renderStats();
    renderTimeline();
    els.showHidden.checked = state.showHidden;
    els.showOffline.checked = state.showOffline;
    els.sortSelect.value = state.sortMode;
    els.hiddenCount.textContent = String(data.clients.filter((c) => c.hidden).length);
    els.offlineCount.textContent = String(
      data.date === data.today ? data.clients.filter((c) => !c.hidden && !c.online).length : 0,
    );
    els.offlineSwitchWrap.classList.toggle('is-disabled', data.date !== data.today);
    els.offlineSwitchWrap.title = data.date === data.today
      ? '显示当前离线的客户端'
      : '历史日期始终显示全部记录';
    if (!els.datePopover.hidden) renderCalendar();
    els.versionText.textContent = data.version || '1.0.0';
    els.tzText.textContent = data.timezone;
    document.title = `${data.date === data.today ? '今天' : data.date} · 路由器在线监控`;
    els.timelineScroll.scrollLeft = scrollLeft;
  }

  function renderRouterTabs() {
    const data = state.data;
    const onlineFor = (id) => data.clients.filter(
      (c) => !c.hidden && c.online && (id === 'all' || String(c.routerId) === String(id)),
    ).length;

    const tabs = [{ id: 'all', name: '全部路由器', status: null }].concat(
      data.routers.map((router) => ({ id: String(router.id), name: router.name, router })),
    );

    els.routerTabs.innerHTML = tabs.map((tab) => {
      const active = String(state.routerId) === String(tab.id);
      let status = { cls: 'off', title: '尚未添加路由器' };
      if (tab.id === 'all') {
        if (data.routers.length) {
          const broken = data.routers.some((r) => r.enabled && r.lastError);
          status = broken
            ? { cls: 'error', title: '部分路由器采集异常' }
            : { cls: 'ok', title: '采集运行正常' };
        }
      } else {
        const router = tab.router;
        if (!router.enabled) status = { cls: 'off', title: '已停用自动采集' };
        else if (router.lastError) status = { cls: 'error', title: router.lastError };
        else if (!router.lastOkAt) status = { cls: 'off', title: '等待首次采集' };
        else status = { cls: 'ok', title: `最近成功采集 ${fmtTime(router.lastOkAt)}` };
      }
      const count = onlineFor(tab.id);
      return `
        <div class="router-tab ${active ? 'active' : ''}" data-router="${esc(tab.id)}">
          <button class="tab-main" type="button" role="tab" aria-selected="${active}" title="${esc(tab.name)}">
            <span class="status-dot ${status.cls}" title="${esc(status.title)}"></span>
            <span class="tab-name">${esc(tab.name)}</span>
            <span class="tab-count ${count ? '' : 'zero'}">${count}</span>
          </button>
          ${tab.router ? `<button class="tab-edit" type="button" data-edit="${tab.router.id}" title="编辑路由器" aria-label="编辑 ${esc(tab.name)}">${I.settings}</button>` : ''}
        </div>`;
    }).join('');
  }

  function renderDate() {
    const data = state.data;
    const { year, month, day, weekday } = dateParts(data.date);
    els.dateLabel.textContent = `${year}年${month}月${day}日`;
    els.dateWeekday.textContent = data.date === data.today
      ? `${WEEKDAYS[weekday]} · 今天`
      : WEEKDAYS[weekday];
    els.prevDay.disabled = !adjacentAvailable(data.date, -1);
    els.nextDay.disabled = !adjacentAvailable(data.date, 1);
    els.todayBtn.disabled = data.date === data.today;
    els.livePill.classList.toggle('is-history', data.date !== data.today);
    els.liveText.textContent = data.date === data.today ? '实时更新' : '历史记录';
  }

  function monthStart(dateStr) {
    return `${String(dateStr).slice(0, 7)}-01`;
  }

  function shiftMonth(monthStr, delta) {
    const [year, month] = monthStr.split('-').map(Number);
    const date = new Date(Date.UTC(year, month - 1 + delta, 1));
    return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}-01`;
  }

  function openDatePopover() {
    if (!state.data) return;
    state.calMonth = monthStart(state.date);
    els.datePopover.hidden = false;
    els.dateDisplay.setAttribute('aria-expanded', 'true');
    renderCalendar();
  }

  function closeDatePopover() {
    els.datePopover.hidden = true;
    els.dateDisplay.setAttribute('aria-expanded', 'false');
  }

  function renderCalendar() {
    if (!state.data) return;
    const [year, month] = state.calMonth.split('-').map(Number);
    const firstDay = new Date(Date.UTC(year, month - 1, 1));
    const offset = (firstDay.getUTCDay() + 6) % 7;
    const totalDays = new Date(Date.UTC(year, month, 0)).getUTCDate();
    const today = state.data.today;
    const cells = [];
    for (let index = 0; index < offset; index += 1) {
      cells.push('<span class="cal-blank"></span>');
    }
    for (let day = 1; day <= totalDays; day += 1) {
      const dateStr = `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const classes = ['cal-day'];
      const hasData = state.availableDates.has(dateStr) || dateStr === today;
      if (hasData) classes.push('has-data');
      if (dateStr === state.date) classes.push('is-selected');
      if (dateStr === today) classes.push('is-today');
      const disabled = dateStr > today || !hasData;
      cells.push(
        `<button class="${classes.join(' ')}" type="button" data-cal-date="${dateStr}" ${disabled ? 'disabled' : ''} title="${esc(hasData ? '有记录' : '暂无记录')}">${day}</button>`,
      );
    }
    while (cells.length % 7 !== 0) cells.push('<span class="cal-blank"></span>');
    els.calMonth.textContent = `${year}年${month}月`;
    els.calGrid.innerHTML = cells.join('');
    const currentMonth = monthStart(today);
    els.calNext.disabled = state.calMonth >= currentMonth;
    const historic = [...state.availableDates].filter((value) => value !== today).length;
    els.calYesterday.disabled = !adjacentAvailable(today, -1);
    els.calHint.textContent = historic ? '仅可选择有记录的日期' : '暂无历史记录，仅可查看今天';
  }

  function statCard({ accent, icon, label, value, unit, sub, error = false }) {
    return `
      <div class="stat-card accent-${accent}">
        <div class="stat-icon">${icon}</div>
        <div class="stat-body">
          <span class="stat-label">${esc(label)}</span>
          <div class="stat-value">${esc(value)}${unit ? `<span class="unit">${esc(unit)}</span>` : ''}</div>
          <span class="stat-sub ${error ? 'is-error' : ''}" title="${esc(sub)}">${esc(sub)}</span>
        </div>
      </div>`;
  }

  function renderStats() {
    const data = state.data;
    const scope = data.clients.filter((c) => inRouter(c));
    const visible = scope.filter((c) => !c.hidden);
    const hidden = scope.length - visible.length;
    const online = visible.filter((c) => c.online).length;
    const offline = visible.length - online;
    const totalSec = visible.reduce((sum, c) => sum + c.totalSec, 0);
    const routers = scopedRouters();
    const enabled = routers.filter((r) => r.enabled).length;
    const errors = routers.filter((r) => r.enabled && r.lastError).length;
    const isToday = data.date === data.today;

    const onlineSub = isToday
      ? `可见 ${visible.length} 台 · 离线 ${offline} 台`
      : '历史日期不显示实时状态';
    const totalSub = visible.length
      ? (isToday ? `截至 ${fmtTime(data.now)} · ${visible.length} 台客户端` : `${visible.length} 台客户端 · 当日累计`)
      : '当天还没有在线记录';
    const routerSub = routers.length
      ? `${enabled} 台启用${errors ? ` · ${errors} 台采集异常` : ' · 运行正常'}`
      : '尚未添加路由器';
    const hiddenSub = hidden ? '打开「显示已隐藏」可恢复' : '没有被隐藏的客户端';

    els.stats.innerHTML = [
      statCard({ accent: 'mint', icon: I.users, label: '当前在线', value: String(online), unit: '台', sub: onlineSub }),
      statCard({
        accent: 'blue',
        icon: I.clock,
        label: '当日在线总时长',
        value: fmtDuration(totalSec, true),
        sub: totalSub,
      }),
      statCard({
        accent: 'purple',
        icon: I.router,
        label: '监控路由器',
        value: String(routers.length),
        unit: '台',
        sub: routerSub,
        error: errors > 0,
      }),
      statCard({ accent: 'amber', icon: I.eyeOff, label: '已隐藏', value: String(hidden), unit: '台', sub: hiddenSub }),
    ].join('');
  }

  const KIND_LABELS = {
    demo: 'DEMO',
    openwrt: 'OPENWRT',
    tplink: 'TP-LINK',
    h3c: 'H3C',
    xiaomi: 'MIWIFI',
    asus: 'ASUS',
    json: 'JSON',
  };

  function sortClients(clients, isToday) {
    return [...clients].sort((a, b) => {
      if (a.hidden !== b.hidden) return a.hidden ? 1 : -1;
      if (isToday && a.online !== b.online) return a.online ? -1 : 1;
      let comparison = 0;
      if (state.sortMode === 'name') {
        comparison = String(a.displayName).localeCompare(String(b.displayName), 'zh-CN', {
          numeric: true,
          sensitivity: 'base',
        });
      } else if (state.sortMode === 'duration') {
        comparison = b.totalSec - a.totalSec;
      } else if (state.sortMode === 'lastSeen') {
        comparison = b.lastSeen - a.lastSeen;
      }
      if (comparison !== 0) return comparison;
      return (a.sortOrder || a.id) - (b.sortOrder || b.id) || a.id - b.id;
    });
  }

  function renderTimeline() {
    const data = state.data;
    const isToday = data.date === data.today;
    const searchable = data.clients.filter(
      (c) => inRouter(c) && (state.showHidden || !c.hidden) && matchesSearch(c),
    );
    const list = searchable.filter(
      (c) => !(isToday && !state.showOffline && !c.online),
    );
    const span = Math.max(1, data.dayEnd - data.dayStart);
    const nowPct = Math.max(0, Math.min(100, ((data.now - data.dayStart) / span) * 100));
    const tickHtml = data.ticks.map((tick, index) => `
      <span class="axis-tick ${index === 0 ? 'first' : ''} ${index === data.ticks.length - 1 ? 'last' : ''}"
            style="left:${tick.pct}%">${esc(tick.label)}</span>`).join('');
    const nowHtml = isToday && nowPct >= 0 && nowPct <= 100
      ? `<div class="now-line" style="left:${nowPct.toFixed(4)}%" title="当前时间"></div>`
      : '';
    els.axisTrack.innerHTML = tickHtml + nowHtml;

    const onlineCount = list.filter((c) => c.online).length;
    const last = lastPollAt();
    const routerPrefix = state.routerId !== 'all'
      ? `${scopedRouters()[0]?.name || '当前路由器'} · `
      : '';
    const updated = last ? fmtTime(last) : '—';
    els.timelineSub.textContent = isToday
      ? `${routerPrefix}${list.length} 台客户端 · ${onlineCount} 台在线 · 更新于 ${updated}`
      : `${routerPrefix}${list.length} 台客户端 · 历史记录${last ? ` · 最近采集 ${updated}` : ''}`;
    els.legendRange.textContent = `00:00 – 24:00 · 时区 ${data.timezone}`;
    els.footHint.textContent = isToday ? '数据每 20 秒自动刷新' : '历史日期为只读记录';
    els.footMeta.textContent = `${scopedRouters().length} 台路由器 · 最近采集 ${last ? fmtTime(last) : '—'}`;
    els.offlineCount.textContent = String(
      isToday ? searchable.filter((c) => !c.hidden && !c.online).length : 0,
    );

    if (!list.length) {
      els.timeline.hidden = true;
      els.clientRows.innerHTML = '';
      els.emptyState.hidden = false;
      renderEmpty();
      return;
    }

    const routers = state.routerId === 'all'
      ? data.routers
      : data.routers.filter((router) => String(router.id) === String(state.routerId));
    const groups = routers
      .map((router) => ({
        router,
        clients: sortClients(list.filter((client) => client.routerId === router.id), isToday),
      }))
      .filter((group) => group.clients.length);

    els.timeline.hidden = false;
    els.emptyState.hidden = true;
    els.clientRows.innerHTML = groups.map((group) => {
      const showHeader = state.routerId === 'all';
      const online = group.clients.filter((client) => client.online).length;
      const accent = `hsl(${hashHue(group.router.name)} 70% 55%)`;
      return `
        <section class="router-group" data-router-group="${group.router.id}">
          ${showHeader ? `
            <div class="router-group-head" style="--group-accent:${accent}">
              <div class="router-group-title">
                <span class="status-dot ${group.router.enabled ? (group.router.lastError ? 'error' : 'ok') : 'off'}"></span>
                <span class="tab-name">${esc(group.router.name)}</span>
                <span class="router-kind-badge">${esc(KIND_LABELS[group.router.kind] || group.router.kind)}</span>
              </div>
              <span class="router-group-meta">${online} 在线 · 共 ${group.clients.length} 台</span>
              <span class="router-group-spacer"></span>
              <button class="router-group-edit" type="button" data-edit-router="${group.router.id}" title="编辑路由器" aria-label="编辑 ${esc(group.router.name)}">${I.settings}</button>
            </div>` : ''}
          ${group.clients.map((client) => clientRow(client, { isToday, nowPct })).join('')}
        </section>`;
    }).join('');
  }

  function clientRow(client, { isToday, nowPct }) {
    const hidden = client.hidden;
    const live = client.online;
    const segments = client.segments.map(([start, end], index) => {
      const left = Math.max(0, Math.min(100, pctFor(start)));
      const right = Math.max(0, Math.min(100, pctFor(end)));
      const width = Math.max(right - left, 0.08);
      const isLive = live && index === client.segments.length - 1 && state.data.now - end < 180;
      return `<div class="seg ${isLive ? 'is-live' : ''}"
        style="left:${left.toFixed(4)}%;width:${width.toFixed(4)}%"
        data-start="${start}" data-end="${end}" data-name="${esc(client.displayName)}"
        aria-label="${esc(`${client.displayName} ${fmtTime(start)} 至 ${fmtTime(end)}`)}"></div>`;
    }).join('');
    const nowLine = isToday && nowPct >= 0 && nowPct <= 100
      ? `<div class="now-line" style="left:${nowPct.toFixed(4)}%"></div>`
      : '';
    const badge = hidden
      ? '<span class="badge hidden">已隐藏</span>'
      : (isToday ? (live ? '<span class="badge online">在线</span>' : '<span class="badge offline">离线</span>') : '');

    const meta = [];
    if (client.ip) meta.push(`<span>${esc(client.ip)}</span>`);
    const metaHtml = meta.join('<span class="dot-sep">·</span>');
    const link = connectionLabel(client);
    const linkIcon = client.connectionType === 'wired' ? I.wired : (client.connectionType === 'wifi' ? I.wifi : '');

    const actionHidden = hidden ? I.eye : I.eyeOff;
    return `
      <article class="client-row ${hidden ? 'is-hidden' : ''}" data-client-id="${client.id}" data-router-id="${client.routerId}">
        <div class="client-info">
          <button class="drag-handle ${state.sortMode === 'stable' ? '' : 'is-disabled'}" type="button"
            draggable="${state.sortMode === 'stable'}" data-drag-handle data-id="${client.id}"
            title="${state.sortMode === 'stable' ? '拖拽调整顺序' : '切换到稳定顺序后可拖拽'}"
            aria-label="拖拽排序 ${esc(client.displayName)}">${I.grip}</button>
          <div class="avatar" style="--hue:${hashHue(client.mac)}">${esc(initials(client.displayName))}</div>
          <div class="client-main">
            <div class="name-line">
              <button class="client-name" type="button" data-action="details" data-id="${client.id}" title="查看设备详情">${esc(client.displayName)}</button>
              ${badge}
            </div>
            <div class="client-meta" title="${esc(`${client.ip} · ${client.mac} · ${client.routerName}`)}">${metaHtml}</div>
          </div>
          <div class="row-end">
            <div class="duration" title="当日在线 ${esc(fmtDuration(client.totalSec))}">
              <span class="duration-line">
                ${linkIcon ? `<span class="duration-link ${connectionClass(client)}" title="${esc(link)}">${linkIcon}</span>` : ''}
                <b>${esc(fmtDuration(client.totalSec))}</b>
              </span>
              <span>当日在线</span>
            </div>
            <div class="row-actions">
              <button class="action-btn" type="button" data-action="rename" data-id="${client.id}" title="编辑" aria-label="编辑 ${esc(client.displayName)}">${I.edit}</button>
              <button class="action-btn ${hidden ? 'is-active' : ''}" type="button" data-action="toggle-hide" data-id="${client.id}" title="${hidden ? '恢复显示' : '隐藏此客户端'}" aria-label="${hidden ? '恢复显示' : '隐藏'} ${esc(client.displayName)}">${actionHidden}</button>
            </div>
          </div>
        </div>
        <div class="track-wrap">
          <div class="track">${segments}${nowLine}</div>
        </div>
      </article>`;
  }

  function renderEmpty() {
    const data = state.data;
    const scoped = data.clients.filter((c) => inRouter(c));
    let icon = I.empty;
    let title = '';
    let text = '';
    let actions = [];

    if (!data.routers.length) {
      title = '还没有添加路由器';
      text = '添加一台路由器后，系统会定时采集客户端在线状态，并绘制 24 小时时间线。支持 OpenWrt、TP-Link、H3C、小米、华硕、通用 JSON 接口和内置演示数据。';
      actions = [
        { key: 'add', label: '添加路由器', primary: true },
        { key: 'demo', label: '先看演示数据' },
      ];
    } else if (!scoped.length) {
      if (state.routerId !== 'all') {
        title = '这台路由器还没有记录';
        text = '等待下一次采集，或切换到「全部路由器」查看其他设备。';
        actions = [
          { key: 'all-routers', label: '查看全部' },
          { key: 'refresh', label: '立即刷新' },
        ];
      } else if (data.date !== data.today) {
        title = '这一天没有在线记录';
        text = '可能是当天没有客户端在线，或路由器尚未开始采集。选择其他日期看看。';
        actions = [{ key: 'today', label: '回到今天', primary: true }];
      } else {
        const broken = data.routers.filter((r) => r.enabled && r.lastError);
        if (broken.length) {
          title = '路由器采集异常';
          text = `最近一次采集失败：${broken[0].lastError || '未知错误'}。请检查地址、账号或网络连通性。`;
          actions = [
            { key: 'edit', label: '检查路由器', primary: true },
            { key: 'refresh', label: '重试' },
          ];
        } else {
          title = '正在等待第一台客户端';
          text = '路由器连接正常，采集到在线客户端后会自动显示在这里。演示路由器会立即生成历史记录。';
          actions = [
            { key: 'refresh', label: '立即刷新', primary: true },
            { key: 'edit', label: '检查路由器' },
          ];
        }
      }
    } else if (state.search.trim()) {
      title = '没有匹配的客户端';
      text = `当前筛选条件下找不到「${state.search.trim()}」，试试其他名称、IP 或 MAC。`;
      actions = [{ key: 'clear-search', label: '清除搜索', primary: true }];
    } else if (!state.showHidden && scoped.every((c) => c.hidden)) {
      title = '所有客户端都被隐藏了';
      text = '打开右上角的「显示已隐藏」，即可查看并恢复这些客户端。';
      actions = [{ key: 'show-hidden', label: '显示已隐藏', primary: true }];
    } else if (
      data.date === data.today
      && !state.showOffline
      && scoped.some((c) => !c.hidden)
      && scoped.filter((c) => !c.hidden).every((c) => !c.online)
    ) {
      title = '当前没有在线设备';
      text = '离线设备已按开关隐藏。打开「显示离线」可以查看它们今天的在线记录。';
      actions = [
        { key: 'show-offline', label: '显示离线设备', primary: true },
        { key: 'refresh', label: '刷新' },
      ];
    } else {
      title = '没有可显示的记录';
      text = '调整筛选条件，或选择其他日期查看。';
      actions = [{ key: 'refresh', label: '刷新' }];
    }

    els.emptyState.innerHTML = `
      <div class="empty-icon">${icon}</div>
      <h3>${esc(title)}</h3>
      <p>${esc(text)}</p>
      <div class="empty-actions">
        ${actions.map((action) => `<button class="btn ${action.primary ? 'primary' : 'ghost'}" type="button" data-empty-action="${action.key}">${esc(action.label)}</button>`).join('')}
      </div>`;
  }

  function renderFatal(message) {
    els.timeline.hidden = true;
    els.clientRows.innerHTML = '';
    els.emptyState.hidden = false;
    els.emptyState.innerHTML = `
      <div class="empty-icon">${I.empty}</div>
      <h3>无法加载监控数据</h3>
      <p>${esc(message)}</p>
      <div class="empty-actions"><button class="btn primary" type="button" data-empty-action="refresh">重试</button></div>`;
    els.timelineSub.textContent = '连接服务失败';
  }

  function renderLoading() {
    const ticks = Array.from({ length: 13 }, (_, index) => {
      const hour = index * 2;
      return `<span class="axis-tick ${index === 0 ? 'first' : ''} ${index === 12 ? 'last' : ''}" style="left:${(index * 100) / 12}%">${String(hour).padStart(2, '0')}:00</span>`;
    }).join('');
    els.axisTrack.innerHTML = ticks;
    els.clientRows.innerHTML = Array.from({ length: 6 }, () => `
      <div class="skeleton-row">
        <div class="skeleton-left">
          <div class="skeleton-avatar shimmer"></div>
          <div class="skeleton-lines">
            <div class="skeleton-line shimmer" style="width:55%"></div>
            <div class="skeleton-line shimmer"></div>
          </div>
        </div>
        <div class="skeleton-track shimmer"></div>
      </div>`).join('');
    els.timeline.hidden = false;
    els.emptyState.hidden = true;
    els.timelineSub.textContent = '正在读取监控记录…';
  }

  // ---------- modals ----------
  function syncBodyLock() {
    const open = els.modalRoot.childElementCount > 0 || els.confirmRoot.childElementCount > 0;
    document.body.classList.toggle('modal-open', open);
  }

  function closeModal() {
    els.modalRoot.innerHTML = '';
    syncBodyLock();
  }

  function openDataModal() {
    const clients = [...(state.data?.clients || [])].sort((left, right) =>
      `${left.routerName}\u0000${left.displayName}`.localeCompare(`${right.routerName}\u0000${right.displayName}`, 'zh-CN'),
    );
    const scopeOptions = [
      '<option value="">全部设备（完整数据库）</option>',
      ...clients.map((client) => `<option value="${client.id}">${esc(client.routerName)} · ${esc(client.displayName)}</option>`),
    ].join('');
    els.modalRoot.innerHTML = `
      <div class="modal-overlay" id="dataOverlay">
        <div class="modal">
          <div class="modal-head">
            <div>
              <h3>数据库备份、恢复与清理</h3>
              <p>迁移、备份或在设备间同步配置和监控记录</p>
            </div>
            <button class="modal-close" type="button" data-close aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <div class="data-card">
              <div>
                <h4>导出数据库</h4>
                <p>可下载完整数据库，或只导出单台设备及其历史记录。</p>
                <label class="data-scope">
                  <span>下载范围</span>
                  <select id="backupScope">${scopeOptions}</select>
                </label>
                <p class="data-scope-desc" id="backupScopeDesc">完整数据库包含所有路由器、客户端和在线记录。</p>
              </div>
              <button class="btn primary small" type="button" id="backupBtn">下载 .db 文件</button>
            </div>
            <div class="data-card">
              <div>
                <h4>导入数据库</h4>
                <p>会覆盖当前所有路由器、客户端和记录。导入前建议先导出一份备份。</p>
              </div>
              <button class="btn danger small" type="button" id="restoreBtn">选择文件并恢复</button>
              <input type="file" id="restoreInput" accept=".db,.sqlite,.sqlite3,application/octet-stream" hidden>
              <div class="data-status" id="restoreStatus"></div>
            </div>
            <div class="data-card data-card-danger">
              <div>
                <h4>删除数据库</h4>
                <p>清空所有路由器配置、客户端和全部历史记录。删除前会自动生成一份服务器备份。</p>
              </div>
              <button class="btn danger small" type="button" id="resetDbBtn">删除数据库</button>
              <div class="data-status" id="resetStatus"></div>
            </div>
            <p class="hint data-warning">数据库包含明文路由器密码。请勿把导出的 .db 文件上传到公共网盘或提交到 Git 仓库。</p>
          </div>
          <div class="modal-foot">
            <span class="spacer"></span>
            <button class="btn ghost" type="button" data-close>关闭</button>
          </div>
        </div>
      </div>`;

    const overlay = $('#dataOverlay', els.modalRoot);
    $$('[data-close]', overlay).forEach((button) => button.addEventListener('click', closeModal));
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) closeModal();
    });
    const scope = $('#backupScope', overlay);
    const scopeDesc = $('#backupScopeDesc', overlay);
    scope.addEventListener('change', () => {
      const client = clients.find((item) => String(item.id) === scope.value);
      scopeDesc.textContent = client
        ? `仅包含 ${client.displayName}、所属路由器配置和它的历史在线记录。`
        : '完整数据库包含所有路由器、客户端和在线记录。';
    });
    $('#backupBtn', overlay).addEventListener('click', () => {
      showToast('正在生成数据库备份…');
      window.location.href = scope.value
        ? `/api/backup?client_id=${encodeURIComponent(scope.value)}`
        : '/api/backup';
    });

    const fileInput = $('#restoreInput', overlay);
    const status = $('#restoreStatus', overlay);
    $('#restoreBtn', overlay).addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', async () => {
      const file = fileInput.files?.[0];
      fileInput.value = '';
      if (!file) return;
      const confirmed = await confirmDialog({
        title: '恢复数据库',
        message: `确定用 <b>${esc(file.name)}</b>（${(file.size / 1024 / 1024).toFixed(2)} MB）覆盖当前数据库吗？此操作无法撤销。`,
        confirmText: '覆盖并恢复',
      });
      if (!confirmed) return;
      status.className = 'data-status';
      status.textContent = '正在导入数据库…';
      try {
        const response = await fetch('/api/restore', {
          method: 'POST',
          headers: { 'Content-Type': 'application/octet-stream' },
          body: await file.arrayBuffer(),
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.error || `恢复失败（HTTP ${response.status}）`);
        closeModal();
        state.routerId = 'all';
        showToast('数据库已恢复，正在重新加载');
        await loadDay({ silent: true });
      } catch (error) {
        status.className = 'data-status is-error';
        status.textContent = error.message;
      }
    });

    const resetStatus = $('#resetStatus', overlay);
    $('#resetDbBtn', overlay).addEventListener('click', async () => {
      const confirmed = await confirmDialog({
        title: '删除数据库',
        message: '这会删除<b>所有路由器配置、管理密码、客户端和全部历史记录</b>。<br><br>删除前会自动生成一份服务器备份，但当前面板会变为空。确定继续吗？',
        confirmText: '删除数据库',
      });
      if (!confirmed) return;
      const button = $('#resetDbBtn', overlay);
      button.disabled = true;
      resetStatus.className = 'data-status';
      resetStatus.textContent = '正在生成自动备份并删除…';
      try {
        const result = await api('/api/database/reset', { method: 'POST', body: {} });
        const url = `/api/database/backups/${encodeURIComponent(result.backup)}`;
        resetStatus.className = 'data-status';
        resetStatus.innerHTML = `已删除数据库。自动备份：<b>${esc(result.backup)}</b> <a class="backup-download" href="${url}">下载备份</a>`;
        state.routerId = 'all';
        showToast('数据库已删除，自动备份已保存');
        await loadDay({ silent: true });
      } catch (error) {
        resetStatus.className = 'data-status is-error';
        resetStatus.textContent = error.message;
        button.disabled = false;
      }
    });
    syncBodyLock();
  }

  async function openClientDetail(client) {
    els.modalRoot.innerHTML = `
      <div class="modal-overlay" id="detailOverlay">
        <div class="modal detail-modal">
          <div class="detail-loading"><span class="spinner"></span>正在读取设备详情…</div>
        </div>
      </div>`;
    syncBodyLock();
    $('#detailOverlay', els.modalRoot)?.addEventListener('click', (event) => {
      if (event.target.id === 'detailOverlay') closeModal();
    });
    try {
      const detail = await api(`/api/clients/${client.id}?date=${encodeURIComponent(state.date)}&days=7`);
      renderClientDetail(detail);
    } catch (error) {
      closeModal();
      showToast(error.message, { error: true });
    }
  }

  function renderClientDetail(detail) {
    const client = detail.client;
    const isToday = detail.date === detail.today;
    const span = Math.max(1, detail.dayEnd - detail.dayStart);
    const segments = detail.segments.map(([start, end]) => {
      const left = Math.max(0, Math.min(100, ((start - detail.dayStart) / span) * 100));
      const right = Math.max(0, Math.min(100, ((end - detail.dayStart) / span) * 100));
      return `<div class="seg" style="left:${left.toFixed(4)}%;width:${Math.max(right - left, 0.08).toFixed(4)}%"></div>`;
    }).join('');
    const days = detail.days.slice().reverse().map((day) => {
      const { month, day: dayNumber, weekday } = dateParts(day.date);
      const width = Math.max(0, Math.min(100, (day.totalSec / Math.max(1, detail.dayEnd - detail.dayStart)) * 100));
      return `
        <button class="detail-day ${day.date === detail.date ? 'is-selected' : ''}" type="button" data-detail-date="${day.date}">
          <span class="detail-day-date">${month}月${dayNumber}日 ${WEEKDAYS[weekday]}</span>
          <span class="detail-day-bar"><span class="detail-day-fill" style="width:${width.toFixed(3)}%"></span></span>
          <span class="detail-day-total">${day.totalSec ? fmtDuration(day.totalSec, true) : '—'}</span>
        </button>`;
    }).join('');

    els.modalRoot.innerHTML = `
      <div class="modal-overlay" id="detailOverlay">
        <div class="modal detail-modal">
          <div class="modal-head">
            <div class="detail-head">
              <div class="avatar" style="--hue:${hashHue(client.mac)}">${esc(initials(client.displayName))}</div>
              <div class="detail-head-main">
                <div class="detail-name">
                  <h3>${esc(client.displayName)}</h3>
                  ${client.hidden ? '<span class="badge hidden">已隐藏</span>' : ''}
                  ${isToday ? (client.online ? '<span class="badge online">在线</span>' : '<span class="badge offline">离线</span>') : '<span class="badge offline">历史</span>'}
                </div>
                <p class="detail-sub">${esc(client.routerName)} · ${esc(KIND_LABELS[client.routerKind] || client.routerKind)}</p>
              </div>
            </div>
            <button class="modal-close" type="button" data-close-detail aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <div class="detail-grid">
              <div class="detail-item"><span>连接方式</span><b>${esc(connectionTypeLabel(client))}</b></div>
              <div class="detail-item"><span>频段 / 信道</span><b>${esc([client.band, client.channel ? `信道 ${client.channel}` : ''].filter(Boolean).join(' · ') || '—')}</b></div>
              <div class="detail-item"><span>协商速率</span><b>${esc(rateLabel(client))}</b></div>
              <div class="detail-item"><span>信号</span><b>${esc(signalLabel(client.signal))}</b></div>
              <div class="detail-item"><span>IP 地址</span><b>${esc(client.ip || '—')}</b></div>
              <div class="detail-item"><span>MAC 地址</span><b class="mono">${esc(client.mac)}</b></div>
              <div class="detail-item"><span>首次发现</span><b>${esc(fmtDateTime(client.firstSeen))}</b></div>
              <div class="detail-item"><span>最后在线</span><b>${esc(fmtDateTime(client.lastSeen))}</b></div>
            </div>

            <section class="detail-section">
              <div class="detail-section-head">
                <h4>${detail.date === detail.today ? '今日在线' : '当日在线'}</h4>
                <div class="detail-total">${esc(fmtDuration(detail.totalSec))}<small>${detail.date}</small></div>
              </div>
              <div class="detail-track">${segments}</div>
              <div class="detail-axis"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>24:00</span></div>
            </section>

            <section class="detail-section">
              <div class="detail-section-head"><h4>最近 7 天</h4><span class="detail-sub">点击日期切换查看</span></div>
              <div class="detail-days">${days}</div>
            </section>

            <div class="detail-actions">
              <button class="btn ghost small" type="button" data-detail-action="rename">${I.edit} 编辑</button>
              <button class="btn ghost small" type="button" data-detail-action="hide">${client.hidden ? I.eye : I.eyeOff} ${client.hidden ? '恢复显示' : '隐藏设备'}</button>
              <span class="spacer"></span>
              <button class="btn subtle small" type="button" data-close-detail>关闭</button>
            </div>
          </div>
        </div>
      </div>`;

    const overlay = $('#detailOverlay', els.modalRoot);
    const close = () => closeModal();
    $$('[data-close-detail]', overlay).forEach((button) => button.addEventListener('click', close));
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) close();
    });
    $$('[data-detail-date]', overlay).forEach((button) => {
      button.addEventListener('click', () => {
        const value = button.dataset.detailDate;
        closeModal();
        if (value !== state.date) loadDay({ date: value, silent: true });
      });
    });
    $('[data-detail-action="rename"]', overlay)?.addEventListener('click', () => openRenameModal(client));
    $('[data-detail-action="hide"]', overlay)?.addEventListener('click', () => {
      closeModal();
      toggleHidden(client, !client.hidden);
    });
    syncBodyLock();
  }

  function fmtDateTime(ts) {
    if (!ts) return '—';
    const tz = state.data?.timezone || 'Asia/Shanghai';
    const formatter = new Intl.DateTimeFormat('zh-CN', {
      timeZone: tz,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
    return formatter.format(new Date(Number(ts) * 1000));
  }

  function openRouterModal(router = null) {
    const isEdit = Boolean(router);
    let kind = router?.kind || 'openwrt';
    const kindSummary = {
      openwrt: '通过 ubus / LuCI 读取无线客户端，适合 OpenWrt、ImmortalWrt、LEDE。',
      tplink: '适用于 TL-WDR6500 等使用 dynaform 接口的 TP-Link 家用路由器。',
      h3c: '适用于 H3C Magic NX54 等机型，使用管理密码登录。',
      xiaomi: '适用于小米 / 红米 MiWiFi 路由器，支持 SHA1 与新版 SHA256 登录（实验）。',
      asus: '适用于 ASUSWRT 路由器，使用经典 login.cgi 接口（实验）。',
      json: '适用于自定义脚本、软路由或其他品牌导出的客户端 JSON 接口。',
      demo: '无需硬件，自动生成 7 台模拟设备与最近 14 天记录。',
    };

    els.modalRoot.innerHTML = `
      <div class="modal-overlay" id="routerOverlay">
        <form class="modal" id="routerForm" autocomplete="off" novalidate>
          <div class="modal-head">
            <div>
              <h3>${isEdit ? '编辑路由器' : '添加路由器'}</h3>
              <p>${isEdit ? '修改连接信息与采集频率' : '选择路由器品牌，填写地址与凭据'}</p>
            </div>
            <button class="modal-close" type="button" data-close aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <label class="field">
              <span>路由器类型 / 品牌</span>
              <select name="kind" id="routerKind" class="router-kind-select">
                <optgroup label="常见家用路由器">
                  <option value="openwrt">OpenWrt / ImmortalWrt / LEDE</option>
                  <option value="tplink">TP-Link（WDR / Archer 旧版）</option>
                  <option value="h3c">H3C Magic（NX54 等）</option>
                  <option value="xiaomi">小米 / 红米 MiWiFi</option>
                  <option value="asus">华硕 ASUSWRT</option>
                </optgroup>
                <optgroup label="其他">
                  <option value="json">通用 JSON API</option>
                  <option value="demo">演示数据</option>
                </optgroup>
              </select>
              <span class="hint" id="kindSummary">${esc(kindSummary[kind] || '')}</span>
            </label>

            <label class="field">
              <span>名称</span>
              <input name="name" type="text" maxlength="80" value="${esc(router?.name || '')}" placeholder="例如：客厅路由器">
            </label>

            <label class="field" data-kind-field="url">
              <span>路由器地址</span>
              <input name="url" type="text" maxlength="500" value="${esc(router?.url || '')}" placeholder="http://192.168.1.1" spellcheck="false">
            </label>

            <div class="field-row" data-kind-field="credentials">
              <label class="field" data-kind-field="username">
                <span>用户名</span>
                <input name="username" type="text" maxlength="120" value="${esc(router?.username || '')}" placeholder="root" spellcheck="false">
              </label>
              <label class="field" data-kind-field="password">
                <span>管理密码</span>
                <input name="password" type="password" maxlength="300" placeholder="${isEdit ? '已保存，留空不修改' : '路由器管理密码'}" spellcheck="false">
              </label>
            </div>

            <label class="field" data-kind-field="token">
              <span>访问 Token（可选）</span>
              <input name="token" type="password" maxlength="1000" placeholder="${isEdit ? '已保存，留空不修改' : 'Bearer Token'}" spellcheck="false">
              <span class="hint">以 Authorization: Bearer 发送；不需要鉴权时留空。</span>
            </label>

            <span class="hint" data-kind-hint="demo">将自动生成 7 台演示设备与最近 14 天的在线记录，用于体验时间线与统计。</span>
            <span class="hint" data-kind-hint="openwrt">需要开启 uhttpd 的 ubus 接口（默认 /ubus），并使用有读取权限的账号。仅统计 Wi-Fi 关联客户端。</span>
            <span class="hint" data-kind-hint="tplink">使用路由器管理密码登录，适用于 TL-WDR6500 / Archer 等 dynaform 接口机型。仅统计当前在线终端。</span>
            <span class="hint" data-kind-hint="h3c">使用 H3C Magic 管理密码登录，已适配 NX54 等机型。仅统计当前在线终端。</span>
            <span class="hint" data-kind-hint="xiaomi">使用小米路由器管理密码登录。不同固件登录算法不同，若提示登录失败请提供型号与固件版本。</span>
            <span class="hint" data-kind-hint="asus">使用华硕路由器管理账号登录。较新的固件可能使用 login_v2 接口，如提示登录失败请改用 JSON API。</span>
            <span class="hint" data-kind-hint="json">接口需返回 JSON 数组，或 {"clients":[...]}。字段支持 mac、ip、hostname、online。</span>

            <div class="field-row">
              <label class="field">
                <span>采集间隔（秒）</span>
                <input name="interval" type="number" min="10" max="3600" step="5" value="${router?.intervalSec || 30}">
              </label>
              <label class="check-row">
                <input type="checkbox" name="enabled" ${router?.enabled === false ? '' : 'checked'}>
                启用自动采集
              </label>
            </div>

            <div class="test-result" id="testResult" hidden></div>
          </div>
          <div class="modal-foot">
            ${isEdit ? '<button class="btn danger" type="button" data-delete>删除</button>' : ''}
            <span class="spacer"></span>
            <button class="btn ghost" type="button" data-close>取消</button>
            <button class="btn subtle" type="button" data-test>测试连接</button>
            <button class="btn primary" type="submit">${isEdit ? '保存修改' : '添加'}</button>
          </div>
        </form>
      </div>`;

    const overlay = $('#routerOverlay', els.modalRoot);
    const form = $('#routerForm', els.modalRoot);
    const result = $('#testResult', form);

    const syncKind = () => {
      const urlField = $('[data-kind-field="url"]', form);
      const credentials = $('[data-kind-field="credentials"]', form);
      const usernameField = $('[data-kind-field="username"]', form);
      const tokenField = $('[data-kind-field="token"]', form);
      const needsLogin = ['openwrt', 'tplink', 'h3c', 'xiaomi', 'asus'].includes(kind);
      urlField.hidden = kind === 'demo';
      credentials.hidden = !needsLogin;
      usernameField.hidden = !['openwrt', 'asus'].includes(kind);
      credentials.classList.toggle('single', !['openwrt', 'asus'].includes(kind));
      form.elements.username.placeholder = kind === 'asus' ? 'admin' : 'root';
      form.elements.password.placeholder = isEdit
        ? '已保存，留空不修改'
        : (kind === 'openwrt' ? 'OpenWrt 登录密码' : '路由器管理密码');
      tokenField.hidden = kind !== 'json';
      form.elements.kind.value = kind;
      $('#kindSummary', form).textContent = kindSummary[kind] || '';
      $$('[data-kind-hint]', form).forEach((hint) => {
        hint.hidden = hint.dataset.kindHint !== kind;
      });
    };

    const collect = () => ({
      kind,
      name: form.elements.name.value.trim(),
      url: form.elements.url.value.trim(),
      username: form.elements.username.value.trim(),
      password: form.elements.password.value,
      token: form.elements.token.value,
      intervalSec: Number(form.elements.interval.value || 30),
      enabled: form.elements.enabled.checked,
    });

    const validate = (body) => {
      if (kind !== 'demo' && !body.url) {
        showToast('请填写路由器地址', { error: true });
        form.elements.url.focus();
        return false;
      }
      if (kind === 'openwrt' && !body.username) {
        showToast('OpenWrt 需要填写用户名', { error: true });
        form.elements.username.focus();
        return false;
      }
      if (['tplink', 'h3c', 'xiaomi', 'asus'].includes(kind) && !body.password && !(isEdit && router?.hasPassword)) {
        showToast('请填写路由器管理密码', { error: true });
        form.elements.password.focus();
        return false;
      }
      if (!Number.isFinite(body.intervalSec) || body.intervalSec < 10 || body.intervalSec > 3600) {
        showToast('采集间隔需在 10 - 3600 秒之间', { error: true });
        form.elements.interval.focus();
        return false;
      }
      return true;
    };

    form.elements.kind.addEventListener('change', () => {
      kind = form.elements.kind.value;
      syncKind();
      result.hidden = true;
    });
    $$('[data-close]', overlay).forEach((button) => button.addEventListener('click', closeModal));
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) closeModal();
    });

    let testing = false;
    $('[data-test]', form).addEventListener('click', async () => {
      if (testing) return;
      const body = collect();
      if (!validate(body)) return;
      if (isEdit) body.id = router.id;
      testing = true;
      const button = $('[data-test]', form);
      button.disabled = true;
      result.hidden = false;
      result.className = 'test-result';
      result.innerHTML = '<span class="spinner" style="display:inline-block;vertical-align:-3px;margin-right:7px"></span>正在连接路由器…';
      try {
        const response = await api('/api/routers/test', { method: 'POST', body });
        if (response.ok) {
          const chips = (response.clients || []).slice(0, 8).map(
            (client) => `<span class="chip">${esc(client.hostname || client.mac)}</span>`,
          ).join('');
          const more = response.count > 8 ? `<span class="chip">+${response.count - 8}</span>` : '';
          result.className = 'test-result ok';
          result.innerHTML = `连接成功，发现 <b>${response.count}</b> 台在线客户端 · ${response.elapsedMs}ms${chips ? `<div class="chips">${chips}${more}</div>` : ''}`;
        } else {
          result.className = 'test-result err';
          result.innerHTML = `连接失败：${esc(response.error || '未知错误')}`;
        }
      } catch (error) {
        result.className = 'test-result err';
        result.innerHTML = `连接失败：${esc(error.message)}`;
      } finally {
        testing = false;
        button.disabled = false;
      }
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const body = collect();
      if (!validate(body)) return;
      const submit = $('button[type="submit"]', form);
      submit.disabled = true;
      const original = submit.textContent;
      submit.textContent = isEdit ? '保存中…' : '添加中…';
      try {
        const response = await api(
          isEdit ? `/api/routers/${router.id}` : '/api/routers',
          { method: isEdit ? 'PUT' : 'POST', body },
        );
        closeModal();
        if (!isEdit) state.routerId = String(response.router.id);
        showToast(isEdit ? '路由器设置已保存' : '路由器已添加，开始采集');
        await loadDay({ silent: true });
      } catch (error) {
        showToast(error.message, { error: true });
      } finally {
        submit.disabled = false;
        submit.textContent = original;
      }
    });

    if (isEdit) {
      $('[data-delete]', form).addEventListener('click', async () => {
        const confirmed = await confirmDialog({
          title: '删除路由器',
          message: `确定删除 <b>${esc(router.name)}</b> 吗？该路由器的客户端和全部在线记录也会被删除，此操作无法撤销。`,
          confirmText: '删除',
        });
        if (!confirmed) return;
        try {
          await api(`/api/routers/${router.id}`, { method: 'DELETE' });
          closeModal();
          if (String(state.routerId) === String(router.id)) state.routerId = 'all';
          showToast('路由器已删除');
          await loadDay({ silent: true });
        } catch (error) {
          showToast(error.message, { error: true });
        }
      });
    }

    syncKind();
    syncBodyLock();
    setTimeout(() => form.elements.name.focus(), 40);
  }

  function openRenameModal(client) {
    const online = isClientOnlineNow(client);
    els.modalRoot.innerHTML = `
      <div class="modal-overlay" id="renameOverlay">
        <form class="modal small" id="renameForm" autocomplete="off">
          <div class="modal-head">
            <div>
              <h3>编辑客户端</h3>
              <p>${esc(client.mac)} · ${esc(client.routerName)} · ${online ? '当前在线' : '当前离线'}</p>
            </div>
            <button class="modal-close" type="button" data-close aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <label class="field">
              <span>显示名称</span>
              <input name="name" type="text" maxlength="60" value="${esc(client.customName || '')}" placeholder="${esc(client.hostname || '输入自定义名称')}">
              <span class="hint">留空保存会恢复路由器上报的主机名。自定义名称只影响本系统显示。</span>
            </label>
            <div class="edit-delete">
              <div>
                <h4>删除客户端</h4>
                <p>${online ? '设备当前在线，离线后才能删除。' : '删除会同时移除该设备的全部历史在线记录，且无法撤销。'}</p>
              </div>
              <button class="btn danger small" type="button" data-delete ${online ? 'disabled' : ''}>删除客户端</button>
            </div>
          </div>
          <div class="modal-foot">
            ${client.customName ? '<button class="btn subtle" type="button" data-reset>恢复默认</button>' : ''}
            <span class="spacer"></span>
            <button class="btn ghost" type="button" data-close>取消</button>
            <button class="btn primary" type="submit">保存</button>
          </div>
        </form>
      </div>`;

    const overlay = $('#renameOverlay', els.modalRoot);
    const form = $('#renameForm', els.modalRoot);
    $$('[data-close]', overlay).forEach((button) => button.addEventListener('click', closeModal));
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) closeModal();
    });
    const reset = $('[data-reset]', form);
    if (reset) reset.addEventListener('click', () => { form.elements.name.value = ''; form.elements.name.focus(); });

    const deleteButton = $('[data-delete]', form);
    deleteButton?.addEventListener('click', async () => {
      if (online) return;
      const confirmed = await confirmDialog({
        title: '删除客户端',
        message: `确定删除 <b>${esc(client.displayName)}</b>（${esc(client.mac)}）吗？该设备的全部历史在线记录会一起删除，操作无法撤销。`,
        confirmText: '删除客户端',
      });
      if (!confirmed) return;
      deleteButton.disabled = true;
      try {
        await api(`/api/clients/${client.id}`, { method: 'DELETE' });
        closeModal();
        showToast(`已删除「${client.displayName}」`);
        await loadDay({ silent: true });
      } catch (error) {
        showToast(error.message, { error: true });
        deleteButton.disabled = false;
      }
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const name = form.elements.name.value.trim();
      const submit = $('button[type="submit"]', form);
      submit.disabled = true;
      try {
        await api(`/api/clients/${client.id}`, { method: 'PATCH', body: { customName: name } });
        closeModal();
        showToast(name ? `已重命名为「${name}」` : '已恢复默认名称');
        await loadDay({ silent: true });
      } catch (error) {
        showToast(error.message, { error: true });
      } finally {
        submit.disabled = false;
      }
    });

    syncBodyLock();
    setTimeout(() => {
      form.elements.name.focus();
      form.elements.name.select();
    }, 40);
  }

  function confirmDialog({ title, message, confirmText = '确认', danger = true }) {
    return new Promise((resolve) => {
      els.confirmRoot.innerHTML = `
        <div class="modal-overlay confirm-overlay" id="confirmOverlay">
          <div class="modal small" role="dialog" aria-modal="true" aria-label="${esc(title)}">
            <div class="modal-head">
              <div><h3>${esc(title)}</h3></div>
            </div>
            <p class="confirm-message">${message}</p>
            <div class="confirm-actions">
              <button class="btn ghost" type="button" data-cancel>取消</button>
              <button class="btn ${danger ? 'danger' : 'primary'}" type="button" data-confirm>${esc(confirmText)}</button>
            </div>
          </div>
        </div>`;
      const overlay = $('#confirmOverlay', els.confirmRoot);
      let settled = false;
      const finish = (value) => {
        if (settled) return;
        settled = true;
        els.confirmRoot.innerHTML = '';
        syncBodyLock();
        resolve(value);
      };
      $('[data-cancel]', overlay).addEventListener('click', () => finish(false));
      $('[data-confirm]', overlay).addEventListener('click', () => finish(true));
      overlay.addEventListener('click', (event) => {
        if (event.target === overlay) finish(false);
      });
      syncBodyLock();
      setTimeout(() => $('[data-confirm]', overlay)?.focus(), 30);
    });
  }

  function showToast(message, { error = false, action = '', onAction = null, timeout = 5000 } = {}) {
    els.toastRoot.innerHTML = '';
    const toast = document.createElement('div');
    toast.className = `toast ${error ? 'is-error' : ''}`;
    const text = document.createElement('span');
    text.className = 'toast-msg';
    text.textContent = message;
    toast.appendChild(text);
    if (action) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = action;
      button.addEventListener('click', () => {
        toast.remove();
        if (onAction) onAction();
      });
      toast.appendChild(button);
    }
    els.toastRoot.appendChild(toast);
    setTimeout(() => toast.remove(), timeout);
  }

  async function toggleHidden(client, hidden) {
    try {
      await api(`/api/clients/${client.id}`, { method: 'PATCH', body: { hidden } });
      await loadDay({ silent: true });
      showToast(hidden ? `已隐藏「${client.displayName}」` : `已显示「${client.displayName}」`, {
        action: '撤销',
        onAction: () => toggleHidden(client, !hidden),
      });
    } catch (error) {
      showToast(error.message, { error: true });
    }
  }

  async function createDemoRouter() {
    try {
      const response = await api('/api/routers', {
        method: 'POST',
        body: { kind: 'demo', name: '演示路由器', intervalSec: 30 },
      });
      state.routerId = String(response.router.id);
      await loadDay({ silent: true });
      showToast('演示路由器已创建，含最近 14 天记录');
    } catch (error) {
      showToast(error.message, { error: true });
    }
  }

  // ---------- events ----------
  function bindEvents() {
    els.addRouterBtn.addEventListener('click', () => openRouterModal());
    els.dataBtn.addEventListener('click', openDataModal);
    els.exportBtn.addEventListener('click', () => {
      if (!state.date) return;
      window.location.href = `/api/export.csv?date=${encodeURIComponent(state.date)}`;
    });
    els.prevDay.addEventListener('click', () => {
      if (!state.date) return;
      closeDatePopover();
      const previous = adjacentAvailable(state.date, -1);
      if (previous) loadDay({ date: previous, silent: true });
    });
    els.nextDay.addEventListener('click', () => {
      if (!state.date) return;
      closeDatePopover();
      const next = adjacentAvailable(state.date, 1);
      if (next) loadDay({ date: next, silent: true });
    });
    els.todayBtn.addEventListener('click', () => {
      closeDatePopover();
      if (state.today) loadDay({ date: state.today, silent: true });
    });
    els.dateDisplay.addEventListener('click', () => {
      if (els.datePopover.hidden) openDatePopover();
      else closeDatePopover();
    });
    els.calPrev.addEventListener('click', () => {
      state.calMonth = shiftMonth(state.calMonth, -1);
      renderCalendar();
    });
    els.calNext.addEventListener('click', () => {
      const next = shiftMonth(state.calMonth, 1);
      if (next <= monthStart(state.today)) {
        state.calMonth = next;
        renderCalendar();
      }
    });
    els.calGrid.addEventListener('click', (event) => {
      const button = event.target.closest('[data-cal-date]');
      if (!button || button.disabled) return;
      const value = button.dataset.calDate;
      closeDatePopover();
      if (value !== state.date) loadDay({ date: value, silent: true });
    });
    els.calToday.addEventListener('click', () => {
      closeDatePopover();
      if (state.date !== state.today) loadDay({ date: state.today, silent: true });
    });
    els.calYesterday.addEventListener('click', () => {
      closeDatePopover();
      const previous = adjacentAvailable(state.today, -1);
      if (previous) loadDay({ date: previous, silent: true });
    });

    els.showHidden.addEventListener('change', () => {
      state.showHidden = els.showHidden.checked;
      writePref('rm.showHidden', state.showHidden ? '1' : '0');
      renderTimeline();
      els.hiddenCount.textContent = String(state.data?.clients.filter((c) => c.hidden).length || 0);
    });
    els.showOffline.addEventListener('change', () => {
      state.showOffline = els.showOffline.checked;
      writePref('rm.showOffline', state.showOffline ? '1' : '0');
      renderTimeline();
    });
    els.sortSelect.addEventListener('change', () => {
      state.sortMode = els.sortSelect.value;
      writePref('rm.sortMode', state.sortMode);
      renderTimeline();
    });

    els.searchInput.addEventListener('input', debounce(() => {
      state.search = els.searchInput.value;
      renderTimeline();
    }, 120));

    els.routerTabs.addEventListener('click', (event) => {
      const edit = event.target.closest('[data-edit]');
      if (edit) {
        const router = state.data?.routers.find((r) => String(r.id) === String(edit.dataset.edit));
        if (router) openRouterModal(router);
        return;
      }
      const main = event.target.closest('.tab-main');
      if (!main) return;
      const tab = main.closest('.router-tab');
      if (!tab) return;
      state.routerId = tab.dataset.router;
      render();
    });

    els.clientRows.addEventListener('click', (event) => {
      const groupEdit = event.target.closest('[data-edit-router]');
      if (groupEdit) {
        const router = state.data?.routers.find((r) => String(r.id) === String(groupEdit.dataset.editRouter));
        if (router) openRouterModal(router);
        return;
      }
      const button = event.target.closest('[data-action]');
      if (!button) return;
      const client = state.data?.clients.find((c) => c.id === Number(button.dataset.id));
      if (!client) return;
      if (button.dataset.action === 'rename') openRenameModal(client);
      else if (button.dataset.action === 'toggle-hide') toggleHidden(client, !client.hidden);
      else if (button.dataset.action === 'details') openClientDetail(client);
    });

    const clearDropTargets = () => {
      state.dragId = null;
      $$('.client-row.dragging, .client-row.drop-target', els.clientRows).forEach((row) => {
        row.classList.remove('dragging', 'drop-target');
      });
    };

    els.clientRows.addEventListener('dragstart', (event) => {
      const handle = event.target.closest('[data-drag-handle]');
      if (!handle) {
        event.preventDefault();
        return;
      }
      if (state.sortMode !== 'stable') {
        event.preventDefault();
        showToast('请切换到「稳定顺序」后再拖拽', { error: true });
        return;
      }
      const id = Number(handle.dataset.id);
      const row = handle.closest('.client-row');
      state.dragId = id;
      row?.classList.add('dragging');
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', String(id));
    });

    els.clientRows.addEventListener('dragover', (event) => {
      if (!state.dragId) return;
      const row = event.target.closest('.client-row');
      if (!row) return;
      const dragged = state.data?.clients.find((c) => c.id === state.dragId);
      const target = state.data?.clients.find((c) => c.id === Number(row.dataset.clientId));
      if (!dragged || !target || target.id === dragged.id) return;
      if (target.routerId !== dragged.routerId) return;
      if (target.hidden !== dragged.hidden) return;
      if (state.data.date === state.data.today && target.online !== dragged.online) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      $$('.client-row.drop-target', els.clientRows).forEach((item) => item.classList.remove('drop-target'));
      row.classList.add('drop-target');
    });

    els.clientRows.addEventListener('drop', async (event) => {
      if (!state.dragId) return;
      event.preventDefault();
      const row = event.target.closest('.client-row');
      const dragged = state.data?.clients.find((c) => c.id === state.dragId);
      const target = state.data?.clients.find((c) => c.id === Number(row?.dataset.clientId));
      if (!dragged || !target || target.id === dragged.id) {
        clearDropTargets();
        return;
      }
      if (target.routerId !== dragged.routerId || target.hidden !== dragged.hidden) {
        clearDropTargets();
        return;
      }
      if (state.data.date === state.data.today && target.online !== dragged.online) {
        clearDropTargets();
        return;
      }
      const ordered = sortClients(
        state.data.clients.filter((client) => client.routerId === dragged.routerId),
        state.data.date === state.data.today,
      );
      const fromIndex = ordered.findIndex((client) => client.id === dragged.id);
      if (fromIndex < 0) {
        clearDropTargets();
        return;
      }
      ordered.splice(fromIndex, 1);
      let targetIndex = ordered.findIndex((client) => client.id === target.id);
      if (targetIndex < 0) targetIndex = ordered.length;
      const rect = row.getBoundingClientRect();
      if (event.clientY > rect.top + rect.height / 2) targetIndex += 1;
      ordered.splice(targetIndex, 0, dragged);
      ordered.forEach((client, index) => { client.sortOrder = index + 1; });
      clearDropTargets();
      render();
      try {
        await api(`/api/routers/${dragged.routerId}/order`, {
          method: 'PATCH',
          body: { ids: ordered.map((client) => client.id) },
        });
        showToast('设备顺序已保存');
      } catch (error) {
        showToast(error.message, { error: true });
        await loadDay({ silent: true });
      }
    });

    els.clientRows.addEventListener('dragend', clearDropTargets);

    els.emptyState.addEventListener('click', (event) => {
      const button = event.target.closest('[data-empty-action]');
      if (!button) return;
      const action = button.dataset.emptyAction;
      if (action === 'add') openRouterModal();
      else if (action === 'demo') createDemoRouter();
      else if (action === 'refresh') loadDay({ silent: true });
      else if (action === 'clear-search') {
        els.searchInput.value = '';
        state.search = '';
        renderTimeline();
      } else if (action === 'show-hidden') {
        state.showHidden = true;
        els.showHidden.checked = true;
        writePref('rm.showHidden', '1');
        renderTimeline();
      } else if (action === 'show-offline') {
        state.showOffline = true;
        els.showOffline.checked = true;
        writePref('rm.showOffline', '1');
        renderTimeline();
      } else if (action === 'today') {
        loadDay({ date: state.today, silent: true });
      } else if (action === 'all-routers') {
        state.routerId = 'all';
        render();
      } else if (action === 'edit') {
        const router = scopedRouters()[0] || state.data?.routers[0];
        if (router) openRouterModal(router);
      }
    });

    els.clientRows.addEventListener('pointermove', (event) => {
      const seg = event.target.closest('.seg');
      if (!seg) {
        hideTooltip();
        return;
      }
      const start = Number(seg.dataset.start);
      const end = Number(seg.dataset.end);
      showTooltip(event.clientX, event.clientY, `
        <span class="tooltip-time">${fmtTime(start)} – ${fmtTime(end)}</span>
        <b>${fmtDuration(end - start)}</b>
        <span class="tooltip-sub">${esc(seg.dataset.name)}</span>`);
    });
    els.clientRows.addEventListener('pointerleave', hideTooltip);

    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (!els.datePopover.hidden) {
        closeDatePopover();
        return;
      }
      if (els.confirmRoot.firstElementChild) {
        $('[data-cancel]', els.confirmRoot)?.click();
      } else if (els.modalRoot.firstElementChild) {
        closeModal();
      }
      hideTooltip();
    });

    document.addEventListener('click', (event) => {
      if (els.datePopover.hidden) return;
      if (els.datePopover.contains(event.target) || els.dateDisplay.contains(event.target)) return;
      closeDatePopover();
    });

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && state.data && state.date === state.today) {
        loadDay({ silent: true });
      }
    });

    window.addEventListener('resize', hideTooltip);
  }

  function showTooltip(x, y, html) {
    const tooltip = els.tooltip;
    tooltip.innerHTML = html;
    tooltip.hidden = false;
    const maxX = window.innerWidth - 230;
    tooltip.style.left = `${Math.max(10, Math.min(x, maxX))}px`;
    tooltip.style.top = `${Math.max(50, y - 8)}px`;
  }

  function hideTooltip() {
    els.tooltip.hidden = true;
  }

  function init() {
    els.routerTabs = $('#routerTabs');
    els.dateLabel = $('#dateLabel');
    els.dateWeekday = $('#dateWeekday');
    els.dateDisplay = $('#dateDisplay');
    els.datePopover = $('#datePopover');
    els.calMonth = $('#calMonth');
    els.calGrid = $('#calGrid');
    els.calPrev = $('#calPrev');
    els.calNext = $('#calNext');
    els.calToday = $('#calToday');
    els.calYesterday = $('#calYesterday');
    els.calHint = $('#calHint');
    els.prevDay = $('#prevDay');
    els.nextDay = $('#nextDay');
    els.todayBtn = $('#todayBtn');
    els.stats = $('#stats');
    els.timeline = $('#timeline');
    els.timelineScroll = $('#timelineScroll');
    els.axisTrack = $('#axisTrack');
    els.clientRows = $('#clientRows');
    els.emptyState = $('#emptyState');
    els.timelineSub = $('#timelineSub');
    els.hiddenCount = $('#hiddenCount');
    els.offlineCount = $('#offlineCount');
    els.offlineSwitchWrap = $('#offlineSwitchWrap');
    els.showHidden = $('#showHidden');
    els.showOffline = $('#showOffline');
    els.sortSelect = $('#sortSelect');
    els.searchInput = $('#searchInput');
    els.addRouterBtn = $('#addRouterBtn');
    els.exportBtn = $('#exportBtn');
    els.dataBtn = $('#dataBtn');
    els.livePill = $('#livePill');
    els.liveText = $('#liveText');
    els.legendRange = $('#legendRange');
    els.footHint = $('#footHint');
    els.footMeta = $('#footMeta');
    els.versionText = $('#versionText');
    els.tzText = $('#tzText');
    els.tooltip = $('#tooltip');
    els.modalRoot = $('#modalRoot');
    els.confirmRoot = $('#confirmRoot');
    els.toastRoot = $('#toastRoot');

    state.showHidden = readPref('rm.showHidden', '0') === '1';
    state.showOffline = readPref('rm.showOffline', '1') !== '0';
    state.sortMode = readPref('rm.sortMode', 'stable');
    if (!['stable', 'name', 'duration', 'lastSeen'].includes(state.sortMode)) state.sortMode = 'stable';

    bindEvents();
    renderLoading();
    loadDay();

    state.timer = setInterval(() => {
      if (state.data && state.date === state.today && document.visibilityState === 'visible') {
        loadDay({ silent: true });
      }
    }, 20000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
