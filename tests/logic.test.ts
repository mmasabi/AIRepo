import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Contains, INGREDIENTS, RECIPES, recipeContains, RECIPE_BY_ID } from '../src/data/recipes';
import { buildGroceryList, formatQuantity, isBought, listAsText, roundUp } from '../src/logic/grocery';
import { formatMoney, monthTotal, parseAmount } from '../src/logic/orders';
import { allowedRecipes, createMeals, isExpired, planDate, refitMeals, SLOTS, suggest, toIsoDate } from '../src/logic/planner';

const ALL: Contains[] = ['meat', 'fish', 'gluten', 'dairy', 'egg', 'nuts', 'sesame'];

test('recipes are well formed', () => {
  assert.equal(new Set(RECIPES.map((r) => r.id)).size, RECIPES.length);
  for (const r of RECIPES) {
    assert.ok(r.steps.length > 0 && r.slots.length > 0, r.id);
    for (const [id, q] of Object.entries(r.ingredients)) assert.ok(id in INGREDIENTS && q > 0, `${r.id}:${id}`);
  }
  const used = new Set(RECIPES.flatMap((r) => Object.keys(r.ingredients)));
  assert.deepEqual(Object.keys(INGREDIENTS).filter((i) => !used.has(i)), []);
});

test('every combination of restrictions yields a full, compliant week', () => {
  for (let mask = 0; mask < 1 << ALL.length; mask++) {
    const avoid = ALL.filter((_, i) => mask & (1 << i));
    const meals = createMeals(SLOTS, avoid);
    assert.equal(Object.keys(meals).length, 21, avoid.join());
    for (const id of Object.values(meals)) {
      const c = recipeContains(RECIPE_BY_ID[id]!);
      assert.ok(!avoid.some((a) => c.has(a)), `${id} with ${avoid.join()}`);
    }
  }
});

test('an unrestricted week never repeats lunch or dinner', () => {
  for (let i = 0; i < 50; i++) {
    const ids = Object.values(createMeals(['lunch', 'dinner'], []));
    assert.equal(new Set(ids).size, 14);
  }
});

test('swap always returns a different meal when one exists', () => {
  for (let i = 0; i < 100; i++) assert.notEqual(suggest('dinner', [], { '0-dinner': 'kofta' }, 'kofta'), 'kofta');
});

test('changing settings keeps valid meals, replaces invalid ones, respects cleared ones', () => {
  const current = { '0-lunch': 'mujaddara', '1-lunch': 'kofta' };
  const next = refitMeals(current, ['lunch'], ['lunch', 'dinner'], ['meat']);
  assert.equal(next['0-lunch'], 'mujaddara');
  assert.ok(allowedRecipes('lunch', ['meat']).some((r) => r.id === next['1-lunch']));
  assert.equal(next['2-lunch'], undefined);
  assert.ok(next['6-dinner']);
  assert.deepEqual(Object.keys(refitMeals(next, ['lunch', 'dinner'], ['lunch'], [])).filter((k) => k.endsWith('dinner')), []);
});

test('grocery list merges ingredients and scales by people', () => {
  const list = buildGroceryList({ a: 'mujaddara', b: 'machboos' }, 4);
  assert.equal(list.find((i) => i.id === 'rice')!.quantity, 600); // (60 + 90) * 4
  assert.equal(list.find((i) => i.id === 'onion')!.quantity, 6);
  assert.equal(list.filter((i) => i.id === 'onion').length, 1);
});

test('rounding and formatting', () => {
  assert.equal(roundUp(3.0000000000000004, 'pcs'), 3);
  assert.equal(roundUp(2.5, 'pcs'), 3);
  assert.equal(roundUp(12, 'g'), 15);
  assert.equal(roundUp(210, 'g'), 250);
  assert.equal(formatQuantity(1250, 'g'), '1.25 kg');
  assert.equal(formatQuantity(1000, 'ml'), '1 L');
  assert.equal(formatQuantity(roundUp(11.5, 'cloves'), 'cloves'), '12 cloves');
});

test('a bought item reopens when more is needed', () => {
  const rice = (people: number) => buildGroceryList({ a: 'mujaddara' }, people).find((i) => i.id === 'rice')!;
  const bought = { rice: rice(2).quantity };
  assert.ok(isBought(rice(2), bought));
  assert.ok(!isBought(rice(6), bought));
});

test('list text', () => {
  const list = buildGroceryList({ a: 'mujaddara' }, 1).filter((i) => i.id === 'rice');
  assert.equal(listAsText(list, ['Water']), '• Basmati rice – 100 g\n• Water');
});

test('amount parsing', () => {
  assert.equal(parseAmount('120.50'), 120.5);
  assert.equal(parseAmount('120,50'), 120.5);
  assert.equal(parseAmount('1,200.50'), 1200.5);
  assert.equal(parseAmount('1,200'), 1200);
  assert.equal(parseAmount('١٢٠٫٥'), 120.5);
  assert.equal(formatMoney(parseAmount('4.125')!, 'KWD'), 'KWD 4.125');
  assert.equal(formatMoney(12, 'AED'), 'AED 12.00');
  for (const bad of ['', '0', '-5', 'abc', '1.2.3']) assert.equal(parseAmount(bad), null, bad);
});

test('month totals and dates', () => {
  const o = (date: string, amount: number) => ({ id: date, shop: 'talabat' as const, date, amount, itemCount: 1 });
  assert.equal(monthTotal([o('2026-12-01', 10), o('2026-12-30', 5), o('2027-01-01', 99)], '2026-12'), 15);
  assert.equal(toIsoDate(planDate('2026-12-28', 6)), '2027-01-03');
  const plan = { startDate: '2026-12-28', meals: {} };
  assert.equal(isExpired(plan, new Date(2027, 0, 3, 23, 59)), false);
  assert.equal(isExpired(plan, new Date(2027, 0, 4)), true);
});
