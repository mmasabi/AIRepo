import { useState } from 'react';
import { Modal, Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { INGREDIENTS, IngredientId, RECIPE_BY_ID, Slot } from '../data/recipes';
import { formatQuantity } from '../logic/grocery';
import { allowedRecipes, createMeals, DAYS, isExpired, mealKey, planDate, SLOTS, suggest, toIsoDate } from '../logic/planner';
import { AppState, Update } from '../store';
import { Button, C, Card, u } from '../ui';

type Open = { key: string; slot: Slot; choosing: boolean };

export function PlanScreen({ state, update }: { state: AppState; update: Update }) {
  const [open, setOpen] = useState<Open | null>(null);
  const [confirming, setConfirming] = useState(false);
  const { plan, avoid, people } = state;

  const newWeek = () => {
    setConfirming(false);
    update((s) => ({ plan: { startDate: toIsoDate(new Date()), meals: createMeals(s.slots, s.avoid) }, bought: {} }));
  };
  const setMeal = (key: string, id: string | undefined) =>
    update((s) => {
      if (!s.plan) return {};
      const meals = { ...s.plan.meals };
      if (id) meals[key] = id;
      else delete meals[key];
      return { plan: { ...s.plan, meals } };
    });

  if (!plan) {
    return (
      <ScrollView contentContainerStyle={u.page}>
        <Text style={u.h1}>This week</Text>
        <Text style={u.body}>No plan yet. We’ll suggest a week of meals that fits your household.</Text>
        <Button title="Plan my week" onPress={newWeek} />
      </ScrollView>
    );
  }

  const expired = isExpired(plan);
  const recipe = open ? RECIPE_BY_ID[plan.meals[open.key]] : undefined;
  const choosing = !!open && (open.choosing || !recipe);
  const slots = SLOTS.filter((s) => state.slots.includes(s));

  return (
    <>
      <ScrollView contentContainerStyle={u.page}>
        <Text style={u.h1}>This week</Text>
        <Text style={u.soft}>Meals for {people} {people === 1 ? 'person' : 'people'}. Tap a meal for the recipe, or ↻ for another idea.</Text>
        {expired && (
          <Card style={{ backgroundColor: C.warnBg }}>
            <Text style={[u.body, { color: C.warn }]}>This plan has ended.</Text>
            <Button title="Plan a new week" onPress={newWeek} />
          </Card>
        )}
        {Array.from({ length: DAYS }, (_, day) => (
          <Card key={day}>
            <Text style={u.h2}>{planDate(plan.startDate, day).toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'short' })}</Text>
            {slots.map((slot) => {
              const key = mealKey(day, slot);
              const meal = RECIPE_BY_ID[plan.meals[key]];
              return (
                <View key={slot} style={u.row}>
                  <Pressable accessibilityRole="button" style={[u.row, { flex: 1 }]} onPress={() => setOpen({ key, slot, choosing: false })}>
                    <Text style={{ fontSize: 26 }}>{meal?.emoji ?? '＋'}</Text>
                    <View style={{ flex: 1 }}>
                      <Text style={u.soft}>{slot[0].toUpperCase() + slot.slice(1)}{meal ? ` · ${meal.minutes} min` : ''}</Text>
                      <Text style={u.body}>{meal?.name ?? 'Add a meal'}</Text>
                    </View>
                  </Pressable>
                  {meal && (
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel={`Suggest another ${slot}`}
                      onPress={() => setMeal(key, suggest(slot, avoid, plan.meals, meal.id))}
                      style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}
                    >
                      <Text style={{ fontSize: 24, color: C.green }}>↻</Text>
                    </Pressable>
                  )}
                </View>
              );
            })}
          </Card>
        ))}
        {!expired && !confirming && <Button kind="plain" title="Start a new week" onPress={() => setConfirming(true)} />}
        {!expired && confirming && (
          <Card>
            <Text style={u.body}>Replace this plan and reset the grocery ticks?</Text>
            <Button title="Yes, plan a new week" onPress={newWeek} />
            <Button kind="plain" title="Keep this plan" onPress={() => setConfirming(false)} />
          </Card>
        )}
      </ScrollView>

      <Modal visible={!!open} animationType="slide" onRequestClose={() => setOpen(null)}>
        <SafeAreaProvider>
          <SafeAreaView style={{ flex: 1, backgroundColor: C.bg }}>
            {open && (
              <ScrollView contentContainerStyle={u.page}>
                <View style={{ alignSelf: 'flex-start' }}>
                  <Button kind="plain" title="Close" onPress={() => setOpen(null)} />
                </View>
                {!choosing && recipe ? (
                  <>
                    <Text style={{ fontSize: 56 }}>{recipe.emoji}</Text>
                    <Text style={u.h1}>{recipe.name}</Text>
                    <Text style={u.soft}>{recipe.minutes} minutes · for {people}</Text>
                    <Card>
                      <Text style={u.h2}>Ingredients</Text>
                      {(Object.entries(recipe.ingredients) as [IngredientId, number][]).map(([id, q]) => (
                        <View key={id} style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
                          <Text style={u.body}>{INGREDIENTS[id].name}</Text>
                          <Text style={u.soft}>{formatQuantity(q * people, INGREDIENTS[id].unit)}</Text>
                        </View>
                      ))}
                    </Card>
                    <Card>
                      <Text style={u.h2}>Method</Text>
                      {recipe.steps.map((s, i) => <Text key={i} style={u.body}>{i + 1}. {s}</Text>)}
                    </Card>
                    <Button title="Choose a different meal" onPress={() => setOpen({ ...open, choosing: true })} />
                    <Button kind="plain" title="Remove from plan" onPress={() => { setMeal(open.key, undefined); setOpen(null); }} />
                  </>
                ) : (
                  <>
                    <Text style={u.h1}>Choose {open.slot}</Text>
                    {allowedRecipes(open.slot, avoid).map((r) => (
                      <Pressable key={r.id} accessibilityRole="button" onPress={() => { setMeal(open.key, r.id); setOpen(null); }}>
                        <Card style={{ flexDirection: 'row', alignItems: 'center' }}>
                          <Text style={{ fontSize: 26 }}>{r.emoji}</Text>
                          <Text style={[u.body, { flex: 1 }]}>{r.name}</Text>
                          <Text style={u.soft}>{r.minutes} min</Text>
                        </Card>
                      </Pressable>
                    ))}
                  </>
                )}
              </ScrollView>
            )}
          </SafeAreaView>
        </SafeAreaProvider>
      </Modal>
    </>
  );
}
