import express from 'express';
import crypto from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as auth from './auth.js';
import * as v from './views.js';
import { listInvoices, getInvoice, getInvoiceByPublicId, getItems } from './db.js';
import { invoiceEmail } from './emails.js';

const publicDir = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public');
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const CURRENCIES = new Set(['USD', 'EUR', 'GBP', 'CAD', 'AUD']);
const NOTICES = {
  sent: 'Invoice sent to your client.',
  paid: 'Marked as paid. Nice!',
  upgraded: "Welcome to Pro! Automatic reminders are now on.",
  limit: "You've reached this month's free invoice limit. Upgrade to keep invoicing.",
  created: 'Draft saved. Review it, then send it to your client.',
};

const toArray = (x) => (x === undefined ? [] : Array.isArray(x) ? x : [x]);
const str = (x, max = 500) => String(x ?? '').trim().slice(0, max);
const addDays = (date, n) => new Date(Date.parse(date) + n * 86400_000).toISOString().slice(0, 10);

export function createApp({ db, config, mailer, stripe }) {
  const app = express();
  app.disable('x-powered-by');
  if (config.trustProxy) app.set('trust proxy', 1);
  const limitAuth = auth.rateLimiter({ max: 10, windowMs: 15 * 60_000 });

  // Stripe webhooks need the raw body for signature checks, so register before body parsers.
  app.post('/webhooks/stripe', express.raw({ type: '*/*', limit: '1mb' }), (req, res) => {
    const event = stripe.verifyWebhook(req.body, req.get('stripe-signature'));
    if (!event) return res.status(400).send('Invalid signature');
    handleStripeEvent(db, event);
    res.json({ received: true });
  });

  app.use((req, res, next) => {
    res.set({
      'X-Content-Type-Options': 'nosniff',
      'X-Frame-Options': 'DENY',
      'Referrer-Policy': 'same-origin',
    });
    next();
  });
  app.use(express.static(publicDir, { maxAge: '1h' }));
  app.use(express.urlencoded({ extended: false, limit: '100kb' }));

  // Reject cross-site form posts (CSRF protection alongside SameSite cookies).
  app.use((req, res, next) => {
    if (req.method !== 'POST') return next();
    const origin = req.get('origin');
    if (origin) {
      try { if (new URL(origin).host !== req.get('host')) return res.status(403).send('Cross-site request blocked'); }
      catch { return res.status(403).send('Bad origin'); }
    } else if (req.get('sec-fetch-site') === 'cross-site') {
      return res.status(403).send('Cross-site request blocked');
    }
    next();
  });

  app.use((req, res, next) => {
    const token = auth.parseCookies(req.get('cookie')).sid;
    req.sessionToken = token;
    req.user = auth.userForToken(db, token);
    next();
  });

  const render = (req, res, title, body, status = 200) =>
    res.status(status).send(v.layout({ title, user: req.user, body, notice: NOTICES[req.query.notice] }));
  const requireUser = (req, res, next) => (req.user ? next() : res.redirect('/login'));
  const setSession = (res, userId) => {
    const { token, maxAge } = auth.createSession(db, userId);
    res.cookie('sid', token, { httpOnly: true, sameSite: 'lax', secure: config.production, maxAge: maxAge * 1000, path: '/' });
  };
  const invoicesThisMonth = (userId) => db.prepare(
    "SELECT COUNT(*) AS n FROM invoices WHERE user_id = ? AND created_at >= date('now', 'start of month')").get(userId).n;

  // ---------- public pages ----------
  app.get('/', (req, res) => (req.user ? res.redirect('/dashboard') : render(req, res, 'Get paid on time', v.landing({ config }))));
  app.get('/healthz', (req, res) => res.json({ ok: true }));

  app.get('/signup', (req, res) => render(req, res, 'Sign up', v.authForm({ mode: 'signup' })));
  app.post('/signup', (req, res) => {
    const values = { email: str(req.body.email, 254).toLowerCase(), business_name: str(req.body.business_name, 120) };
    const password = String(req.body.password ?? '');
    const fail = (error, status = 400) => render(req, res, 'Sign up', v.authForm({ mode: 'signup', error, values }), status);
    if (!limitAuth(`signup:${req.ip}`)) return fail('Too many attempts. Try again later.', 429);
    if (!EMAIL_RE.test(values.email)) return fail('Please enter a valid email.');
    if (!values.business_name) return fail('Please enter your business name.');
    if (password.length < 8) return fail('Password must be at least 8 characters.');
    if (db.prepare('SELECT 1 FROM users WHERE email = ?').get(values.email)) return fail('An account with that email already exists.');
    const { lastInsertRowid } = db.prepare('INSERT INTO users (email, password_hash, business_name) VALUES (?, ?, ?)')
      .run(values.email, auth.hashPassword(password), values.business_name);
    setSession(res, Number(lastInsertRowid));
    res.redirect('/clients');
  });

  app.get('/login', (req, res) => render(req, res, 'Log in', v.authForm({ mode: 'login' })));
  app.post('/login', (req, res) => {
    const email = str(req.body.email, 254).toLowerCase();
    const fail = (error, status = 400) => render(req, res, 'Log in', v.authForm({ mode: 'login', error, values: { email } }), status);
    if (!limitAuth(`login:${req.ip}`)) return fail('Too many attempts. Try again later.', 429);
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
    if (!user || !auth.verifyPassword(String(req.body.password ?? ''), user.password_hash)) return fail('Wrong email or password.');
    setSession(res, user.id);
    res.redirect('/dashboard');
  });

  app.post('/logout', (req, res) => {
    auth.destroySession(db, req.sessionToken);
    res.clearCookie('sid', { path: '/' });
    res.redirect('/');
  });

  app.get('/i/:publicId', (req, res) => {
    const inv = getInvoiceByPublicId(db, req.params.publicId);
    if (!inv || inv.status === 'draft') return render(req, res, 'Not found', v.notFound(), 404);
    const owner = db.prepare('SELECT * FROM users WHERE id = ?').get(inv.user_id);
    res.send(v.publicInvoice({ inv, items: getItems(db, inv.id), owner }));
  });

  // ---------- signed-in pages ----------
  app.get('/dashboard', requireUser, (req, res) => {
    const invoices = listInvoices(db, req.user.id);
    const now = v.today();
    const since = addDays(now, -30);
    const stats = { outstanding: 0, overdue: 0, paid30: 0 };
    for (const i of invoices) {
      if (i.status === 'sent') {
        stats.outstanding += i.total_cents;
        if (i.due_date < now) stats.overdue += i.total_cents;
      }
      if (i.status === 'paid' && i.paid_at >= since) stats.paid30 += i.total_cents;
    }
    render(req, res, 'Invoices', v.dashboard({ invoices, stats }));
  });

  const clientsFor = (userId) => db.prepare('SELECT * FROM clients WHERE user_id = ? ORDER BY name').all(userId);
  app.get('/clients', requireUser, (req, res) => render(req, res, 'Clients', v.clientsPage({ clients: clientsFor(req.user.id) })));
  app.post('/clients', requireUser, (req, res) => {
    const name = str(req.body.name, 120);
    const email = str(req.body.email, 254);
    if (!name || !EMAIL_RE.test(email)) {
      return render(req, res, 'Clients', v.clientsPage({ clients: clientsFor(req.user.id), error: 'Enter a name and a valid email.' }), 400);
    }
    db.prepare('INSERT INTO clients (user_id, name, email) VALUES (?, ?, ?)').run(req.user.id, name, email);
    res.redirect('/clients');
  });
  app.post('/clients/:id/delete', requireUser, (req, res) => {
    db.prepare('DELETE FROM clients WHERE id = ? AND user_id = ?').run(Number(req.params.id), req.user.id);
    res.redirect('/clients');
  });

  const atLimit = (user) => user.plan !== 'pro' && invoicesThisMonth(user.id) >= config.freeInvoicesPerMonth;
  const formDefaults = () => ({ issue_date: v.today(), due_date: addDays(v.today(), 14) });

  app.get('/invoices/new', requireUser, (req, res) => {
    if (atLimit(req.user)) return res.redirect('/billing?notice=limit');
    render(req, res, 'New invoice', v.invoiceForm({ clients: clientsFor(req.user.id), defaults: formDefaults() }));
  });

  app.post('/invoices', requireUser, (req, res) => {
    if (atLimit(req.user)) return res.redirect('/billing?notice=limit');
    const clients = clientsFor(req.user.id);
    const fail = (error) => render(req, res, 'New invoice', v.invoiceForm({ clients, error, defaults: formDefaults() }), 400);
    const client = clients.find((c) => c.id === Number(req.body.client_id));
    const issue = str(req.body.issue_date, 10);
    const due = str(req.body.due_date, 10);
    const currency = CURRENCIES.has(req.body.currency) ? req.body.currency : 'USD';
    if (!client) return fail('Choose a client.');
    if (!DATE_RE.test(issue) || !DATE_RE.test(due) || Number.isNaN(Date.parse(issue)) || Number.isNaN(Date.parse(due))) return fail('Enter valid dates.');
    if (due < issue) return fail('The due date must be on or after the issue date.');

    const descs = toArray(req.body.description), qtys = toArray(req.body.quantity), prices = toArray(req.body.price);
    const items = [];
    for (let k = 0; k < Math.min(descs.length, 50); k++) {
      const description = str(descs[k], 300);
      if (!description) continue;
      const quantity = Number(qtys[k] || 1);
      const price = Number(prices[k]);
      if (!Number.isFinite(quantity) || quantity <= 0 || quantity > 1e6) return fail(`Check the quantity for "${description}".`);
      if (!Number.isFinite(price) || price < 0 || price > 1e9) return fail(`Check the price for "${description}".`);
      items.push({ description, quantity, cents: Math.round(price * 100) });
    }
    if (!items.length) return fail('Add at least one line item.');

    const count = db.prepare('SELECT COUNT(*) AS n FROM invoices WHERE user_id = ?').get(req.user.id).n;
    const number = `INV-${String(count + 1).padStart(4, '0')}`;
    const publicId = crypto.randomBytes(12).toString('base64url');
    db.exec('BEGIN');
    try {
      const { lastInsertRowid: id } = db.prepare(`INSERT INTO invoices (user_id, client_id, number, public_id, issue_date, due_date, currency, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`).run(req.user.id, client.id, number, publicId, issue, due, currency, str(req.body.notes, 1000));
      const add = db.prepare('INSERT INTO invoice_items (invoice_id, description, quantity, unit_price_cents) VALUES (?, ?, ?, ?)');
      for (const it of items) add.run(id, it.description, it.quantity, it.cents);
      db.exec('COMMIT');
      res.redirect(`/invoices/${id}?notice=created`);
    } catch (err) {
      db.exec('ROLLBACK');
      throw err;
    }
  });

  const loadInvoice = (req, res, next) => {
    req.invoice = getInvoice(db, req.user.id, Number(req.params.id));
    if (!req.invoice) return render(req, res, 'Not found', v.notFound(), 404);
    next();
  };

  app.get('/invoices/:id', requireUser, loadInvoice, (req, res) => {
    const inv = req.invoice;
    render(req, res, `Invoice ${inv.number}`, v.invoicePage({ inv, items: getItems(db, inv.id), owner: req.user, config }));
  });

  app.post('/invoices/:id/send', requireUser, loadInvoice, async (req, res, next) => {
    try {
      const inv = req.invoice;
      if (inv.status === 'paid') return res.redirect(`/invoices/${inv.id}`);
      const mail = invoiceEmail({ inv, owner: req.user, url: `${config.baseUrl}/i/${inv.public_id}` });
      await mailer.send({ to: inv.client_email, replyTo: req.user.email, ...mail });
      db.prepare("UPDATE invoices SET status = 'sent', sent_at = COALESCE(sent_at, datetime('now')) WHERE id = ?").run(inv.id);
      res.redirect(`/invoices/${inv.id}?notice=sent`);
    } catch (err) { next(err); }
  });

  app.post('/invoices/:id/paid', requireUser, loadInvoice, (req, res) => {
    db.prepare("UPDATE invoices SET status = 'paid', paid_at = date('now') WHERE id = ?").run(req.invoice.id);
    res.redirect(`/invoices/${req.invoice.id}?notice=paid`);
  });

  app.post('/invoices/:id/delete', requireUser, loadInvoice, (req, res) => {
    db.prepare('DELETE FROM invoices WHERE id = ?').run(req.invoice.id);
    res.redirect('/dashboard');
  });

  app.get('/settings', requireUser, (req, res) => render(req, res, 'Settings', v.settingsPage({ user: req.user, saved: req.query.saved === '1' })));
  app.post('/settings', requireUser, (req, res) => {
    const name = str(req.body.business_name, 120) || req.user.business_name;
    db.prepare('UPDATE users SET business_name = ?, payment_instructions = ? WHERE id = ?')
      .run(name, str(req.body.payment_instructions, 1000), req.user.id);
    res.redirect('/settings?saved=1');
  });

  // ---------- billing ----------
  const stripeReady = stripe.enabled && Boolean(config.stripePriceId);
  app.get('/billing', requireUser, (req, res) => {
    render(req, res, 'Billing', v.billingPage({ user: req.user, config, stripeEnabled: stripeReady, used: invoicesThisMonth(req.user.id) }));
  });

  app.post('/billing/checkout', requireUser, async (req, res, next) => {
    if (!stripeReady) return res.redirect('/billing');
    try {
      const session = await stripe.createCheckoutSession({
        priceId: config.stripePriceId, userId: req.user.id, email: req.user.email, customerId: req.user.stripe_customer_id,
        successUrl: `${config.baseUrl}/billing?notice=upgraded`, cancelUrl: `${config.baseUrl}/billing`,
      });
      res.redirect(303, session.url);
    } catch (err) { next(err); }
  });

  app.post('/billing/portal', requireUser, async (req, res, next) => {
    if (!stripeReady || !req.user.stripe_customer_id) return res.redirect('/billing');
    try {
      const portal = await stripe.createPortalSession({ customerId: req.user.stripe_customer_id, returnUrl: `${config.baseUrl}/billing` });
      res.redirect(303, portal.url);
    } catch (err) { next(err); }
  });

  app.use((req, res) => render(req, res, 'Not found', v.notFound(), 404));
  app.use((err, req, res, _next) => {
    console.error(err);
    render(req, res, 'Error', '<h1>Something went wrong</h1><p>Please try again.</p>', 500);
  });
  return app;
}

export function handleStripeEvent(db, event) {
  const obj = event.data?.object || {};
  switch (event.type) {
    case 'checkout.session.completed': {
      const userId = Number(obj.client_reference_id);
      if (!userId || obj.mode !== 'subscription') return;
      db.prepare("UPDATE users SET plan = 'pro', stripe_customer_id = ?, stripe_subscription_id = ? WHERE id = ?")
        .run(obj.customer ?? null, obj.subscription ?? null, userId);
      return;
    }
    case 'customer.subscription.updated':
    case 'customer.subscription.deleted': {
      const active = event.type === 'customer.subscription.updated' && ['active', 'trialing', 'past_due'].includes(obj.status);
      db.prepare('UPDATE users SET plan = ? WHERE stripe_subscription_id = ?').run(active ? 'pro' : 'free', obj.id);
      return;
    }
    default:
  }
}
