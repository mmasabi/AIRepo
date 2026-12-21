import crypto from 'node:crypto';

// Minimal Stripe client over the REST API, so there is no SDK dependency.
export function createStripe({ secretKey, webhookSecret, fetchImpl = fetch }) {
  const enabled = Boolean(secretKey);

  async function call(path, params) {
    const res = await fetchImpl(`https://api.stripe.com/v1/${path}`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${secretKey}`,
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: new URLSearchParams(params).toString(),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(`Stripe error: ${data?.error?.message || res.status}`);
    return data;
  }

  return {
    enabled,
    createCheckoutSession: ({ priceId, userId, email, customerId, successUrl, cancelUrl }) =>
      call('checkout/sessions', {
        mode: 'subscription',
        'line_items[0][price]': priceId,
        'line_items[0][quantity]': '1',
        client_reference_id: String(userId),
        ...(customerId ? { customer: customerId } : { customer_email: email }),
        success_url: successUrl,
        cancel_url: cancelUrl,
        allow_promotion_codes: 'true',
      }),
    createPortalSession: ({ customerId, returnUrl }) =>
      call('billing_portal/sessions', { customer: customerId, return_url: returnUrl }),
    verifyWebhook: (rawBody, signatureHeader, toleranceSec = 300) =>
      verifyStripeSignature(rawBody, signatureHeader, webhookSecret, toleranceSec),
  };
}

export function verifyStripeSignature(rawBody, header, secret, toleranceSec = 300, now = Date.now()) {
  if (!secret || !header) return null;
  const parts = Object.groupBy(header.split(',').map((p) => p.split('=')), ([k]) => k);
  const t = parts.t?.[0]?.[1];
  const sigs = (parts.v1 || []).map(([, v]) => v);
  if (!t || sigs.length === 0) return null;
  if (Math.abs(now / 1000 - Number(t)) > toleranceSec) return null;
  const expected = crypto.createHmac('sha256', secret).update(`${t}.${rawBody}`).digest('hex');
  const ok = sigs.some((s) => s.length === expected.length &&
    crypto.timingSafeEqual(Buffer.from(s), Buffer.from(expected)));
  if (!ok) return null;
  return JSON.parse(rawBody.toString());
}

export function signStripePayload(payload, secret, t = Math.floor(Date.now() / 1000)) {
  const sig = crypto.createHmac('sha256', secret).update(`${t}.${payload}`).digest('hex');
  return `t=${t},v1=${sig}`;
}
