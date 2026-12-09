/**
 * DOM smoke test for the monitor UI. Requires jsdom:
 *   npm install --prefix .uicheck --no-save jsdom
 *   node tests/ui_smoke.mjs
 */
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { JSDOM, VirtualConsole } = require('../.uicheck/node_modules/jsdom');

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8787';
const html = readFileSync(new URL('../app/static/index.html', import.meta.url), 'utf8');
const appJs = readFileSync(new URL('../app/static/app.js', import.meta.url), 'utf8');

const errors = [];
const virtualConsole = new VirtualConsole();
virtualConsole.on('jsdomError', (error) => errors.push(`jsdom: ${error.message}`));
virtualConsole.on('error', (...args) => errors.push(`console: ${args.join(' ')}`));

const dom = new JSDOM(html, {
  url: `${BASE}/`,
  runScripts: 'outside-only',
  pretendToBeVisual: true,
  virtualConsole,
});
const { window } = dom;
window.fetch = (input, init) => fetch(new URL(input, BASE), init);
window.addEventListener('error', (event) => errors.push(`window: ${event.message}`));
window.eval(appJs);

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = [];
function check(name, condition, detail = '') {
  results.push({ name, ok: Boolean(condition), detail });
}

await wait(1800);

const document = window.document;
const rows = () => document.querySelectorAll('.client-row');
const text = (selector) => document.querySelector(selector)?.textContent?.trim() || '';

check('stat cards rendered', document.querySelectorAll('#stats .stat-card').length === 4);
check('router tab rendered', document.querySelectorAll('.router-tab').length >= 2);
check('client rows rendered', rows().length === 7, `rows=${rows().length}`);
check('router group rendered', document.querySelectorAll('.router-group').length === 1);
check('router group header rendered', Boolean(document.querySelector('.router-group-head')));
check('axis ticks rendered', document.querySelectorAll('.axis-tick').length === 13);
check('timeline segments rendered', document.querySelectorAll('.seg').length > 0, `segments=${document.querySelectorAll('.seg').length}`);
check('online badges rendered', document.querySelectorAll('.badge.online').length >= 2);
check('avatar rendered', document.querySelectorAll('.avatar').length === 7);
check('connection icons rendered', document.querySelectorAll('.duration-link').length === 7);
check('drag handles rendered', document.querySelectorAll('.drag-handle').length === 7);
const offlineRow = document.querySelector('.client-row .badge.offline')?.closest('.client-row');
if (offlineRow) {
  offlineRow.querySelector('[data-action="rename"]').click();
  await wait(100);
  check('offline client can be deleted', Boolean(document.querySelector('#renameOverlay [data-delete]:not([disabled])')));
  document.querySelector('#renameOverlay .modal-close').click();
  await wait(100);
}
check('total duration shown', /小时|分钟/.test(text('.duration b')));
check('date label rendered', /\d{4}年\d{1,2}月\d{1,2}日/.test(text('#dateLabel')), text('#dateLabel'));
const initialDateLabel = text('#dateLabel');

// Offline toggle should hide only offline clients.
const offlineCount = Number(text('#offlineCount'));
check('offline count shown', offlineCount > 0, text('#offlineCount'));
const offlineToggle = document.querySelector('#showOffline');
offlineToggle.checked = false;
offlineToggle.dispatchEvent(new window.Event('change', { bubbles: true }));
await wait(200);
check('offline toggle hides devices', rows().length === 7 - offlineCount, `rows=${rows().length}`);
offlineToggle.checked = true;
offlineToggle.dispatchEvent(new window.Event('change', { bubbles: true }));
await wait(200);

// Sort controls exist and keep the list intact.
const sortSelect = document.querySelector('#sortSelect');
check('sort control rendered', sortSelect.options.length === 4);
sortSelect.value = 'name';
sortSelect.dispatchEvent(new window.Event('change', { bubbles: true }));
await wait(150);
check('sort by name keeps rows', rows().length === 7, `rows=${rows().length}`);
sortSelect.value = 'stable';
sortSelect.dispatchEvent(new window.Event('change', { bubbles: true }));

// Calendar popover.
document.querySelector('#dateDisplay').click();
await wait(150);
check('date popover opens', !document.querySelector('#datePopover').hidden);
check('calendar has days', document.querySelectorAll('.cal-day').length >= 28);
document.querySelector('#calToday').click();
await wait(100);
check('calendar closes on today', document.querySelector('#datePopover').hidden);

// Device detail modal.
document.querySelector('.client-name').click();
await wait(1000);
check('client detail opens', Boolean(document.querySelector('#detailOverlay')));
check('client detail has 7 day rows', document.querySelectorAll('.detail-day').length === 7);
check('client detail has total', /小时|分钟/.test(text('.detail-total')));
check('client detail radio fields', document.querySelectorAll('.detail-grid .detail-item').length === 8);
document.querySelector('[data-close-detail]').click();
await wait(150);

// Hide a client through the edit menu, then verify it can be shown again.
document.querySelector('[data-action="rename"]').click();
await wait(150);
document.querySelector('#renameOverlay [data-visibility]').click();
await wait(900);
check('hide removes row', rows().length === 6, `rows=${rows().length}`);
check('hidden count updates', text('#hiddenCount') === '1', text('#hiddenCount'));

const toggle = document.querySelector('#showHidden');
toggle.checked = true;
toggle.dispatchEvent(new window.Event('change', { bubbles: true }));
await wait(250);
check('hidden rows visible when toggled', rows().length === 7, `rows=${rows().length}`);
check('hidden badge visible', document.querySelectorAll('.badge.hidden').length === 1);
check('hide control moved into edit menu', document.querySelectorAll('[data-action="toggle-hide"]').length === 0);

// Rename the client.
const renameButton = document.querySelector('[data-action="rename"]');
renameButton.click();
await wait(150);
const renameForm = document.querySelector('#renameForm');
check('rename modal opens', Boolean(renameForm));
check('edit modal title', document.querySelector('#renameOverlay h3').textContent.includes('编辑'));
check('edit delete control', Boolean(document.querySelector('#renameOverlay [data-delete]')));
renameForm.elements.name.value = '测试设备';
renameForm.querySelector('button[type="submit"]').click();
await wait(900);
check('rename reflected in row', Array.from(document.querySelectorAll('.client-name')).some((el) => el.textContent === '测试设备'));

// Navigate to the previous day.
document.querySelector('#prevDay').click();
await wait(900);
check('previous day loads', text('#dateLabel') !== initialDateLabel, text('#dateLabel'));
check('history rows rendered', rows().length > 0, `rows=${rows().length}`);
check('history has no online badge', document.querySelectorAll('.badge.online').length === 0);
document.querySelector('#todayBtn').click();
await wait(800);

// Router modal.
document.querySelector('#addRouterBtn').click();
await wait(120);
check('router modal opens', Boolean(document.querySelector('#routerForm')));
const kindSelect = document.querySelector('#routerKind');
check('router kind dropdown', Boolean(kindSelect));
check('seven router kinds', kindSelect.options.length === 7, `options=${kindSelect.options.length}`);
const setKind = (kind) => {
  kindSelect.value = kind;
  kindSelect.dispatchEvent(new window.Event('change', { bubbles: true }));
};
setKind('openwrt');
check('openwrt fields shown', !document.querySelector('[data-kind-field="credentials"]').hidden && !document.querySelector('[data-kind-field="url"]').hidden);
check('openwrt username shown', !document.querySelector('[data-kind-field="username"]').hidden);
check('openwrt token hidden', document.querySelector('[data-kind-field="token"]').hidden);
setKind('tplink');
check('tplink password shown', !document.querySelector('[data-kind-field="password"]').hidden);
check('tplink username hidden', document.querySelector('[data-kind-field="username"]').hidden);
check('tplink hint shown', !document.querySelector('[data-kind-hint="tplink"]').hidden);
setKind('h3c');
check('h3c password shown', !document.querySelector('[data-kind-field="password"]').hidden);
check('h3c hint shown', !document.querySelector('[data-kind-hint="h3c"]').hidden);
setKind('xiaomi');
check('xiaomi hint shown', !document.querySelector('[data-kind-hint="xiaomi"]').hidden);
check('xiaomi username hidden', document.querySelector('[data-kind-field="username"]').hidden);
setKind('asus');
check('asus username shown', !document.querySelector('[data-kind-field="username"]').hidden);
check('asus hint shown', !document.querySelector('[data-kind-hint="asus"]').hidden);
setKind('json');
check('json token shown', !document.querySelector('[data-kind-field="token"]').hidden);
check('json credentials hidden', document.querySelector('[data-kind-field="credentials"]').hidden);
setKind('demo');
check('demo credentials hidden', document.querySelector('[data-kind-field="credentials"]').hidden);
document.querySelector('.modal-close').click();

// Database backup/restore modal.
document.querySelector('#dataBtn').click();
await wait(120);
check('data modal opens', Boolean(document.querySelector('#dataOverlay')));
check('backup button present', Boolean(document.querySelector('#backupBtn')));
check('backup scope present', Boolean(document.querySelector('#backupScope')));
check('single router backup option', document.querySelectorAll('#backupScope option').length > 1);
check('delete database button present', Boolean(document.querySelector('#resetDbBtn')));
check('restore input present', Boolean(document.querySelector('#restoreInput')));
document.querySelector('.modal-close').click();

check('no runtime errors', errors.length === 0, errors.join(' | '));

let failed = 0;
for (const result of results) {
  if (!result.ok) failed += 1;
  console.log(`${result.ok ? 'PASS' : 'FAIL'}  ${result.name}${result.detail ? `  [${result.detail}]` : ''}`);
}
console.log(`\n${results.length - failed}/${results.length} checks passed`);
window.close();
process.exit(failed ? 1 : 0);
