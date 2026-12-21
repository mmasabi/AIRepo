# PayNudge

Invoicing for freelancers and small agencies that **chases late payments automatically**.

Users create and send invoices in about a minute. When a client is late, PayNudge emails polite, gradually firmer
reminders every 7 days, up to 3 times, until the invoice is marked paid.

## Why this business

- **A painful, common problem.** Freelancers lose time and money chasing unpaid invoices, and writing
  "just following up" emails is the part they hate most.
- **People already pay for this.** Invoicing and accounts-receivable tools are a proven subscription market.
  The automatic follow-up is the feature people pay to upgrade for.
- **Low cost to run.** One server, SQLite and an email API. Gross margins are above 90%.
- **Built-in growth.** Every invoice on the free plan carries a "Sent with PayNudge" link, so clients see the
  product each time a user bills them.

### The path to $1M a year

| Paying users | Price     | Annual revenue |
|-------------:|-----------|---------------:|
| 1,000        | $12/month | $144,000       |
| 3,500        | $12/month | $504,000       |
| **7,000**    | $12/month | **$1,008,000** |

Ways to get there faster: an annual plan ($120/year), a Team plan ($39/month for agencies), and taking card
payments on invoices through Stripe Connect for a small fee per payment.

## Plans

| | Free | Pro ($12/month) |
|---|---|---|
| Invoices | 5 per month | Unlimited |
| Shareable invoice link, print or PDF | ✓ | ✓ |
| Automatic overdue reminders | — | ✓ |
| PayNudge branding on invoices | Shown | Removed |

## Run it locally

Requires Node.js 22.13 or later. The database is Node's built-in SQLite, so there are no native modules to build.

```bash
npm install
npm start          # http://localhost:3000
npm test
```

With no keys set, emails are printed to the console and the billing page says billing isn't configured.

## Go live

1. **Stripe:** create a Product with a recurring $12/month Price. Set `STRIPE_SECRET_KEY` and `STRIPE_PRICE_ID`.
   Add a webhook endpoint at `https://your-domain/webhooks/stripe` for the events `checkout.session.completed`,
   `customer.subscription.updated` and `customer.subscription.deleted`, and set `STRIPE_WEBHOOK_SECRET`.
   Turn on the Customer Portal in Stripe so users can manage or cancel their subscription.
2. **Email:** verify your domain with [Resend](https://resend.com) and set `RESEND_API_KEY` and `MAIL_FROM`.
3. **Hosting:** any Node host with a persistent disk works, such as Render, Railway, Fly.io or a $5 VPS.
   Set `NODE_ENV=production`, `BASE_URL` and `DATABASE_FILE` (on the persistent disk). Behind a proxy,
   also set `TRUST_PROXY=1`.

See `.env.example` for every setting.

## Project layout

```
src/server.js     entry point; runs the reminder job every hour
src/app.js        routes: auth, clients, invoices, billing, Stripe webhook
src/db.js         SQLite schema and queries
src/auth.js       scrypt password hashing, sessions, rate limiting
src/stripe.js     Stripe Checkout, Customer Portal and webhook signature checks
src/reminders.js  overdue reminder schedule
src/emails.js     invoice and reminder email templates
src/views.js      HTML pages
test/             end-to-end tests (node:test)
```

## Ideas for next steps

- Accept card payments right on the invoice (Stripe Connect) and mark invoices paid automatically.
- Recurring invoices for retainers.
- Password reset and email verification.
- Tax lines and discounts.
