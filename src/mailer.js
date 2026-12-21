// Sends email through Resend when configured; otherwise logs to the console.
export function createMailer({ resendApiKey, mailFrom, fetchImpl = fetch, log = console.log }) {
  return {
    async send({ to, subject, html, replyTo }) {
      if (!resendApiKey) {
        log(`[mail] to=${to} subject="${subject}"`);
        return { id: 'console' };
      }
      const res = await fetchImpl('https://api.resend.com/emails', {
        method: 'POST',
        headers: { Authorization: `Bearer ${resendApiKey}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ from: mailFrom, to, subject, html, ...(replyTo ? { reply_to: replyTo } : {}) }),
      });
      if (!res.ok) throw new Error(`Email failed: ${res.status} ${await res.text()}`);
      return res.json();
    },
  };
}
