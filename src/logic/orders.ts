export type ShopId = 'talabat' | 'instashop';
export type Shop = { id: ShopId; name: string; url: string };
export type Order = { id: string; shop: ShopId; date: string; amount: number; itemCount: number };

/**
 * Neither shop offers a public cart or checkout API, so the app opens the
 * shop and the user completes the purchase there. If a partnership is signed,
 * its partner or referral link replaces `url` here.
 */
export const SHOPS: Shop[] = [
  { id: 'talabat', name: 'Talabat', url: 'https://www.talabat.com/uae/groceries' },
  { id: 'instashop', name: 'InstaShop', url: 'https://instashop.com' },
];

/** Accepts "120", "120.50", "120,50" and "1,200.50". Returns null when it isn't a positive amount. */
export function parseAmount(text: string): number | null {
  const digits = text
    .trim()
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/٫/g, '.');
  const normal = /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(digits) ? digits.replace(/,/g, '') : digits.replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(normal)) return null;
  const value = Math.round(Number(normal) * 1000) / 1000;
  return value > 0 && Number.isFinite(value) ? value : null;
}

/** `month` is "YYYY-MM". */
export function monthTotal(orders: Order[], month: string): number {
  return orders.filter((o) => o.date.startsWith(month)).reduce((sum, o) => sum + o.amount, 0);
}

/** The app launches in the UAE, so it always uses AED for now. Other countries need a picker in settings. */
export type Currency = 'AED' | 'EGP' | 'SAR' | 'KWD' | 'QAR' | 'BHD' | 'OMR';

export function formatMoney(amount: number, currency: Currency): string {
  const decimals = currency === 'KWD' || currency === 'BHD' || currency === 'OMR' ? 3 : 2;
  return `${currency} ${amount.toFixed(decimals)}`;
}
