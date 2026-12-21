export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export const money = (cents, currency = 'USD') =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency }).format((cents || 0) / 100);

export const today = () => new Date().toISOString().slice(0, 10);

export function statusOf(inv, now = today()) {
  if (inv.status === 'sent' && inv.due_date < now) return 'overdue';
  return inv.status;
}

const badge = (s) => `<span class="badge badge-${s}">${esc(s)}</span>`;

export function layout({ title, user, body, notice }) {
  const nav = user
    ? `<a href="/dashboard">Invoices</a><a href="/clients">Clients</a><a href="/settings">Settings</a>
       <a href="/billing">${user.plan === 'pro' ? 'Pro ✓' : 'Upgrade'}</a>
       <form method="post" action="/logout" class="inline"><button class="link">Log out</button></form>`
    : `<a href="/login">Log in</a><a class="btn" href="/signup">Start free</a>`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)} · PayNudge</title><link rel="stylesheet" href="/style.css"></head>
<body><header class="top"><a class="logo" href="${user ? '/dashboard' : '/'}">PayNudge</a><nav>${nav}</nav></header>
<main>${notice ? `<p class="notice">${esc(notice)}</p>` : ''}${body}</main></body></html>`;
}

export function landing({ config }) {
  return `
<section class="hero">
  <h1>Get paid on time without chasing anyone.</h1>
  <p class="lead">Send professional invoices in a minute. PayNudge follows up with late clients automatically, politely and on schedule, so you never have to write an awkward "just checking in" email again.</p>
  <a class="btn big" href="/signup">Create your free account</a>
</section>
<section class="features">
  <div><h3>Invoices in 60 seconds</h3><p>Add a client and line items, then send. Your client gets a clean link they can view, print or save as a PDF.</p></div>
  <div><h3>Automatic reminders</h3><p>When an invoice is overdue, PayNudge sends a polite reminder every 7 days, up to 3 times, until you mark it paid.</p></div>
  <div><h3>See what you're owed</h3><p>Your dashboard shows outstanding, overdue and recently paid amounts at a glance.</p></div>
</section>
<section class="pricing">
  <div class="plan"><h3>Free</h3><p class="price">$0</p><ul>
    <li>${config.freeInvoicesPerMonth} invoices per month</li><li>Unlimited clients</li><li>Shareable invoice links</li></ul></div>
  <div class="plan pro"><h3>Pro</h3><p class="price">${esc(config.proPriceLabel)}</p><ul>
    <li>Unlimited invoices</li><li><strong>Automatic overdue reminders</strong></li><li>No PayNudge branding on invoices</li></ul></div>
</section>`;
}

export function authForm({ mode, error, values = {} }) {
  const signup = mode === 'signup';
  return `<section class="card narrow"><h1>${signup ? 'Create your account' : 'Log in'}</h1>
${error ? `<p class="error">${esc(error)}</p>` : ''}
<form method="post" action="/${mode}">
  ${signup ? `<label>Business or your name<input name="business_name" required maxlength="120" value="${esc(values.business_name)}"></label>` : ''}
  <label>Email<input type="email" name="email" required value="${esc(values.email)}"></label>
  <label>Password<input type="password" name="password" required minlength="${signup ? 8 : 1}"></label>
  <button class="btn">${signup ? 'Create account' : 'Log in'}</button>
</form>
<p class="muted">${signup ? 'Already have an account? <a href="/login">Log in</a>' : 'New here? <a href="/signup">Create an account</a>'}</p></section>`;
}

export function dashboard({ invoices, stats }) {
  const rows = invoices.map((i) => `<tr>
    <td><a href="/invoices/${i.id}">${esc(i.number)}</a></td><td>${esc(i.client_name)}</td>
    <td>${esc(i.due_date)}</td><td class="num">${money(i.total_cents, i.currency)}</td><td>${badge(statusOf(i))}</td></tr>`).join('');
  return `<div class="row-between"><h1>Invoices</h1><a class="btn" href="/invoices/new">New invoice</a></div>
<div class="stats">
  <div><span>Outstanding</span><strong>${money(stats.outstanding)}</strong></div>
  <div><span>Overdue</span><strong class="danger">${money(stats.overdue)}</strong></div>
  <div><span>Paid, last 30 days</span><strong class="ok">${money(stats.paid30)}</strong></div>
</div>
${invoices.length ? `<table><thead><tr><th>Number</th><th>Client</th><th>Due</th><th class="num">Total</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>`
  : '<p class="empty">No invoices yet. <a href="/clients">Add a client</a>, then create your first invoice.</p>'}`;
}

export function clientsPage({ clients, error }) {
  const rows = clients.map((c) => `<tr><td>${esc(c.name)}</td><td>${esc(c.email)}</td>
    <td><form method="post" action="/clients/${c.id}/delete" class="inline" onsubmit="return confirm('Delete this client and their invoices?')"><button class="link danger">Delete</button></form></td></tr>`).join('');
  return `<h1>Clients</h1>
${error ? `<p class="error">${esc(error)}</p>` : ''}
<form method="post" action="/clients" class="card inline-form">
  <input name="name" placeholder="Client name" required maxlength="120">
  <input name="email" type="email" placeholder="billing@client.com" required>
  <button class="btn">Add client</button>
</form>
${clients.length ? `<table><thead><tr><th>Name</th><th>Email</th><th></th></tr></thead><tbody>${rows}</tbody></table>` : '<p class="empty">No clients yet.</p>'}`;
}

const itemRow = (it = {}) => `<div class="item-row">
  <input name="description" placeholder="Description" value="${esc(it.description)}" maxlength="300">
  <input name="quantity" type="number" step="0.01" min="0" placeholder="Qty" value="${esc(it.quantity ?? 1)}">
  <input name="price" type="number" step="0.01" min="0" placeholder="Unit price" value="${esc(it.price ?? '')}"></div>`;

export function invoiceForm({ clients, error, defaults }) {
  if (!clients.length) return `<h1>New invoice</h1><p class="empty">Add a client first. <a href="/clients">Go to clients</a></p>`;
  const opts = clients.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('');
  const currencies = ['USD', 'EUR', 'GBP', 'CAD', 'AUD'].map((c) => `<option>${c}</option>`).join('');
  return `<h1>New invoice</h1>${error ? `<p class="error">${esc(error)}</p>` : ''}
<form method="post" action="/invoices" class="card">
  <div class="grid3">
    <label>Client<select name="client_id" required>${opts}</select></label>
    <label>Issue date<input type="date" name="issue_date" required value="${esc(defaults.issue_date)}"></label>
    <label>Due date<input type="date" name="due_date" required value="${esc(defaults.due_date)}"></label>
  </div>
  <label>Currency<select name="currency">${currencies}</select></label>
  <h3>Line items</h3>
  <div id="items">${itemRow()}${itemRow({ quantity: '' })}</div>
  <button type="button" class="link" id="add-item">+ Add line</button>
  <label>Notes (optional)<textarea name="notes" rows="2" maxlength="1000"></textarea></label>
  <button class="btn">Save draft</button>
</form>
<template id="row-tpl">${itemRow({ quantity: '' })}</template>
<script>document.getElementById('add-item').onclick=()=>document.getElementById('items').append(document.getElementById('row-tpl').content.cloneNode(true));</script>`;
}

function invoiceDocument({ inv, items, owner }) {
  const rows = items.map((it) => `<tr><td>${esc(it.description)}</td><td class="num">${esc(it.quantity)}</td>
    <td class="num">${money(it.unit_price_cents, inv.currency)}</td><td class="num">${money(Math.round(it.quantity * it.unit_price_cents), inv.currency)}</td></tr>`).join('');
  return `<article class="invoice">
  <div class="row-between"><div><h2>${esc(owner.business_name)}</h2><p class="muted">${esc(owner.email)}</p></div>
    <div class="right"><h2>Invoice ${esc(inv.number)}</h2>${badge(statusOf(inv))}</div></div>
  <div class="row-between meta"><div><span class="muted">Billed to</span><br><strong>${esc(inv.client_name)}</strong><br>${esc(inv.client_email)}</div>
    <div class="right"><span class="muted">Issued</span> ${esc(inv.issue_date)}<br><span class="muted">Due</span> <strong>${esc(inv.due_date)}</strong></div></div>
  <table><thead><tr><th>Description</th><th class="num">Qty</th><th class="num">Unit price</th><th class="num">Amount</th></tr></thead>
  <tbody>${rows}</tbody><tfoot><tr><th colspan="3" class="num">Total</th><th class="num">${money(inv.total_cents, inv.currency)}</th></tr></tfoot></table>
  ${inv.notes ? `<p><span class="muted">Notes</span><br>${esc(inv.notes)}</p>` : ''}
  ${owner.payment_instructions ? `<div class="pay"><strong>How to pay</strong><p>${esc(owner.payment_instructions).replace(/\n/g, '<br>')}</p></div>` : ''}
</article>`;
}

export function invoicePage({ inv, items, owner, config }) {
  const s = statusOf(inv);
  const actions = [];
  if (inv.status === 'draft') actions.push(`<form method="post" action="/invoices/${inv.id}/send" class="inline"><button class="btn">Send to client</button></form>`);
  if (inv.status === 'sent') actions.push(`<form method="post" action="/invoices/${inv.id}/send" class="inline"><button class="btn secondary">Resend</button></form>`,
    `<form method="post" action="/invoices/${inv.id}/paid" class="inline"><button class="btn">Mark as paid</button></form>`);
  actions.push(`<form method="post" action="/invoices/${inv.id}/delete" class="inline" onsubmit="return confirm('Delete this invoice?')"><button class="link danger">Delete</button></form>`);
  const reminderNote = inv.status === 'sent'
    ? owner.plan === 'pro'
      ? `<p class="muted">Automatic reminders: ${inv.reminder_count} sent${inv.last_reminder_at ? `, last on ${esc(inv.last_reminder_at)}` : ''}. ${s === 'overdue' ? 'The next one goes out within 7 days of the last.' : 'They start once the invoice is overdue.'}</p>`
      : `<p class="muted">Want PayNudge to chase this invoice when it's overdue? <a href="/billing">Upgrade to Pro</a>.</p>`
    : '';
  return `<div class="row-between"><a href="/dashboard">← All invoices</a><div class="actions">${actions.join('')}</div></div>
<p class="muted">Client link: <a href="${config.baseUrl}/i/${esc(inv.public_id)}" target="_blank">${config.baseUrl}/i/${esc(inv.public_id)}</a></p>
${reminderNote}
${invoiceDocument({ inv, items, owner })}`;
}

export function publicInvoice({ inv, items, owner }) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Invoice ${esc(inv.number)} from ${esc(owner.business_name)}</title>
<link rel="stylesheet" href="/style.css"></head><body class="public"><main>
<p class="no-print right"><button class="btn secondary" onclick="window.print()">Print or save as PDF</button></p>
${invoiceDocument({ inv, items, owner })}
${owner.plan === 'pro' ? '' : '<p class="muted center no-print">Sent with <a href="/">PayNudge</a>, free invoicing that chases late payments for you.</p>'}
</main></body></html>`;
}

export function settingsPage({ user, saved }) {
  return `<h1>Settings</h1>${saved ? '<p class="notice">Saved.</p>' : ''}
<form method="post" action="/settings" class="card">
  <label>Business name<input name="business_name" required maxlength="120" value="${esc(user.business_name)}"></label>
  <label>Payment instructions (shown on every invoice)<textarea name="payment_instructions" rows="4" maxlength="1000" placeholder="Bank transfer: IBAN ...&#10;PayPal: you@example.com">${esc(user.payment_instructions)}</textarea></label>
  <button class="btn">Save</button>
</form>`;
}

export function billingPage({ user, config, stripeEnabled, used, error }) {
  if (user.plan === 'pro') {
    return `<h1>Billing</h1><div class="card"><p>You're on <strong>Pro</strong>. Thank you!</p>
${stripeEnabled && user.stripe_customer_id ? '<form method="post" action="/billing/portal"><button class="btn secondary">Manage subscription</button></form>' : ''}</div>`;
  }
  return `<h1>Upgrade to Pro</h1>${error ? `<p class="error">${esc(error)}</p>` : ''}
<div class="card"><p>You've created <strong>${used} of ${config.freeInvoicesPerMonth}</strong> free invoices this month.</p>
<p>Pro (${esc(config.proPriceLabel)}) gives you unlimited invoices, <strong>automatic overdue reminders</strong> and invoices without PayNudge branding.</p>
${stripeEnabled ? '<form method="post" action="/billing/checkout"><button class="btn big">Upgrade to Pro</button></form>'
  : '<p class="muted">Billing isn\'t configured yet. Set STRIPE_SECRET_KEY, STRIPE_PRICE_ID and STRIPE_WEBHOOK_SECRET.</p>'}</div>`;
}

export function notFound() {
  return '<h1>Not found</h1><p><a href="/">Go home</a></p>';
}
