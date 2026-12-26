import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useRef, useState } from 'react';
import { Slot } from './data/recipes';
import { Bought } from './logic/grocery';
import { Currency, Order, ShopId } from './logic/orders';
import { Avoid, Plan } from './logic/planner';

export type AppState = {
  onboarded: boolean;
  people: number;
  slots: Slot[];
  avoid: Avoid[];
  currency: Currency;
  shop: ShopId;
  plan: Plan | null;
  bought: Bought;
  extras: { id: string; name: string; bought: boolean }[];
  orders: Order[];
};

export type Update = (change: (s: AppState) => Partial<AppState>) => void;

export const INITIAL: AppState = {
  onboarded: false,
  people: 4,
  slots: ['breakfast', 'lunch', 'dinner'],
  avoid: [],
  currency: 'AED',
  shop: 'talabat',
  plan: null,
  bought: {},
  extras: [],
  orders: [],
};

const KEY = 'sufra-week/v1';

/** State saved on the device. `state` is null until it has loaded. */
export function useAppState(): { state: AppState | null; saveFailed: boolean; update: Update } {
  const [state, setState] = useState<AppState | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);
  const queue = useRef(Promise.resolve());

  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => setState(raw ? { ...INITIAL, ...JSON.parse(raw) } : INITIAL))
      .catch(() => {
        setState(INITIAL);
        setSaveFailed(true);
      });
  }, []);

  useEffect(() => {
    if (!state) return;
    // Queue the writes so an older one can't land after a newer one.
    queue.current = queue.current
      .then(() => AsyncStorage.setItem(KEY, JSON.stringify(state)))
      .then(() => setSaveFailed(false), () => setSaveFailed(true));
  }, [state]);

  const update: Update = (change) => setState((s) => (s ? { ...s, ...change(s) } : s));
  return { state, saveFailed, update };
}
