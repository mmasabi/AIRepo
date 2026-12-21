import { loadConfig } from './config.js';
import { openDb } from './db.js';
import { createApp } from './app.js';
import { createMailer } from './mailer.js';
import { createStripe } from './stripe.js';
import { runReminders } from './reminders.js';

const config = loadConfig();
const db = openDb(config.dbFile);
const mailer = createMailer(config);
const stripe = createStripe({ secretKey: config.stripeSecretKey, webhookSecret: config.stripeWebhookSecret });

createApp({ db, config, mailer, stripe }).listen(config.port, () => {
  console.log(`PayNudge running at ${config.baseUrl}`);
});

// Check for overdue invoices every hour.
const tick = () => runReminders({ db, mailer, config })
  .then((n) => n && console.log(`[reminders] sent ${n}`))
  .catch((err) => console.error('[reminders]', err));
setTimeout(tick, 5_000);
setInterval(tick, 60 * 60_000);
db.prepare('DELETE FROM sessions WHERE expires_at < ?').run(Date.now());
