import { ScrollView, Text, View } from 'react-native';
import { Slot } from '../data/recipes';
import { CURRENCIES } from '../logic/orders';
import { Avoid, createMeals, refitMeals, SLOTS, toIsoDate } from '../logic/planner';
import { AppState, Update } from '../store';
import { Button, C, Card, Chip, u } from '../ui';

const AVOID: [Avoid, string][] = [
  ['meat', 'Meat & poultry'],
  ['fish', 'Fish'],
  ['gluten', 'Gluten'],
  ['dairy', 'Dairy'],
  ['egg', 'Eggs'],
  ['nuts', 'Nuts'],
  ['sesame', 'Sesame'],
];

export function SettingsScreen({ state, update }: { state: AppState; update: Update }) {
  const change = (slots: Slot[], avoid: Avoid[]) =>
    update((s) => ({ slots, avoid, plan: s.plan && { ...s.plan, meals: refitMeals(s.plan.meals, s.slots, slots, avoid) } }));
  const flip = <T,>(list: T[], x: T) => (list.includes(x) ? list.filter((y) => y !== x) : [...list, x]);
  const setPeople = (d: number) => update((s) => ({ people: Math.min(12, Math.max(1, s.people + d)) }));

  return (
    <ScrollView contentContainerStyle={u.page}>
      <Text style={u.h1}>{state.onboarded ? 'Household' : 'Welcome to Sufra Week'}</Text>
      {!state.onboarded && <Text style={u.body}>A week of meals and one grocery list, ready to order. Tell us about your home.</Text>}
      <Text style={u.h2}>People</Text>
      <View style={[u.row, { gap: 16 }]}>
        <Button kind="plain" title="−" onPress={() => setPeople(-1)} disabled={state.people === 1} />
        <Text style={u.h1}>{state.people}</Text>
        <Button kind="plain" title="+" onPress={() => setPeople(1)} disabled={state.people === 12} />
      </View>
      <Text style={u.h2}>Meals to plan</Text>
      <View style={u.wrap}>
        {SLOTS.map((s) => (
          <Chip key={s} multi label={s[0].toUpperCase() + s.slice(1)} on={state.slots.includes(s)}
            onPress={() => { const next = flip(state.slots, s); if (next.length) change(SLOTS.filter((x) => next.includes(x)), state.avoid); }} />
        ))}
      </View>
      <Text style={u.h2}>Avoid</Text>
      <View style={u.wrap}>
        {AVOID.map(([id, label]) => <Chip key={id} multi label={label} on={state.avoid.includes(id)} onPress={() => change(state.slots, flip(state.avoid, id))} />)}
      </View>
      <Card style={{ backgroundColor: C.warnBg }}>
        <Text style={{ color: C.warn, lineHeight: 20 }}>Allergies: this filters recipes by typical ingredients only. Brands and traces vary, so always check labels.</Text>
      </Card>
      <Text style={u.h2}>Currency</Text>
      <View style={u.wrap}>
        {CURRENCIES.map((c) => <Chip key={c} label={c} on={c === state.currency} onPress={() => update(() => ({ currency: c }))} />)}
      </View>
      {!state.onboarded ? (
        <Button title="Plan my week" onPress={() => update((s) => ({ onboarded: true, plan: { startDate: toIsoDate(new Date()), meals: createMeals(s.slots, s.avoid) } }))} />
      ) : (
        <Text style={u.soft}>Everything is stored only on this device. Sufra Week is independent and isn’t affiliated with Talabat or InstaShop.</Text>
      )}
    </ScrollView>
  );
}
