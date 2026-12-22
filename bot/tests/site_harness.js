// Runs the whole script.js in Node with a small stand-in for the browser page, for test_site.py.
// Input on stdin: {"rows": [the sheet], "cache": [what an earlier visit saved] or null,
//                  "dates": {day: [company ids]} or null}
// Output: the texts a visitor sees: {"cached": {header, list} before the sheet answers, or null,
//          "header", "list", "recent", "analytics" after it, "errors": [console errors],
//          "listDays", "recentDays": the date line of each card, "" for a card without one}
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const errors = [];

// An element that accepts the calls script.js makes and remembers its text
function element() {
  let parent = null;
  let html = '';
  let children = [];
  const nothing = () => undefined;
  return {
    textContent: '', value: '', style: {},
    get innerHTML() { return html; },
    set innerHTML(value) { html = value; children = []; },
    get children() { return children; },
    appendChild(child) { children.push(child); },
    get parentElement() { parent = parent || element(); return parent; },
    classList: {add: nothing, remove: nothing, toggle: nothing, contains: () => false},
    insertAdjacentHTML(position, html) { this.innerHTML += html; },
    addEventListener: nothing, setAttribute: nothing, getAttribute: () => null,
    remove: nothing, focus: nothing, contains: () => false,
    querySelector: () => null, querySelectorAll: () => [],
  };
}

const elements = {};
const byId = id => (elements[id] = elements[id] || element());
byId('filter-settings').textContent = '{}';
byId('added-dates').textContent = JSON.stringify(input.dates || {});

const store = new Map();
if (input.cache) store.set('cachedJobsData', JSON.stringify(input.cache));

let clock = 0;
let frames = 0;
const cancelled = new Set();
let sheetAnswers;
const context = {
  document: {
    body: element(), activeElement: null, addEventListener() {}, createElement: element,
    getElementById: byId, querySelector: element, querySelectorAll: () => [],
  },
  localStorage: {getItem: k => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v))},
  fetch: () => new Promise(resolve => { sheetAnswers = () => resolve({json: async () => input.rows}); }),
  requestAnimationFrame(step) {
    const id = ++frames;
    setImmediate(() => { if (!cancelled.has(id)) step(clock += 100); });
    return id;
  },
  cancelAnimationFrame: id => cancelled.add(id),
  getComputedStyle: () => ({getPropertyValue: () => ''}),
  setTimeout() {}, // the charts of the Analytics tab
  scrollTo() {}, scrollY: 0,
  console: {log() {}, warn() {}, error: (...args) => errors.push(args.map(String).join(' '))},
};
context.window = context;
vm.createContext(context);

const settle = async () => { for (let i = 0; i < 200; i++) await new Promise(done => setImmediate(done)); };
const texts = () => ({header: byId('companies-count').textContent, list: byId('results-count').textContent});
const cardDays = () => byId('job-container').children.filter(card => card.className === 'job-card')
  .map(card => (card.innerHTML.match(/<div class="job-added">.*?<\/div>/) || [''])[0]
    .replace(/<svg.*?<\/svg>|<\/?(div|span)[^>]*>/g, ''));
const openTab = tab => vm.runInContext(`currentTab = ${JSON.stringify(tab)}; renderJobs(true);`, context);

(async () => {
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', '..', 'script.js'), 'utf8'), context);
  await settle();
  const cached = input.cache ? texts() : null;
  sheetAnswers();
  await settle();
  const out = Object.assign({cached}, texts(), {listDays: cardDays()});
  openTab('newly_added');
  out.recent = texts().list;
  out.recentDays = cardDays();
  openTab('analytics');
  out.analytics = (byId('job-container').innerHTML.match(/ALL COMPANIES \([^)]*\)/) || [''])[0];
  process.stdout.write(JSON.stringify(Object.assign(out, {errors})));
})();
