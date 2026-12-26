import { Aisle, INGREDIENTS, IngredientId, RECIPE_BY_ID, Unit } from '../data/recipes';
import { Meals } from './planner';

export type GroceryItem = { id: IngredientId; name: string; aisle: Aisle; unit: Unit; quantity: number };
/** Quantity that was ticked off, so an item reopens if the plan later needs more. */
export type Bought = Partial<Record<IngredientId, number>>;

export const AISLES: Aisle[] = ['Vegetables & fruit', 'Meat & fish', 'Dairy & eggs', 'Bakery', 'Pantry', 'Spices & oils'];

export function roundUp(quantity: number, unit: Unit): number {
  const step = unit === 'pcs' || unit === 'cloves' ? 1 : quantity < 50 ? 5 : 50;
  // The epsilon stops float noise (e.g. 3.0000000000000004) buying an extra unit.
  return Math.ceil(quantity / step - 1e-9) * step;
}

export function buildGroceryList(meals: Meals, people: number): GroceryItem[] {
  const totals = new Map<IngredientId, number>();
  for (const recipeId of Object.values(meals)) {
    const recipe = RECIPE_BY_ID[recipeId];
    if (!recipe) continue;
    for (const [id, qty] of Object.entries(recipe.ingredients) as [IngredientId, number][]) {
      totals.set(id, (totals.get(id) ?? 0) + qty * people);
    }
  }
  return [...totals]
    .map(([id, qty]) => {
      const { name, aisle, unit } = INGREDIENTS[id];
      return { id, name, aisle, unit, quantity: roundUp(qty, unit) };
    })
    .sort((a, b) => AISLES.indexOf(a.aisle) - AISLES.indexOf(b.aisle) || a.name.localeCompare(b.name));
}

export const isBought = (item: GroceryItem, bought: Bought) => (bought[item.id] ?? 0) >= item.quantity;

export function formatQuantity(quantity: number, unit: Unit): string {
  if (unit === 'pcs') return `${Number(quantity.toFixed(2))}`;
  if (unit === 'cloves') return `${Number(quantity.toFixed(2))} ${quantity === 1 ? 'clove' : 'cloves'}`;
  if (quantity >= 1000) return `${Number((quantity / 1000).toFixed(2))} ${unit === 'g' ? 'kg' : 'L'}`;
  return `${Number(quantity.toFixed(1))} ${unit}`;
}

export function listAsText(items: GroceryItem[], extras: string[]): string {
  return [...items.map((i) => `• ${i.name} – ${formatQuantity(i.quantity, i.unit)}`), ...extras.map((e) => `• ${e}`)].join('\n');
}
