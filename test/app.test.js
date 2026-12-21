import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { openDb } from '../src/db.js';
import { createApp } from '../src/app.js';
import { loadConfig } from '../src/config.js';
import { createStripe, signStripePayload } from '../src/stripe.js';
import { runReminders } from '../src/reminders.js';

const outbox = [];
const mailer = { send: async (m) => { outbox.push(m); return { id: 'test' }; } };
const db = openDb(':memory:');
let server, base, config;

before(async () => {
  config = loadConfig({ FREE_INVOICES_PER_MONTH: '2' });
  const stripe = createStripe({ secretKey: '', webhookSecret: 'whsec_test' });
  server = createApp({ db, config, mailer, stripe }).listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${server.address().port}`;
  config.baseUrl = base;
});
after(() => server.close());

function client() {
  let cookie = '';
  return async (path, { form, method, headers = {} } = {}) => {
    const res = await fetch(base + path, {
      method: method || (form ? 'POST' : 'GET'),
      redirect: 'manual',
      headers: { ...(cookie ? { cookie } : {}), ...(form ? { 'content-type': 'application/x-www-form-urlencoded' } : {}), ...headers },
      body: form ? new URLSearchParams(form).toString() : undefined,
    });
    const set = res.headers.get('set-cookie');
    if (set) cookie = set.split(';')[0];
    return { status: res.status, location: res.headers.get('location'), text: await res.text() };
  };
}

async function signedUpUser(email) {
  const http = client();
  const r = await http('/signup', { form: { email, password: 'correct-horse', business_name: 'Acme Design <b>' } });
  assert.equal(r.status, 302);
  await http('/clients', { form: { name: 'Globex', email: 'ap@globex.test' } });
  const clientId = db.prepare('SELECT id FROM clients WHERE email = ? ORDER BY id DESC').get('ap@globex.test').id;
  return { http, clientId, userId: db.prepare('SELECT id FROM users WHERE email = ?').get(email).id };
}

const invoiceForm = (clientId, extra = {}) => new URLSearchParams([
  ['client_id', String(clientId)], ['issue_date', '2026-01-01'], ['due_date', '2026-01-15'], ['currency', 'USD'],
  ['description', 'Logo design'], ['quantity', '2'], ['price', '150.50'],
  ['description', 'Hosting'], ['quantity', '1'], ['price', '20'],
  ...Object.entries(extra),
]);

test('landing page renders', async () => {
  const r = await client()('/');
  assert.equal(r.status, 200);
  assert.match(r.text, /Get paid on time/);
});

test('signup, invoice, send, public link, mark paid', async () => {
  const { http, clientId } = await signedUpUser('a@test.com');
  const created = await http('/invoices', { form: invoiceForm(clientId) });
  assert.equal(created.status, 302);
  const id = created.location.match(/\/invoices\/(\d+)/)[1];

  const page = await http(`/invoices/${id}`);
  assert.match(page.text, /INV-0001/);
  assert.match(page.text, /\$321\.00/); // 2 x 150.50 + 20
  assert.match(page.text, /Acme Design &lt;b&gt;/); // escaped output

  const inv = db.prepare('SELECT * FROM invoices WHERE id = ?').get(id);
  assert.equal((await client()(`/i/${inv.public_id}`)).status, 404, 'drafts are not public');

  await http(`/invoices/${id}/send`, { method: 'POST' });
  assert.equal(outbox.at(-1).to, 'ap@globex.test');
  assert.match(outbox.at(-1).html, new RegExp(`/i/${inv.public_id}`));
  const pub = await client()(`/i/${inv.public_id}`);
  assert.equal(pub.status, 200);
  assert.match(pub.text, /Sent with/);

  const dash = await http('/dashboard');
  assert.match(dash.text, /overdue/);

  await http(`/invoices/${id}/paid`, { method: 'POST' });
  assert.equal(db.prepare('SELECT status FROM invoices WHERE id = ?').get(id).status, 'paid');
});

test('users cannot see each other\'s invoices', async () => {
  const a = await signedUpUser('owner@test.com');
  const created = await a.http('/invoices', { form: invoiceForm(a.clientId) });
  const id = created.location.match(/\/invoices\/(\d+)/)[1];
  const b = await signedUpUser('intruder@test.com');
  assert.equal((await b.http(`/invoices/${id}`)).status, 404);
  assert.equal((await b.http(`/invoices/${id}/delete`, { method: 'POST' })).status, 404);
  const bad = await b.http('/invoices', { form: invoiceForm(a.clientId) });
  assert.equal(bad.status, 400, 'cannot invoice another user\'s client');
});

test('free plan limit redirects to billing', async () => {
  const { http, clientId } = await signedUpUser('limit@test.com');
  assert.equal((await http('/invoices', { form: invoiceForm(clientId) })).status, 302);
  assert.equal((await http('/invoices', { form: invoiceForm(clientId) })).status, 302);
  const third = await http('/invoices', { form: invoiceForm(clientId) });
  assert.equal(third.location, '/billing?notice=limit');
});

test('cross-site posts are blocked', async () => {
  const { http } = await signedUpUser('csrf@test.com');
  const r = await http('/settings', { form: { business_name: 'Hacked' }, headers: { origin: 'https://evil.example' } });
  assert.equal(r.status, 403);
});

test('wrong password is rejected', async () => {
  await signedUpUser('pw@test.com');
  const r = await client()('/login', { form: { email: 'pw@test.com', password: 'nope' } });
  assert.equal(r.status, 400);
});

test('stripe webhook upgrades and downgrades', async () => {
  const { userId } = await signedUpUser('pro@test.com');
  const post = (event, secret = 'whsec_test') => {
    const body = JSON.stringify(event);
    return fetch(`${base}/webhooks/stripe`, { method: 'POST', body, headers: { 'content-type': 'application/json', 'stripe-signature': signStripePayload(body, secret) } });
  };
  const checkout = { type: 'checkout.session.completed', data: { object: { mode: 'subscription', client_reference_id: String(userId), customer: 'cus_1', subscription: 'sub_1' } } };
  assert.equal((await post(checkout, 'wrong')).status, 400);
  assert.equal((await post(checkout)).status, 200);
  assert.equal(db.prepare('SELECT plan FROM users WHERE id = ?').get(userId).plan, 'pro');
  await post({ type: 'customer.subscription.deleted', data: { object: { id: 'sub_1' } } });
  assert.equal(db.prepare('SELECT plan FROM users WHERE id = ?').get(userId).plan, 'free');
});

test('reminders go out for overdue Pro invoices, weekly, at most 3', async () => {
  const { http, clientId, userId } = await signedUpUser('remind@test.com');
  db.prepare("UPDATE users SET plan = 'pro' WHERE id = ?").run(userId);
  const created = await http('/invoices', { form: invoiceForm(clientId) });
  const id = Number(created.location.match(/\/invoices\/(\d+)/)[1]);
  await http(`/invoices/${id}/send`, { method: 'POST' });

  const run = (today) => runReminders({ db, mailer, config, today });
  const mine = () => outbox.filter((m) => m.subject.startsWith('Reminder') && m.replyTo === 'remind@test.com').length;
  await run('2026-01-10'); assert.equal(mine(), 0, 'not overdue yet');
  await run('2026-01-16'); assert.equal(mine(), 1);
  await run('2026-01-18'); assert.equal(mine(), 1, 'waits 7 days');
  await run('2026-01-23'); await run('2026-01-30'); await run('2026-02-06');
  assert.equal(mine(), 3, 'stops after 3');
});
