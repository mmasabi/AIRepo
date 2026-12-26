export type Slot = 'breakfast' | 'lunch' | 'dinner';
export type Contains = 'meat' | 'fish' | 'gluten' | 'dairy' | 'egg' | 'nuts' | 'sesame';
export type Unit = 'g' | 'ml' | 'pcs' | 'cloves';
export type Aisle =
  | 'Vegetables & fruit'
  | 'Meat & fish'
  | 'Dairy & eggs'
  | 'Bakery'
  | 'Pantry'
  | 'Spices & oils';

export type Ingredient = {
  name: string;
  unit: Unit;
  aisle: Aisle;
  contains: Contains[];
};

const V = 'Vegetables & fruit';
const M = 'Meat & fish';
const D = 'Dairy & eggs';
const B = 'Bakery';
const P = 'Pantry';
const S = 'Spices & oils';

const item = (name: string, unit: Unit, aisle: Aisle, ...contains: Contains[]): Ingredient => ({
  name,
  unit,
  aisle,
  contains,
});

export const INGREDIENTS = {
  onion: item('Onions', 'pcs', V),
  garlic: item('Garlic', 'cloves', V),
  tomato: item('Tomatoes', 'pcs', V),
  cucumber: item('Cucumbers', 'pcs', V),
  potato: item('Potatoes', 'g', V),
  carrot: item('Carrots', 'pcs', V),
  pepper: item('Bell peppers', 'pcs', V),
  eggplant: item('Eggplants', 'pcs', V),
  zucchini: item('Zucchini', 'pcs', V),
  spinach: item('Fresh spinach', 'g', V),
  okra: item('Okra', 'g', V),
  lemon: item('Lemons', 'pcs', V),
  parsley: item('Fresh parsley', 'g', V),
  coriander: item('Fresh coriander', 'g', V),
  ginger: item('Fresh ginger', 'g', V),
  banana: item('Bananas', 'pcs', V),
  mushroom: item('Mushrooms', 'g', V),
  dates: item('Dates', 'g', P),
  chicken: item('Chicken breast', 'g', M, 'meat'),
  chickenThigh: item('Chicken thighs', 'g', M, 'meat'),
  beefMince: item('Beef mince', 'g', M, 'meat'),
  lamb: item('Lamb cubes', 'g', M, 'meat'),
  fish: item('White fish fillets', 'g', M, 'fish'),
  salmon: item('Salmon fillets', 'g', M, 'fish'),
  tuna: item('Canned tuna', 'g', P, 'fish'),
  egg: item('Eggs', 'pcs', D, 'egg'),
  milk: item('Milk', 'ml', D, 'dairy'),
  yogurt: item('Plain yogurt', 'g', D, 'dairy'),
  labneh: item('Labneh', 'g', D, 'dairy'),
  feta: item('Feta cheese', 'g', D, 'dairy'),
  halloumi: item('Halloumi', 'g', D, 'dairy'),
  mozzarella: item('Mozzarella', 'g', D, 'dairy'),
  butter: item('Butter', 'g', D, 'dairy'),
  pita: item('Arabic bread', 'pcs', B, 'gluten'),
  rice: item('Basmati rice', 'g', P),
  pasta: item('Pasta', 'g', P, 'gluten', 'egg'),
  bulgur: item('Bulgur wheat', 'g', P, 'gluten'),
  oats: item('Rolled oats', 'g', P, 'gluten'),
  flour: item('Flour', 'g', P, 'gluten'),
  redLentils: item('Red lentils', 'g', P),
  brownLentils: item('Brown lentils', 'g', P),
  chickpeas: item('Canned chickpeas', 'g', P),
  fava: item('Canned fava beans', 'g', P),
  choppedTomato: item('Canned chopped tomatoes', 'g', P),
  tomatoPaste: item('Tomato paste', 'g', P),
  coconutMilk: item('Coconut milk', 'ml', P),
  tahini: item('Tahini', 'g', P, 'sesame'),
  almonds: item('Almonds', 'g', P, 'nuts'),
  honey: item('Honey', 'g', P),
  soy: item('Soy sauce', 'ml', P, 'gluten'),
  oliveOil: item('Olive oil', 'ml', S),
  cumin: item('Ground cumin', 'g', S),
  paprika: item('Paprika', 'g', S),
  baharat: item('Baharat (7 spices)', 'g', S),
  curry: item('Curry powder', 'g', S),
  cinnamon: item('Cinnamon', 'g', S),
} as const satisfies Record<string, Ingredient>;

export type IngredientId = keyof typeof INGREDIENTS;

export type Recipe = {
  id: string;
  name: string;
  emoji: string;
  minutes: number;
  slots: Slot[];
  /** Quantities for one person. */
  ingredients: Partial<Record<IngredientId, number>>;
  steps: string[];
};

const MAIN: Slot[] = ['lunch', 'dinner'];

export const RECIPES: Recipe[] = [
  {
    id: 'shakshuka', name: 'Shakshuka', emoji: '🍳', minutes: 25, slots: ['breakfast', 'dinner'],
    ingredients: { egg: 2, choppedTomato: 200, onion: 0.5, pepper: 0.5, garlic: 1, cumin: 1, paprika: 1, oliveOil: 10 },
    steps: ['Soften the sliced onion and pepper in olive oil.', 'Add garlic and spices for one minute, then the tomatoes. Simmer 10 minutes.', 'Make wells, crack in the eggs, cover and cook until the whites are fully set.'],
  },
  {
    id: 'foul', name: 'Foul medames', emoji: '🫘', minutes: 15, slots: ['breakfast'],
    ingredients: { fava: 200, tomato: 0.5, garlic: 1, lemon: 0.5, cumin: 1, oliveOil: 10, parsley: 5 },
    steps: ['Warm the beans with a splash of water and mash lightly.', 'Stir in garlic, lemon juice and cumin.', 'Top with tomato, parsley and olive oil.'],
  },
  {
    id: 'labneh-plate', name: 'Labneh breakfast plate', emoji: '🥒', minutes: 10, slots: ['breakfast'],
    ingredients: { labneh: 80, cucumber: 1, tomato: 1, pita: 1, oliveOil: 10 },
    steps: ['Spread the labneh and drizzle with olive oil.', 'Slice the cucumber and tomato.', 'Serve with warm bread.'],
  },
  {
    id: 'date-oats', name: 'Date & banana oatmeal', emoji: '🥣', minutes: 10, slots: ['breakfast'],
    ingredients: { oats: 50, milk: 250, banana: 0.5, dates: 25, cinnamon: 1 },
    steps: ['Simmer oats in milk with cinnamon for 5 minutes.', 'Stir in chopped dates.', 'Top with sliced banana.'],
  },
  {
    id: 'pancakes', name: 'Banana pancakes', emoji: '🥞', minutes: 20, slots: ['breakfast'],
    ingredients: { flour: 60, milk: 80, egg: 0.5, banana: 0.5, butter: 8, honey: 15 },
    steps: ['Mash the banana and whisk with egg, milk and flour.', 'Fry spoonfuls in butter, about 2 minutes per side.', 'Serve with honey.'],
  },
  {
    id: 'halloumi-wrap', name: 'Halloumi wrap', emoji: '🌯', minutes: 15, slots: ['breakfast', 'dinner'],
    ingredients: { halloumi: 80, pita: 1, tomato: 0.5, cucumber: 0.5, oliveOil: 5 },
    steps: ['Fry halloumi slices until golden.', 'Slice the vegetables.', 'Roll everything in warm bread.'],
  },
  {
    id: 'fruit-bowl', name: 'Banana, date & almond bowl', emoji: '🍌', minutes: 5, slots: ['breakfast'],
    ingredients: { banana: 1.5, dates: 40, almonds: 20, honey: 10, cinnamon: 1 },
    steps: ['Slice the bananas and chop the dates.', 'Top with almonds, honey and cinnamon.'],
  },
  {
    id: 'potato-hash', name: 'Pepper & potato hash', emoji: '🥔', minutes: 30, slots: ['breakfast'],
    ingredients: { potato: 250, pepper: 0.5, onion: 0.5, paprika: 1, oliveOil: 15, parsley: 5 },
    steps: ['Dice the potatoes small and fry in olive oil for 15 minutes.', 'Add onion, pepper and paprika. Cook until crisp and tender.', 'Finish with parsley.'],
  },
  {
    id: 'machboos', name: 'Chicken machboos', emoji: '🍗', minutes: 60, slots: MAIN,
    ingredients: { chickenThigh: 220, rice: 90, onion: 0.5, tomato: 0.5, garlic: 1, baharat: 3, tomatoPaste: 10, oliveOil: 10 },
    steps: ['Brown the chicken with onion, then add garlic, baharat, tomato and paste.', 'Cover with water and simmer 25 minutes.', 'Add rinsed rice, cover and cook gently for 20 minutes until the chicken is cooked through.'],
  },
  {
    id: 'mujaddara', name: 'Mujaddara', emoji: '🍚', minutes: 45, slots: MAIN,
    ingredients: { brownLentils: 60, rice: 60, onion: 1, cumin: 1, oliveOil: 20 },
    steps: ['Fry sliced onions slowly until deep brown.', 'Boil the lentils for 15 minutes.', 'Add rice, cumin and water. Cover for 18 minutes, then top with the onions.'],
  },
  {
    id: 'lentil-soup', name: 'Red lentil soup', emoji: '🍲', minutes: 35, slots: MAIN,
    ingredients: { redLentils: 80, onion: 0.5, carrot: 0.5, garlic: 1, cumin: 1, lemon: 0.5, oliveOil: 10 },
    steps: ['Soften onion, carrot and garlic in oil.', 'Add lentils, cumin and water. Simmer 25 minutes.', 'Blend until smooth and serve with lemon.'],
  },
  {
    id: 'kofta', name: 'Beef kofta with tahini', emoji: '🍢', minutes: 35, slots: MAIN,
    ingredients: { beefMince: 160, onion: 0.5, parsley: 10, baharat: 2, tahini: 25, lemon: 0.5, pita: 1, tomato: 0.5 },
    steps: ['Mix mince with grated onion, parsley and baharat. Shape into fingers.', 'Grill until fully cooked through.', 'Whisk tahini with lemon and water. Serve with bread and tomato.'],
  },
  {
    id: 'shish-tawook', name: 'Shish tawook & rice', emoji: '🍢', minutes: 40, slots: MAIN,
    ingredients: { chicken: 180, yogurt: 40, garlic: 2, lemon: 0.5, paprika: 1, tomatoPaste: 5, rice: 80, pepper: 0.5 },
    steps: ['Marinate cubed chicken in yogurt, garlic, lemon, paprika and paste.', 'Cook the rice.', 'Skewer the chicken with pepper and grill until cooked through.'],
  },
  {
    id: 'bamia', name: 'Bamia with lamb', emoji: '🍛', minutes: 75, slots: MAIN,
    ingredients: { lamb: 150, okra: 150, choppedTomato: 150, onion: 0.5, garlic: 2, coriander: 5, rice: 80, oliveOil: 10 },
    steps: ['Brown the lamb with onion, cover with water and simmer 45 minutes.', 'Add tomatoes, garlic and okra. Simmer 20 minutes.', 'Finish with coriander and serve with rice.'],
  },
  {
    id: 'sayadieh', name: 'Sayadieh fish & rice', emoji: '🐟', minutes: 50, slots: MAIN,
    ingredients: { fish: 170, rice: 90, onion: 1, cumin: 2, lemon: 0.5, oliveOil: 20 },
    steps: ['Fry sliced onions until dark brown.', 'Add cumin, rice and water. Cook 18 minutes.', 'Pan-fry the fish until it flakes easily. Serve over the rice with lemon.'],
  },
  {
    id: 'salmon', name: 'Baked salmon & potatoes', emoji: '🐟', minutes: 40, slots: MAIN,
    ingredients: { salmon: 160, potato: 250, lemon: 0.5, garlic: 1, oliveOil: 15, parsley: 5 },
    steps: ['Roast cubed potatoes in oil at 200°C for 25 minutes.', 'Add salmon with garlic and lemon.', 'Bake 12 minutes until it flakes, then add parsley.'],
  },
  {
    id: 'koshari', name: 'Koshari', emoji: '🍝', minutes: 50, slots: MAIN,
    ingredients: { rice: 40, pasta: 40, brownLentils: 40, chickpeas: 60, choppedTomato: 120, onion: 1, garlic: 2, cumin: 1, oliveOil: 20 },
    steps: ['Cook rice with lentils, and boil the pasta separately.', 'Simmer tomatoes with garlic and cumin.', 'Fry onions until crisp. Layer everything and top with chickpeas.'],
  },
  {
    id: 'chicken-curry', name: 'Coconut chicken curry', emoji: '🍛', minutes: 35, slots: MAIN,
    ingredients: { chicken: 160, coconutMilk: 120, onion: 0.5, garlic: 1, ginger: 5, curry: 4, rice: 80, oliveOil: 10 },
    steps: ['Soften onion, garlic and ginger, then add curry powder.', 'Add cubed chicken and coconut milk.', 'Simmer 20 minutes until cooked through. Serve with rice.'],
  },
  {
    id: 'chickpea-curry', name: 'Chickpea & spinach curry', emoji: '🥬', minutes: 30, slots: MAIN,
    ingredients: { chickpeas: 150, spinach: 80, coconutMilk: 100, choppedTomato: 100, onion: 0.5, garlic: 1, curry: 4, rice: 80, oliveOil: 10 },
    steps: ['Soften onion and garlic, then add curry powder.', 'Add tomatoes, chickpeas and coconut milk. Simmer 15 minutes.', 'Wilt in the spinach and serve with rice.'],
  },
  {
    id: 'bolognese', name: 'Pasta bolognese', emoji: '🍝', minutes: 45, slots: MAIN,
    ingredients: { beefMince: 120, pasta: 90, choppedTomato: 150, onion: 0.5, carrot: 0.5, garlic: 1, oliveOil: 10 },
    steps: ['Brown the mince with onion, carrot and garlic.', 'Add tomatoes and simmer 25 minutes.', 'Toss with cooked pasta.'],
  },
  {
    id: 'moussaka', name: 'Lebanese moussaka', emoji: '🍆', minutes: 50, slots: MAIN,
    ingredients: { eggplant: 1, chickpeas: 100, choppedTomato: 150, onion: 0.5, garlic: 2, oliveOil: 20 },
    steps: ['Roast cubed eggplant with oil at 210°C for 25 minutes.', 'Soften onion and garlic, then add tomatoes and chickpeas.', 'Fold in the eggplant and simmer 10 minutes.'],
  },
  {
    id: 'stir-fry', name: 'Chicken stir-fry', emoji: '🥘', minutes: 25, slots: MAIN,
    ingredients: { chicken: 160, pepper: 0.5, carrot: 0.5, garlic: 1, ginger: 5, soy: 20, honey: 5, rice: 80, oliveOil: 10 },
    steps: ['Cook the rice.', 'Fry sliced chicken over high heat until cooked through.', 'Add vegetables, garlic and ginger, then soy and honey.'],
  },
  {
    id: 'mushroom-pasta', name: 'Creamy mushroom pasta', emoji: '🍄', minutes: 25, slots: MAIN,
    ingredients: { pasta: 90, mushroom: 120, milk: 80, butter: 10, flour: 5, garlic: 1, mozzarella: 30 },
    steps: ['Fry mushrooms and garlic in butter.', 'Stir in flour, then milk, until thick.', 'Melt in the cheese and toss with cooked pasta.'],
  },
  {
    id: 'tabbouleh-feta', name: 'Tabbouleh with feta', emoji: '🥗', minutes: 25, slots: MAIN,
    ingredients: { bulgur: 50, parsley: 40, tomato: 1, cucumber: 0.5, lemon: 1, feta: 60, oliveOil: 15 },
    steps: ['Soak the bulgur in hot water for 15 minutes and drain.', 'Finely chop parsley, tomato and cucumber.', 'Toss with lemon and oil, then top with feta.'],
  },
  {
    id: 'tuna-salad', name: 'Tuna & chickpea salad', emoji: '🥗', minutes: 15, slots: MAIN,
    ingredients: { tuna: 100, chickpeas: 100, tomato: 1, cucumber: 0.5, onion: 0.25, lemon: 0.5, oliveOil: 10 },
    steps: ['Drain the tuna and chickpeas.', 'Chop the vegetables.', 'Toss with lemon and olive oil.'],
  },
  {
    id: 'stuffed-peppers', name: 'Rice-stuffed peppers', emoji: '🫑', minutes: 60, slots: MAIN,
    ingredients: { pepper: 2, rice: 60, choppedTomato: 120, onion: 0.5, parsley: 10, baharat: 2, oliveOil: 10 },
    steps: ['Half-cook the rice, then mix with onion, parsley, baharat and half the tomatoes.', 'Fill the peppers and stand them in the remaining tomatoes.', 'Cover and bake at 190°C for 40 minutes.'],
  },
  {
    id: 'zucchini-lentils', name: 'Zucchini & lentil stew', emoji: '🥒', minutes: 40, slots: MAIN,
    ingredients: { zucchini: 1, brownLentils: 70, choppedTomato: 120, onion: 0.5, garlic: 1, cumin: 1, oliveOil: 10 },
    steps: ['Soften onion and garlic with cumin.', 'Add lentils, tomatoes and water. Simmer 20 minutes.', 'Add sliced zucchini and cook 10 more minutes.'],
  },
];

export const RECIPE_BY_ID: Record<string, Recipe | undefined> = Object.fromEntries(
  RECIPES.map((r) => [r.id, r]),
);

export function recipeContains(recipe: Recipe): Set<Contains> {
  const found = new Set<Contains>();
  for (const id of Object.keys(recipe.ingredients) as IngredientId[]) {
    for (const c of INGREDIENTS[id].contains) found.add(c);
  }
  return found;
}
