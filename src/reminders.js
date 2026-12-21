import { dueForReminder } from './db.js';
import { reminderEmail } from './emails.js';

export const REMINDER_INTERVAL_DAYS = 7;
export const MAX_REMINDERS = 3;

// Sends overdue reminders for Pro users. Safe to run repeatedly; returns how many were sent.
export async function runReminders({ db, mailer, config, today = new Date().toISOString().slice(0, 10) }) {
  const due = dueForReminder(db, today, REMINDER_INTERVAL_DAYS, MAX_REMINDERS);
  const getOwner = db.prepare('SELECT * FROM users WHERE id = ?');
  const mark = db.prepare('UPDATE invoices SET last_reminder_at = ?, reminder_count = reminder_count + 1 WHERE id = ?');
  let sent = 0;
  for (const inv of due) {
    const owner = getOwner.get(inv.user_id);
    const url = `${config.baseUrl}/i/${inv.public_id}`;
    try {
      const mail = reminderEmail({ inv, owner, url, attempt: inv.reminder_count });
      await mailer.send({ to: inv.client_email, replyTo: owner.email, ...mail });
      mark.run(today, inv.id);
      sent += 1;
    } catch (err) {
      console.error(`[reminders] invoice ${inv.id}: ${err.message}`);
    }
  }
  return sent;
}
