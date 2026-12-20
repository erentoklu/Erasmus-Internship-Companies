// Runs bot/apps_script/BotWebhook.gs in Node against an in-memory spreadsheet, for test_apps_script.py.
// Input on stdin: {"sheets": [[name, [[header...], [row...]]], ...], "requests": [{token, action, rows}],
//                  "properties": {}}
// Output: {"responses": [...], "sheets": {name: rows}, "order": [names]}
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const blank = v => v === '' || v === null || v === undefined;

class Range {
  constructor(sheet, row, col, nr, nc) {
    Object.assign(this, {sheet, row, col, nr: nr || 1, nc: nc || 1});
  }
  getValues() {
    const out = [];
    for (let r = 0; r < this.nr; r++) {
      const line = [];
      for (let c = 0; c < this.nc; c++) line.push(this.sheet.get(this.row + r, this.col + c));
      out.push(line);
    }
    return out;
  }
  setValues(values) {
    if (values.length !== this.nr || values.some(line => line.length !== this.nc)) {
      throw new Error('setValues: size does not match the range');
    }
    values.forEach((line, r) => line.forEach((v, c) => this.sheet.set(this.row + r, this.col + c, v)));
    return this;
  }
  setValue(v) { this.sheet.set(this.row, this.col, v); return this; }
  setNumberFormat() { return this; }
  setFontWeight() { return this; }
  insertCheckboxes() { return this; }
}

class Sheet {
  constructor(ss, name, rows) { this.ss = ss; this.name = name; this.rows = rows || []; this.id = ++Sheet.count; }
  get(r, c) { const v = (this.rows[r - 1] || [])[c - 1]; return v === undefined ? '' : v; }
  set(r, c, v) {
    while (this.rows.length < r) this.rows.push([]);
    const line = this.rows[r - 1];
    while (line.length < c) line.push('');
    line[c - 1] = v;
  }
  getName() { return this.name; }
  getLastRow() {
    let n = 0;
    this.rows.forEach((line, i) => { if (line.some(v => !blank(v))) n = i + 1; });
    return n;
  }
  getLastColumn() {
    let n = 0;
    this.rows.forEach(line => line.forEach((v, i) => { if (!blank(v)) n = Math.max(n, i + 1); }));
    return n;
  }
  getRange(row, col, nr, nc) { return new Range(this, row, col, nr, nc); }
  getSheetId() { return this.id; }
  getParent() { return this.ss; }
  setFrozenRows() {}
  setColumnWidth() {}
}
Sheet.count = 0;

class Spreadsheet {
  constructor(id) { this.id = id; this.sheets = []; }
  getUrl() { return 'https://docs.google.com/spreadsheets/d/' + this.id + '/edit'; }
  getId() { return this.id; }
  getSheets() { return this.sheets.slice(); }
  getSheetByName(name) { return this.sheets.find(s => s.name === name) || null; }
  insertSheet(name) { const s = new Sheet(this, name, []); this.sheets.push(s); return s; }
  deleteSheet(sheet) { this.sheets = this.sheets.filter(s => s !== sheet); }
}

const book = new Spreadsheet('main-file');
input.sheets.forEach(([name, rows]) => book.sheets.push(new Sheet(book, name, rows)));
const props = Object.assign({BOT_TOKEN: 'secret-token'}, input.properties || {});
const context = {
  PropertiesService: {getScriptProperties: () => ({
    getProperty: k => (k in props ? props[k] : null),
    setProperty: (k, v) => { props[k] = v; },
    deleteProperty: k => { delete props[k]; },
  })},
  LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
  SpreadsheetApp: {getActiveSpreadsheet: () => book, openById: () => book, create: () => book},
  Utilities: {formatDate: () => '2026-12-21 07:30', getUuid: () => '00000000-0000-0000-0000-000000000000'},
  Session: {getScriptTimeZone: () => 'Europe/Istanbul'},
  ContentService: {
    createTextOutput: text => ({text, setMimeType() { return this; }, getContent() { return this.text; }}),
    MimeType: {JSON: 'application/json'},
  },
  Logger: {log() {}},
};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'apps_script', 'BotWebhook.gs'), 'utf8'), context);

const responses = input.requests.map(req =>
  JSON.parse(context.doPost({postData: {contents: JSON.stringify(req)}}).getContent()));
const sheets = {};
book.sheets.forEach(s => { sheets[s.name] = s.rows; });
process.stdout.write(JSON.stringify({responses, sheets, order: book.sheets.map(s => s.name)}));
