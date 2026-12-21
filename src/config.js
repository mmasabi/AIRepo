export function loadConfig(env = process.env) {
  const port = Number(env.PORT || 3000);
  return {
    port,
    baseUrl: (env.BASE_URL || `http://localhost:${port}`).replace(/\/$/, ''),
    dbFile: env.DATABASE_FILE || 'data/app.db',
    production: env.NODE_ENV === 'production',
    trustProxy: env.TRUST_PROXY === '1',
    stripeSecretKey: env.STRIPE_SECRET_KEY || '',
    stripePriceId: env.STRIPE_PRICE_ID || '',
    stripeWebhookSecret: env.STRIPE_WEBHOOK_SECRET || '',
    resendApiKey: env.RESEND_API_KEY || '',
    mailFrom: env.MAIL_FROM || 'PayNudge <invoices@example.com>',
    freeInvoicesPerMonth: Number(env.FREE_INVOICES_PER_MONTH || 5),
    proPriceLabel: env.PRO_PRICE_LABEL || '$12/month',
  };
}
