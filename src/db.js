import { DatabaseSync } from 'node:sqlite';
import fs from 'node:fs';
import path from 'node:path';

export function openDb(file) {
  if (file !== ':memory:') fs.mkdirSync(path.dirname(file), { recursive: true });
  const db = new DatabaseSync(file);
  db.exec(`
    PRAGMA journal_mode = WAL;
    PRAGMA foreign_keys = ON;

    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY,
      email TEXT UNIQUE NOT NULL COLLATE NOCASE,
      password_hash TEXT NOT NULL,
      business_name TEXT NOT NULL,
      payment_instructions TEXT NOT NULL DEFAULT '',
      plan TEXT NOT NULL DEFAULT 'free',
      stripe_customer_id TEXT,
      stripe_subscription_id TEXT,
      created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS clients (
      id INTEGER PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      email TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS invoices (
      id INTEGER PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
      number TEXT NOT NULL,
      public_id TEXT UNIQUE NOT NULL,
      issue_date TEXT NOT NULL,
      due_date TEXT NOT NULL,
      currency TEXT NOT NULL DEFAULT 'USD',
      notes TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'draft',
      sent_at TEXT,
      paid_at TEXT,
      last_reminder_at TEXT,
      reminder_count INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS invoice_items (
      id INTEGER PRIMARY KEY,
      invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
      description TEXT NOT NULL,
      quantity REAL NOT NULL,
      unit_price_cents INTEGER NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_invoices_user ON invoices(user_id);
    CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status, due_date);
  `);
  return db;
}

const INVOICE_SELECT = `
  SELECT i.*, c.name AS client_name, c.email AS client_email,
    COALESCE((SELECT SUM(ROUND(quantity * unit_price_cents)) FROM invoice_items WHERE invoice_id = i.id), 0) AS total_cents
  FROM invoices i JOIN clients c ON c.id = i.client_id`;

export function listInvoices(db, userId) {
  return db.prepare(`${INVOICE_SELECT} WHERE i.user_id = ? ORDER BY i.id DESC`).all(userId);
}

export function getInvoice(db, userId, id) {
  return db.prepare(`${INVOICE_SELECT} WHERE i.user_id = ? AND i.id = ?`).get(userId, id);
}

export function getInvoiceByPublicId(db, publicId) {
  return db.prepare(`${INVOICE_SELECT} WHERE i.public_id = ?`).get(publicId);
}

export function getItems(db, invoiceId) {
  return db.prepare('SELECT * FROM invoice_items WHERE invoice_id = ? ORDER BY id').all(invoiceId);
}

export function dueForReminder(db, today, minDaysBetween, maxReminders) {
  return db.prepare(`${INVOICE_SELECT}
    JOIN users u ON u.id = i.user_id
    WHERE u.plan = 'pro' AND i.status = 'sent' AND i.due_date < ?
      AND i.reminder_count < ?
      AND (i.last_reminder_at IS NULL OR julianday(?) - julianday(i.last_reminder_at) >= ?)`)
    .all(today, maxReminders, today, minDaysBetween);
}
