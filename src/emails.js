import { esc, money } from './views.js';

const wrap = (body) => `<div style="font-family:system-ui,sans-serif;max-width:560px;margin:auto;color:#1f2937">${body}</div>`;
const button = (url, label) =>
  `<p><a href="${esc(url)}" style="display:inline-block;background:#4f46e5;color:#fff;padding:12px 20px;border-radius:8px;text-decoration:none">${esc(label)}</a></p>`;

export function invoiceEmail({ inv, owner, url }) {
  return {
    subject: `Invoice ${inv.number} from ${owner.business_name}`,
    html: wrap(`<p>Hi ${esc(inv.client_name)},</p>
<p>${esc(owner.business_name)} has sent you invoice <strong>${esc(inv.number)}</strong> for <strong>${money(inv.total_cents, inv.currency)}</strong>, due on <strong>${esc(inv.due_date)}</strong>.</p>
${button(url, 'View invoice')}<p>Thank you!</p>`),
  };
}

const REMINDER_TONES = [
  (n) => `Just a friendly reminder that invoice <strong>${n}</strong> is now past due.`,
  (n) => `We haven't received payment for invoice <strong>${n}</strong> yet. Could you take a look when you have a moment?`,
  (n) => `Invoice <strong>${n}</strong> is still unpaid. Please arrange payment as soon as possible, or reply to let us know if there's an issue.`,
];

export function reminderEmail({ inv, owner, url, attempt }) {
  const line = REMINDER_TONES[Math.min(attempt, REMINDER_TONES.length - 1)](esc(inv.number));
  return {
    subject: `Reminder: invoice ${inv.number} from ${owner.business_name} is overdue`,
    html: wrap(`<p>Hi ${esc(inv.client_name)},</p><p>${line}</p>
<p>Amount due: <strong>${money(inv.total_cents, inv.currency)}</strong> (was due on ${esc(inv.due_date)}).</p>
${button(url, 'View and pay invoice')}<p>If you've already paid, thank you, and please ignore this message.</p><p>${esc(owner.business_name)}</p>`),
  };
}
