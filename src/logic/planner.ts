import { Contains, IngredientId, RECIPES, Recipe, RECIPE_BY_ID, Slot, recipeContains } from '../data/recipes';

export const DAYS = 7;
export const SLOTS: Slot[] = ['breakfast', 'lunch', 'dinner'];

export type Avoid = Contains;
/** Keys look like "0-breakfast"; day 0 is the plan's start date. */
export type Meals = Record<string, string>;
export type Plan = { startDate: string; meals: Meals };

export const mealKey = (day: number, slot: Slot) => `${day}-${slot}`;

export function allowedRecipes(slot: Slot, avoid: Avoid[]): Recipe[] {
  return RECIPES.filter((r) => {
    if (!r.slots.includes(slot)) return false;
    const contains = recipeContains(r);
    return !avoid.some((a) => contains.has(a));
  });
}

/**
 * Picks a meal for one slot. Prefers recipes used least this week, and among
 * those leans towards ones sharing ingredients already on the list (less waste).
 */
export function suggest(slot: Slot, avoid: Avoid[], meals: Meals, exclude?: string, random = Math.random): string | undefined {
  const allowed = allowedRecipes(slot, avoid);
  const others = allowed.filter((r) => r.id !== exclude);
  const pool = others.length > 0 ? others : allowed;
  if (pool.length === 0) return undefined;

  const uses = new Map<string, number>();
  const onList = new Set<string>();
  for (const id of Object.values(meals)) {
    uses.set(id, (uses.get(id) ?? 0) + 1);
    Object.keys(RECIPE_BY_ID[id]?.ingredients ?? {}).forEach((i) => onList.add(i));
  }
  const score = (r: Recipe) => {
    const ids = Object.keys(r.ingredients) as IngredientId[];
    const shared = ids.filter((i) => onList.has(i)).length / ids.length;
    return -10 * (uses.get(r.id) ?? 0) + 0.5 * shared + random();
  };
  return pool.map((r) => ({ id: r.id, s: score(r) })).sort((a, b) => b.s - a.s)[0].id;
}

export function createMeals(slots: Slot[], avoid: Avoid[], random = Math.random): Meals {
  const meals: Meals = {};
  for (let day = 0; day < DAYS; day++) {
    for (const slot of slots) {
      const id = suggest(slot, avoid, meals, undefined, random);
      if (id) meals[mealKey(day, slot)] = id;
    }
  }
  return meals;
}

/** Applies changed settings: replaces meals that no longer fit, keeps the rest. */
export function refitMeals(current: Meals, before: Slot[], after: Slot[], avoid: Avoid[], random = Math.random): Meals {
  const meals: Meals = {};
  const toFill: [string, Slot][] = [];
  for (let day = 0; day < DAYS; day++) {
    for (const slot of after) {
      const key = mealKey(day, slot);
      const id = current[key];
      if (id && allowedRecipes(slot, avoid).some((r) => r.id === id)) meals[key] = id;
      // An empty slot that was already enabled was cleared by the user: leave it.
      else if (id || !before.includes(slot)) toFill.push([key, slot]);
    }
  }
  for (const [key, slot] of toFill) {
    const id = suggest(slot, avoid, meals, undefined, random);
    if (id) meals[key] = id;
  }
  return meals;
}

export function toIsoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function planDate(startDate: string, day: number): Date {
  const [y, m, d] = startDate.split('-').map(Number);
  return new Date(y, m - 1, d + day);
}

export function isExpired(plan: Plan, now = new Date()): boolean {
  return toIsoDate(now) >= toIsoDate(planDate(plan.startDate, DAYS));
}
