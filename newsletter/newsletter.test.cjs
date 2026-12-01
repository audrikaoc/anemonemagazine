const assert = require('node:assert/strict');
const {createHmac} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

function fixture() {
  const feed = JSON.parse(fs.readFileSync(path.join(__dirname, '../docs/newsletter.json'), 'utf8'));
  const state = {now: 100000, live: false, quota: 100, mail: [], triggers: [], errors: [], records: {}};
  const emailTitle = 'Provide subscriber email address';
  function form(id, publicUrl, entry) {
    const item = {getId: () => 123, getTitle: () => emailTitle, asTextItem: () => item, createResponse: value => value};
    const responses = [];
    const api = {
      getItems: () => [item], getItemById: () => item,
      getId: () => id, getPublishedUrl: () => publicUrl,
      getDestinationType: () => state.tabs ? 'SPREADSHEET' : null,
      getDestinationId: () => 'linked-workbook',
      createResponse: () => ({withItemResponse: value => ({
        toPrefilledUrl: () => publicUrl + '?' + entry + '=' + encodeURIComponent(value)
      })}),
      getResponses: since => responses.filter(r => !since || r.getTimestamp() >= since),
      respond: (value, when = state.now) => responses.push({
        getResponseForItem: field => field === item ? {getResponse: () => value} : null,
        getTimestamp: () => new Date(when)
      })
    };
    return api;
  }
  const signup = form('signup', feed.signup_form, feed.email_field);
  const optOut = form('optOut', 'https://forms.example/unsubscribe', 'entry.456');
  const store = {getProperty: key => state.records[key] ?? null,
    setProperty: (key, value) => {state.records[key] = value;}, getProperties: () => ({...state.records})};
  const context = vm.createContext({
    Date: class extends Date { static now() { return state.now; } },
    console: {info() {}, warn() {}, error: message => state.errors.push(message)},
    PropertiesService: {getScriptProperties: () => store},
    FormApp: {ItemType: {TEXT: 'TEXT'}, DestinationType: {SPREADSHEET: 'SPREADSHEET'}, getActiveForm: () => signup,
      openById: id => ({signup, optOut})[id]},
    SpreadsheetApp: {openById: id => {
      assert.equal(id, 'linked-workbook');
      return {getSheets: () => state.tabs.map(tab => ({
        getFormUrl: () => tab.formUrl, getDataRange: () => ({getValues: () => tab.rows})
      }))};
    }},
    Utilities: {getUuid: () => 'test-secret', base64EncodeWebSafe: bytes => bytes.toString('base64url'),
      computeHmacSha256Signature: (email, secret) => createHmac('sha256', secret).update(email).digest()},
    LockService: {getScriptLock: () => ({waitLock() {}, tryLock: () => !state.locked, releaseLock() {}})},
    ScriptApp: {getProjectTriggers: () => state.triggers, newTrigger: handler => ({timeBased() {return this;},
      everyMinutes() {return this;}, create() {state.triggers.push({getHandlerFunction: () => handler});}})},
    UrlFetchApp: {fetch: url => ({
      getResponseCode: () => state.live || (state.githubPages && url.startsWith('https://audrikaoc.github.io/')) ||
        url.includes('raw.githubusercontent') ? 200 : 404,
      getContentText: () => JSON.stringify(feed)
    })},
    MailApp: {getRemainingDailyQuota: () => state.quota, sendEmail: message => {
      if (state.failure) throw new Error(state.failure);
      state.mail.push(message);
    }}
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'Code.gs'), 'utf8'), context);
  return {state, feed, signup, optOut, emailTitle, setup: context.setupNewsletter, run: context.runNewsletter,
    audit: context.auditNewsletterSheet};
}

test('one welcome, published editions only, retries, and unsubscribe', () => {
  const {state, feed, signup, optOut, setup, run} = fixture();
  signup.respond('archive-reader@example.org', state.now - 1000);
  setup();
  setup();
  assert.equal(state.triggers.length, 1);
  // Simulate an existing installation with unsubscribe links already sent.
  const config = JSON.parse(state.records.config);
  state.records.config = JSON.stringify({...config, optOutId: 'optOut', codeItem: 123});
  state.now += 1000;
  signup.respond(' Reader@example.org ');
  signup.respond('reader@example.org');
  signup.respond('wrong@example.org,other@example.org');
  run();
  assert.equal(state.mail.length, 0);
  state.githubPages = true;
  run();
  run();
  assert.equal(state.mail.length, 1);
  const welcome = state.mail[0];
  assert.equal(welcome.to, 'reader@example.org');
  assert.ok(welcome.body.includes(feed.pick.title) && welcome.body.includes(feed.pick.author));
  const pickPath = 'editors-picks/' + feed.pick.slug + '/';
  assert.ok(welcome.body.includes('https://audrikaoc.github.io/anemonemagazine/' + pickPath));
  state.githubPages = false;
  const token = createHmac('sha256', config.secret).update(welcome.to).digest('base64url');
  feed.issues.unshift({slug: 'new-edition', title: 'New Edition', date: 'Winter 2027', readable: false});
  state.live = true;
  run();
  assert.equal(state.mail.length, 1);
  state.live = false;
  feed.issues[0].readable = true;
  run();
  assert.equal(state.mail.length, 1);
  state.live = true;
  state.quota = 0;
  run();
  assert.equal(state.mail.length, 1);
  // A previous version may have recorded the issue on GitHub Pages before a domain cutover.
  const release = JSON.parse(state.records['issue.new-edition']);
  state.records['issue.new-edition'] = JSON.stringify({number: release.number, at: release.at, title: release.title,
    date: release.date, url: 'https://audrikaoc.github.io/anemonemagazine/new-edition/'});
  state.live = false;
  state.quota = 1;
  run();
  assert.equal(state.mail.length, 1);
  state.live = true;
  state.quota = 1;
  run();
  assert.equal(state.mail.length, 2);
  run();
  assert.deepEqual(state.mail.slice(1).map(m => m.to).sort(), ['archive-reader@example.org', 'reader@example.org']);
  assert.ok(state.mail[1].body.includes('https://www.anemonemagazine.com/new-edition/'));
  feed.issues.reverse();
  feed.issues.find(i => i.slug === 'new-edition').title = 'Corrected title';
  run();
  assert.equal(state.mail.length, 3);
  state.now += 1000;
  optOut.respond(token);
  signup.respond('reader@example.org');
  signup.respond('late@example.org');
  state.quota = 5;
  run();
  const liveWelcome = state.mail.at(-1);
  assert.equal(liveWelcome.to, 'late@example.org');
  assert.ok(liveWelcome.body.includes('https://www.anemonemagazine.com/' + pickPath));
  run();
  assert.equal(state.mail.length, 4);
  feed.issues.push({slug: 'themed-new', title: 'Themed Edition', date: 'Spring 2027', readable: true});
  run();
  assert.deepEqual(state.mail.slice(4).map(m => m.to).sort(), ['archive-reader@example.org', 'late@example.org']);
  for (const letter of state.mail) {
    assert.ok(letter.body.endsWith('Reply with UNSUBSCRIBE to stop receiving these emails.'));
    assert.doesNotMatch(letter.body, /https?:\/\/(?:www\.canva\.com|docs\.google\.com)/);
  }
});

test('quota rejections resume, uncertain handoffs stay held, and concurrent checks skip sending', () => {
  const {state, signup, setup, run} = fixture();
  setup();
  state.live = true;
  signup.respond('reader@example.org', ++state.now);
  state.locked = true;
  run();
  state.locked = false;
  state.failure = 'Service invoked too many times for one day: email';
  run();
  assert.equal(state.mail.length, 0);
  state.failure = null;
  run();
  assert.equal(state.mail.length, 1);
  signup.respond('other@example.org', ++state.now);
  state.failure = 'Connection interrupted';
  run();
  assert.equal(state.errors.length, 1);
  state.failure = null;
  signup.respond('third@example.org', ++state.now);
  run();
  run();
  assert.deepEqual(state.mail.map(m => m.to), ['reader@example.org', 'third@example.org']);
});

test('linked response tab adds sheet-only subscribers and audits announcement delivery', () => {
  const {state, feed, signup, emailTitle, setup, run, audit} = fixture();
  setup();
  const originalConfig = state.records.config;
  state.live = true;
  signup.respond('reader@example.org', ++state.now);
  signup.respond('stopped@example.org');
  run();
  const {secret} = JSON.parse(originalConfig);
  const stopped = createHmac('sha256', secret).update('stopped@example.org').digest('base64url');
  state.records['reader.' + stopped] = JSON.stringify({stopped: true});
  const rows = [
    [emailTitle, 'Timestamp'],
    [' READER@example.org ', new Date(state.now)],
    ['existing-sheet@example.org', new Date(state.now - 10000)],
    ['Existing-Sheet@example.org', new Date(state.now)],
    ['manual@example.org', ''],
    ['stopped@example.org', new Date(state.now)],
    ['invalid@example.org,other@example.org', '']
  ];
  state.tabs = [
    {formUrl: 'https://docs.google.com/forms/d/other-form/edit', rows: [[emailTitle], ['unrelated@example.org']]},
    {formUrl: 'https://docs.google.com/forms/d/signup/edit', rows}
  ];
  setup();
  assert.equal(state.triggers.length, 1);
  assert.equal(state.records.config, originalConfig);
  assert.equal(audit().uniqueSheetSubscribers, 4);
  assert.equal(audit().notSynced, 2);
  assert.equal(audit().unsubscribed, 1);
  assert.equal(audit().latestIssue, null);
  assert.equal(state.mail.length, 2);
  feed.issues.unshift({slug: 'next-edition', title: 'Next Edition', date: 'Winter 2027', readable: true});
  state.quota = 1;
  run();
  assert.equal(audit().latestIssue, 'Next Edition');
  assert.equal(audit().sent, 1);
  assert.equal(audit().awaitingSend, 2);
  state.now++;
  rows.push(['late-sheet@example.org', '']);
  state.quota = 100;
  run();
  run();
  const issues = state.mail.slice(2);
  assert.deepEqual(issues.map(letter => letter.to).sort(),
    ['existing-sheet@example.org', 'manual@example.org', 'reader@example.org']);
  assert.ok(issues.every(letter => letter.subject === 'Next Edition is out · Anemone Magazine'));
  const records = {...state.records};
  assert.equal(audit().sent, 3);
  assert.equal(audit().awaitingSend, 0);
  assert.equal(audit().joinedAfterIssue, 1);
  assert.equal(audit().unsubscribed, 1);
  assert.deepEqual(state.records, records);
  assert.equal(state.mail.length, 5);
});

test('an unrecognized response tab stops delivery with a clear error', () => {
  const {state, feed, setup, run} = fixture();
  setup();
  state.live = true;
  state.tabs = [{formUrl: feed.signup_form, rows: [['Timestamp', 'Wrong Column']]}];
  assert.throws(run, /same title as the signup email question/);
  state.tabs.push({formUrl: feed.signup_form, rows: [['Timestamp', 'Wrong Column']]});
  assert.throws(run, /unique response tab/);
  assert.equal(state.mail.length, 0);
});
