/**
 * internErasmus bot webhook.
 *
 * Add this file to the SAME Apps Script project that serves the website's data (the one
 * with doGet), run ieBot_setup once, then deploy a new version of the existing web app.
 * Step-by-step guide: bot/README.md in the GitHub repository.
 *
 * The GitHub Actions bot sends POST requests with JSON: {token, action, run_id, rows}.
 *   ping              -> checks the token, returns sheet names, the review sheet link and the
 *                        actions this version knows
 *   append_review     -> writes new companies to the "Bot İnceleme" sheet for your approval
 *   append_live       -> writes new companies straight to the main sheet (publish_mode: live)
 *   publish_approved  -> moves the rows you ticked in "Bot İnceleme" to the main sheet
 *   update_live       -> fixes companies already on the site: replaces a link that still points
 *                        to a directory page, fills contacts that are still empty. Every change
 *                        is listed in the "Bot Güncellemeler" sheet with the old value.
 *   update_review     -> lists the same fixes in "Bot Güncellemeler" without changing the main
 *                        sheet (publish_mode: review)
 *
 * Nothing here changes your doGet, so the website keeps working exactly as before.
 * Written in plain ES5 so it runs on both Apps Script runtimes.
 */

var IEBOT = {
  VERSION: 2,
  REVIEW_SHEET_NAME: 'Bot İnceleme',
  UPDATE_SHEET_NAME: 'Bot Güncellemeler',
  UPDATE_HEADERS: ['tarih', 'durum', 'site_id', 'company', 'alan', 'eski', 'yeni', 'kanit', 'guven',
    'notlar', 'run_id'],
  STATUS_UPDATED: 'güncellendi',
  STATUS_SUGGESTED: 'öneri',
  REVIEW_HEADERS: ['onay', 'durum', 'company', 'location', 'category', 'subcategory', 'subcategory2',
    'description', 'requirements', 'contacts', 'link', 'careers_url', 'source_url', 'evidence_url',
    'confidence', 'notes', 'run_id', 'added_at', 'site_id'],
  MAIN_FIELDS: ['company', 'location', 'category', 'subcategory', 'subcategory2', 'description',
    'requirements', 'contacts', 'link'],
  MAX_ROWS_PER_CALL: 200,
  STATUS_WAITING: 'bekliyor',
  STATUS_PUBLISHED: 'yayında',
  STATUS_DUPLICATE: 'zaten sitede'
};

// ------------------------------------------------------------------ web app entry point

function doPost(e) {
  var out;
  try {
    var body = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    var expected = PropertiesService.getScriptProperties().getProperty('BOT_TOKEN');
    if (!expected || !body.token || !ieBot_safeEquals_(String(body.token), expected)) {
      return ieBot_json_({ok: false, error: 'unauthorized'});
    }
    var lock = LockService.getScriptLock();
    lock.waitLock(30000);
    try {
      var rows = (body.rows || []).slice(0, IEBOT.MAX_ROWS_PER_CALL);
      var runId = ieBot_clean_(body.run_id || '');
      if (body.action === 'ping') out = ieBot_ping_();
      else if (body.action === 'append_review') out = ieBot_appendReview_(rows, runId);
      else if (body.action === 'append_live') out = ieBot_appendLive_(rows, runId);
      else if (body.action === 'publish_approved') out = ieBot_publishApproved_();
      else if (body.action === 'update_live') out = ieBot_updateRows_(rows, runId, true);
      else if (body.action === 'update_review') out = ieBot_updateRows_(rows, runId, false);
      else out = {ok: false, error: 'unknown action'};
    } finally {
      lock.releaseLock();
    }
  } catch (err) {
    out = {ok: false, error: String((err && err.message) || err)};
  }
  return ieBot_json_(out);
}

// ------------------------------------------------------------------ run these by hand

/**
 * Run once from the editor (select ieBot_setup, press Run, allow access).
 * Creates the secret token and the review sheet, and prints what to copy into GitHub.
 */
function ieBot_setup() {
  var props = PropertiesService.getScriptProperties();
  var token = props.getProperty('BOT_TOKEN');
  if (!token) {
    token = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '');
    props.setProperty('BOT_TOKEN', token);
  }
  var main = ieBot_mainSheet_();
  if (!props.getProperty('REVIEW_SPREADSHEET_ID') && !ieBot_mainSpreadsheet_().getSheetByName(IEBOT.REVIEW_SHEET_NAME)) {
    if (ieBot_reviewWouldShowOnSite_()) {
      var separate = SpreadsheetApp.create('internErasmus Bot İnceleme');
      props.setProperty('REVIEW_SPREADSHEET_ID', separate.getId());
      Logger.log('Your doGet reads every sheet, so the review sheet is in a separate file to keep it off the website.');
    }
  }
  var review = ieBot_reviewSheet_(true);
  Logger.log('Main sheet: "' + main.getName() + '" (' + (main.getLastRow() - 1) + ' rows)');
  Logger.log('Review sheet: ' + review.getParent().getUrl() + '#gid=' + review.getSheetId());
  Logger.log('Copy this into the GitHub secret SHEET_BOT_TOKEN:');
  Logger.log(token);
}

/** Publishes the rows you ticked right away, without waiting for the next bot run. */
function ieBot_publishApprovedNow() {
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    var res = ieBot_publishApproved_();
    Logger.log(JSON.stringify(res));
    return res;
  } finally {
    lock.releaseLock();
  }
}

/** Optional menu. Call ieBot_addMenu() from your onOpen(e) function to get it in the sheet. */
function ieBot_addMenu() {
  SpreadsheetApp.getUi()
    .createMenu('internErasmus bot')
    .addItem('Onaylananları şimdi yayınla', 'ieBot_publishApprovedNow')
    .addToUi();
}

/** Makes a new token (if the old one leaked). Update the GitHub secret afterwards. */
function ieBot_rotateToken() {
  PropertiesService.getScriptProperties().deleteProperty('BOT_TOKEN');
  ieBot_setup();
}

// ------------------------------------------------------------------ actions

function ieBot_ping_() {
  var main = ieBot_mainSheet_();
  var review = ieBot_reviewSheet_(false);
  return {
    ok: true,
    version: IEBOT.VERSION,
    actions: ['ping', 'append_review', 'append_live', 'publish_approved', 'update_live', 'update_review'],
    main_sheet: main.getName(),
    main_rows: main.getLastRow() - 1,
    review_url: review ? review.getParent().getUrl() + '#gid=' + review.getSheetId() : '',
    review_rows: review ? review.getLastRow() - 1 : 0
  };
}

function ieBot_appendReview_(rows, runId) {
  var review = ieBot_reviewSheet_(true);
  var known = ieBot_knownKeys_([ieBot_mainSheet_(), review]);
  var added = [], skipped = [], values = [];
  var now = Utilities.formatDate(new Date(), Session.getScriptTimeZone() || 'Europe/Istanbul', 'yyyy-MM-dd HH:mm');
  for (var i = 0; i < rows.length; i++) {
    var r = ieBot_cleanRow_(rows[i]);
    if (!r) continue;
    if (ieBot_isKnown_(known, r)) { skipped.push(r.company); continue; }
    ieBot_remember_(known, r);
    values.push(ieBot_reviewLine_(r, false, IEBOT.STATUS_WAITING, runId, now, ''));
    added.push(r.company);
  }
  ieBot_writeReviewLines_(review, values);
  return {ok: true, added: added, skipped: skipped,
    review_url: review.getParent().getUrl() + '#gid=' + review.getSheetId()};
}

function ieBot_appendLive_(rows, runId) {
  var main = ieBot_mainSheet_();
  var review = ieBot_reviewSheet_(true);
  var known = ieBot_knownKeys_([main, review]);
  var fresh = [], skipped = [];
  for (var i = 0; i < rows.length; i++) {
    var r = ieBot_cleanRow_(rows[i]);
    if (!r) continue;
    if (ieBot_isKnown_(known, r)) { skipped.push(r.company); continue; }
    ieBot_remember_(known, r);
    fresh.push(r);
  }
  var ids = ieBot_appendMain_(main, fresh);
  var now = Utilities.formatDate(new Date(), Session.getScriptTimeZone() || 'Europe/Istanbul', 'yyyy-MM-dd HH:mm');
  var log = [];
  for (var k = 0; k < fresh.length; k++) {
    log.push(ieBot_reviewLine_(fresh[k], true, IEBOT.STATUS_PUBLISHED, runId, now, ids[k]));
  }
  ieBot_writeReviewLines_(review, log);
  return {ok: true, added: fresh.map(function (r) { return r.company; }), skipped: skipped, ids: ids,
    review_url: review.getParent().getUrl() + '#gid=' + review.getSheetId()};
}

function ieBot_publishApproved_() {
  var review = ieBot_reviewSheet_(false);
  if (!review || review.getLastRow() < 2) return {ok: true, published: []};
  var hdr = ieBot_headers_(review);
  var data = review.getRange(2, 1, review.getLastRow() - 1, review.getLastColumn()).getValues();
  var main = ieBot_mainSheet_();
  var known = ieBot_knownKeys_([main]);
  var toPublish = [], rowIdx = [], dupes = [];
  for (var i = 0; i < data.length; i++) {
    var row = data[i];
    var approved = row[hdr.onay] === true || String(row[hdr.onay]).toUpperCase() === 'TRUE';
    var status = String(row[hdr.durum] || '').toLowerCase();
    if (!approved || status === IEBOT.STATUS_PUBLISHED || status === IEBOT.STATUS_DUPLICATE) continue;
    var raw = {};
    for (var f = 0; f < IEBOT.MAIN_FIELDS.length; f++) {
      var field = IEBOT.MAIN_FIELDS[f];
      raw[field] = hdr[field] === undefined ? '' : row[hdr[field]];
    }
    var r = ieBot_cleanRow_(raw);
    if (!r) continue;
    if (ieBot_isKnown_(known, r)) { dupes.push(i); continue; }
    ieBot_remember_(known, r);
    toPublish.push(r);
    rowIdx.push(i);
  }
  var ids = ieBot_appendMain_(main, toPublish);
  for (var k = 0; k < rowIdx.length; k++) {
    review.getRange(rowIdx[k] + 2, hdr.durum + 1).setValue(IEBOT.STATUS_PUBLISHED);
    if (hdr.site_id !== undefined) review.getRange(rowIdx[k] + 2, hdr.site_id + 1).setValue(ids[k]);
  }
  for (var d = 0; d < dupes.length; d++) {
    review.getRange(dupes[d] + 2, hdr.durum + 1).setValue(IEBOT.STATUS_DUPLICATE);
  }
  return {ok: true, published: toPublish.map(function (r, n) {
    return {id: ids[n], company: r.company, link: r.link};
  }), duplicates: dupes.length};
}

/**
 * Fixes companies that are already on the site. Each row: {id, company, old_link, link, contacts,
 * evidence_url, confidence, notes}. A link is only replaced while the cell still holds old_link,
 * and contacts are only written into an empty cell, so nothing you typed is overwritten.
 * The row is looked up by id in every sheet with id, company and link columns, and the company
 * name must still match. apply=false only lists the fixes in the "Bot Güncellemeler" sheet.
 */
function ieBot_updateRows_(rows, runId, apply) {
  var byId = {};
  var sheets = ieBot_dataSheets_();
  for (var s = 0; s < sheets.length; s++) {
    var sh = sheets[s];
    if (sh.getLastRow() < 2) continue;
    var table = {sheet: sh, hdr: ieBot_headers_(sh),
      data: sh.getRange(2, 1, sh.getLastRow() - 1, sh.getLastColumn()).getValues()};
    for (var i = 0; i < table.data.length; i++) {
      var key = ieBot_trim_(table.data[i][table.hdr.id]);
      if (!key) continue;
      if (!byId['#' + key]) byId['#' + key] = [];
      byId['#' + key].push({table: table, idx: i});
    }
  }
  var updated = [], skipped = [], log = [];
  var now = Utilities.formatDate(new Date(), Session.getScriptTimeZone() || 'Europe/Istanbul', 'yyyy-MM-dd HH:mm');
  for (var k = 0; k < rows.length; k++) {
    var u = rows[k] || {};
    var id = ieBot_trim_(u.id);
    var hits = id ? byId['#' + id] || [] : [];
    if (!hits.length) { skipped.push({id: id, field: '', reason: 'id not found'}); continue; }
    var hit = null;
    for (var h = 0; h < hits.length && !hit; h++) {
      var name = hits[h].table.data[hits[h].idx][hits[h].table.hdr.company];
      if (ieBot_nameKey_(u.company) && ieBot_nameKey_(name) === ieBot_nameKey_(u.company)) hit = hits[h];
    }
    if (!hit) { skipped.push({id: id, field: '', reason: 'company changed'}); continue; }
    var hdr = hit.table.hdr;
    var row = hit.table.data[hit.idx];
    var changes = [];
    var link = ieBot_clean_(u.link);
    if (link) {
      if (!/^https?:\/\/[^\s]+$/i.test(link)) {
        skipped.push({id: id, field: 'link', reason: 'bad link'});
      } else if (ieBot_trim_(row[hdr.link]) !== ieBot_trim_(u.old_link)) {
        skipped.push({id: id, field: 'link', reason: 'changed'});
      } else {
        changes.push({field: 'link', col: hdr.link, value: link});
      }
    }
    var contacts = ieBot_clean_(u.contacts);
    if (contacts) {
      if (hdr.contacts === undefined) {
        skipped.push({id: id, field: 'contacts', reason: 'no contacts column'});
      } else if (ieBot_trim_(row[hdr.contacts]) !== '') {
        skipped.push({id: id, field: 'contacts', reason: 'changed'});
      } else {
        changes.push({field: 'contacts', col: hdr.contacts, value: contacts});
      }
    }
    for (var c = 0; c < changes.length; c++) {
      var ch = changes[c];
      var old = String(row[ch.col] === null || row[ch.col] === undefined ? '' : row[ch.col]);
      if (apply) {
        var cell = hit.table.sheet.getRange(hit.idx + 2, ch.col + 1);
        cell.setNumberFormat('@');
        cell.setValue(ch.value);
        row[ch.col] = ch.value;
      }
      updated.push({id: id, field: ch.field, old: old, value: ch.value});
      log.push([now, apply ? IEBOT.STATUS_UPDATED : IEBOT.STATUS_SUGGESTED, id, ieBot_clean_(row[hdr.company]),
        ch.field, old, ch.value, ieBot_clean_(u.evidence_url), ieBot_clean_(u.confidence),
        ieBot_clean_(u.notes), runId]);
    }
  }
  var sheet = ieBot_updateSheet_(log.length > 0);
  if (sheet && log.length) {
    var start = sheet.getLastRow() + 1;
    sheet.getRange(start, 1, log.length, IEBOT.UPDATE_HEADERS.length).setNumberFormat('@');
    sheet.getRange(start, 1, log.length, IEBOT.UPDATE_HEADERS.length).setValues(log);
  }
  return {ok: true, applied: apply, updated: updated, skipped: skipped,
    log_url: sheet ? sheet.getParent().getUrl() + '#gid=' + sheet.getSheetId() : ''};
}

// ------------------------------------------------------------------ sheets

function ieBot_mainSpreadsheet_() {
  var id = PropertiesService.getScriptProperties().getProperty('SPREADSHEET_ID');
  if (id) return SpreadsheetApp.openById(id);
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  if (!ss) throw new Error('This script is not attached to a spreadsheet: add the script property SPREADSHEET_ID.');
  return ss;
}

/** The sheet the website reads: MAIN_SHEET_NAME, or the biggest sheet with id, company and link columns. */
function ieBot_mainSheet_() {
  var ss = ieBot_mainSpreadsheet_();
  var name = PropertiesService.getScriptProperties().getProperty('MAIN_SHEET_NAME');
  if (name) {
    var named = ss.getSheetByName(name);
    if (!named) throw new Error('No sheet called "' + name + '" (script property MAIN_SHEET_NAME).');
    return named;
  }
  var best = null;
  var sheets = ss.getSheets();
  for (var i = 0; i < sheets.length; i++) {
    if (ieBot_isDataSheet_(sheets[i]) && (!best || sheets[i].getLastRow() > best.getLastRow())) best = sheets[i];
  }
  if (!best) throw new Error('Main sheet not found (needs id, company and link columns): add the script property MAIN_SHEET_NAME.');
  return best;
}

/** The main sheet first, then every other sheet with id, company and link columns (for fixes). */
function ieBot_dataSheets_() {
  var main = ieBot_mainSheet_();
  var out = [main];
  var sheets = main.getParent().getSheets();
  for (var i = 0; i < sheets.length; i++) {
    if (sheets[i].getSheetId() !== main.getSheetId() && ieBot_isDataSheet_(sheets[i])) out.push(sheets[i]);
  }
  return out;
}

/** A sheet with id, company and link columns that is not one of the bot's own sheets. */
function ieBot_isDataSheet_(sheet) {
  var name = sheet.getName();
  if (name.indexOf(IEBOT.REVIEW_SHEET_NAME) === 0 || name === IEBOT.UPDATE_SHEET_NAME || sheet.getLastColumn() < 3) {
    return false;
  }
  var h = ieBot_headers_(sheet);
  return h.id !== undefined && h.company !== undefined && h.link !== undefined;
}

function ieBot_reviewSheet_(create) {
  var rid = PropertiesService.getScriptProperties().getProperty('REVIEW_SPREADSHEET_ID');
  var ss = rid ? SpreadsheetApp.openById(rid) : ieBot_mainSpreadsheet_();
  var sh = ss.getSheetByName(IEBOT.REVIEW_SHEET_NAME);
  if (!sh && create) {
    sh = ss.insertSheet(IEBOT.REVIEW_SHEET_NAME, ss.getSheets().length);
    sh.getRange(1, 1, 1, IEBOT.REVIEW_HEADERS.length).setValues([IEBOT.REVIEW_HEADERS]).setFontWeight('bold');
    sh.setFrozenRows(1);
    sh.setColumnWidth(1, 50);
    sh.setColumnWidth(8, 420);
    var single = ss.getSheets();
    if (rid && single.length > 1 && single[0].getName() !== IEBOT.REVIEW_SHEET_NAME && single[0].getLastRow() === 0) {
      ss.deleteSheet(single[0]);
    }
  }
  return sh;
}

/** The change log. It lives next to the review sheet, so it never shows on the website. */
function ieBot_updateSheet_(create) {
  var rid = PropertiesService.getScriptProperties().getProperty('REVIEW_SPREADSHEET_ID');
  var ss = rid ? SpreadsheetApp.openById(rid) : ieBot_mainSpreadsheet_();
  var sh = ss.getSheetByName(IEBOT.UPDATE_SHEET_NAME);
  if (!sh && create) {
    sh = ss.insertSheet(IEBOT.UPDATE_SHEET_NAME, ss.getSheets().length);
    sh.getRange(1, 1, 1, IEBOT.UPDATE_HEADERS.length).setValues([IEBOT.UPDATE_HEADERS]).setFontWeight('bold');
    sh.setFrozenRows(1);
    sh.setColumnWidth(6, 320);
    sh.setColumnWidth(7, 320);
  }
  return sh;
}

function ieBot_headers_(sheet) {
  var map = {};
  var lastCol = sheet.getLastColumn();
  if (lastCol < 1) return map;
  var row = sheet.getRange(1, 1, 1, lastCol).getValues()[0];
  for (var i = 0; i < row.length; i++) {
    var key = String(row[i]).replace(/^\s+|\s+$/g, '').toLowerCase();
    if (key && map[key] === undefined) map[key] = i;
  }
  if (map.contacts === undefined && map.contact !== undefined) map.contacts = map.contact;
  return map;
}

function ieBot_appendMain_(main, rows) {
  if (!rows.length) return [];
  var hdr = ieBot_headers_(main);
  var lastCol = main.getLastColumn();
  var lastRow = main.getLastRow();
  var maxId = 0;
  if (lastRow > 1) {
    var idValues = main.getRange(2, hdr.id + 1, lastRow - 1, 1).getValues();
    for (var i = 0; i < idValues.length; i++) {
      var n = parseInt(idValues[i][0], 10);
      if (!isNaN(n) && n > maxId) maxId = n;
    }
  }
  var ids = [], values = [];
  for (var k = 0; k < rows.length; k++) {
    var line = [];
    for (var c = 0; c < lastCol; c++) line.push('');
    var id = maxId + 1 + k;
    ids.push(id);
    line[hdr.id] = id;
    if (hdr.tab !== undefined) line[hdr.tab] = 'cold';
    for (var f = 0; f < IEBOT.MAIN_FIELDS.length; f++) {
      var field = IEBOT.MAIN_FIELDS[f];
      if (hdr[field] !== undefined) line[hdr[field]] = rows[k][field] || '';
    }
    values.push(line);
  }
  var start = lastRow + 1;
  for (var col = 1; col <= lastCol; col++) {
    if (col !== hdr.id + 1) main.getRange(start, col, values.length, 1).setNumberFormat('@');
  }
  main.getRange(start, 1, values.length, lastCol).setValues(values);
  return ids;
}

function ieBot_reviewLine_(r, approved, status, runId, now, siteId) {
  return IEBOT.REVIEW_HEADERS.map(function (h) {
    if (h === 'onay') return approved;
    if (h === 'durum') return status;
    if (h === 'run_id') return runId;
    if (h === 'added_at') return now;
    if (h === 'site_id') return siteId;
    return r[h] || '';
  });
}

function ieBot_writeReviewLines_(review, values) {
  if (!values.length) return;
  var start = review.getLastRow() + 1;
  review.getRange(start, 2, values.length, IEBOT.REVIEW_HEADERS.length - 1).setNumberFormat('@');
  review.getRange(start, 1, values.length, IEBOT.REVIEW_HEADERS.length).setValues(values);
  review.getRange(start, 1, values.length, 1).insertCheckboxes();
}

/** True if the site's doGet would also return rows from a new sheet in this file. */
function ieBot_reviewWouldShowOnSite_() {
  if (typeof doGet !== 'function') return false;
  var ss = ieBot_mainSpreadsheet_();
  var marker = 'iebot-probe-' + Utilities.getUuid().slice(0, 8);
  var probe = ss.insertSheet(IEBOT.REVIEW_SHEET_NAME + ' probe', ss.getSheets().length);
  try {
    probe.getRange(1, 1, 2, 3).setValues([['id', 'company', 'link'], [999999, marker, 'https://example.com']]);
    SpreadsheetApp.flush();
    var res = doGet({parameter: {}, parameters: {}, queryString: '', contentLength: -1});
    var text = res && typeof res.getContent === 'function' ? res.getContent() : String(res);
    return text.indexOf(marker) !== -1;
  } catch (err) {
    Logger.log('Could not test doGet (' + err + '); using a separate review file to be safe.');
    return true;
  } finally {
    ss.deleteSheet(probe);
  }
}

// ------------------------------------------------------------------ data hygiene

function ieBot_clean_(value) {
  var s = String(value === null || value === undefined ? '' : value);
  s = s.replace(/<[^>]*>/g, ' ').replace(/[<>`]/g, ' ').replace(/"/g, "'");
  s = s.replace(/[\u0000-\u001f\u007f\u200b-\u200f\u2028\u2029\ufeff]/g, ' ');
  s = s.replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
  s = s.replace(/^=+/, '');
  if (/^\s*(javascript|vbscript|data)\s*:/i.test(s)) s = '';
  return s.slice(0, 1000);
}

function ieBot_cleanRow_(raw) {
  if (!raw || typeof raw !== 'object') return null;
  var out = {};
  var keys = IEBOT.REVIEW_HEADERS;
  for (var i = 0; i < keys.length; i++) out[keys[i]] = ieBot_clean_(raw[keys[i]]);
  if (!out.company || !/^https?:\/\/[^\s]+$/i.test(out.link)) return null;
  var urlKeys = ['careers_url', 'source_url', 'evidence_url'];
  for (var u = 0; u < urlKeys.length; u++) {
    if (out[urlKeys[u]] && !/^https?:\/\/[^\s]+$/i.test(out[urlKeys[u]])) out[urlKeys[u]] = '';
  }
  return out;
}

function ieBot_trim_(value) {
  return String(value === null || value === undefined ? '' : value).replace(/^\s+|\s+$/g, '');
}

function ieBot_nameKey_(name) {
  return String(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '');
}

function ieBot_domain_(link) {
  var m = String(link || '').toLowerCase().match(/^https?:\/\/(?:www\.)?([^\/:?#]+)/);
  return m ? m[1] : '';
}

function ieBot_knownKeys_(sheets) {
  var known = {names: {}, domains: {}};
  for (var s = 0; s < sheets.length; s++) {
    var sh = sheets[s];
    if (!sh || sh.getLastRow() < 2) continue;
    var hdr = ieBot_headers_(sh);
    if (hdr.company === undefined) continue;
    var data = sh.getRange(2, 1, sh.getLastRow() - 1, sh.getLastColumn()).getValues();
    for (var i = 0; i < data.length; i++) {
      ieBot_remember_(known, {company: data[i][hdr.company], link: hdr.link === undefined ? '' : data[i][hdr.link]});
    }
  }
  return known;
}

function ieBot_isKnown_(known, r) {
  var key = ieBot_nameKey_(r.company);
  var dom = ieBot_domain_(r.link);
  return (key && known.names[key]) || (dom && known.domains[dom]) ? true : false;
}

function ieBot_remember_(known, r) {
  var key = ieBot_nameKey_(r.company);
  var dom = ieBot_domain_(r.link);
  if (key) known.names[key] = true;
  if (dom) known.domains[dom] = true;
}

function ieBot_safeEquals_(a, b) {
  if (a.length !== b.length) return false;
  var diff = 0;
  for (var i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function ieBot_json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
