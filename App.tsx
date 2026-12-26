import { StatusBar } from 'expo-status-bar';
import { useMemo, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { buildGroceryList } from './src/logic/grocery';
import { GroceryScreen } from './src/screens/GroceryScreen';
import { OrderScreen } from './src/screens/OrderScreen';
import { PlanScreen } from './src/screens/PlanScreen';
import { SettingsScreen } from './src/screens/SettingsScreen';
import { useAppState } from './src/store';
import { C } from './src/ui';

const TABS = [
  ['plan', '📅', 'Plan'],
  ['groceries', '🧺', 'Groceries'],
  ['order', '🛵', 'Order'],
  ['settings', '🏠', 'Household'],
] as const;

export default function App() {
  const { state, saveFailed, update } = useAppState();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('plan');
  const meals = state?.plan?.meals;
  const people = state?.people ?? 1;
  const items = useMemo(() => buildGroceryList(meals ?? {}, people), [meals, people]);

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <SafeAreaView style={{ flex: 1, backgroundColor: C.bg }}>
        {saveFailed && <Text style={{ padding: 10, color: C.warn, backgroundColor: C.warnBg }}>Changes can’t be saved right now. Check your free storage.</Text>}
        <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
          {!state ? (
            <ActivityIndicator style={{ flex: 1 }} color={C.green} />
          ) : !state.onboarded || tab === 'settings' ? (
            <SettingsScreen state={state} update={update} />
          ) : tab === 'plan' ? (
            <PlanScreen state={state} update={update} />
          ) : tab === 'groceries' ? (
            <GroceryScreen state={state} update={update} items={items} goOrder={() => setTab('order')} />
          ) : (
            <OrderScreen state={state} update={update} items={items} />
          )}
        </KeyboardAvoidingView>
        {state?.onboarded && (
          <View accessibilityRole="tablist" style={{ flexDirection: 'row', borderTopWidth: 1, borderColor: C.line, backgroundColor: C.card }}>
            {TABS.map(([id, icon, label]) => (
              <Pressable key={id} accessibilityRole="tab" accessibilityState={{ selected: tab === id }} accessibilityLabel={label} onPress={() => setTab(id)} style={{ flex: 1, alignItems: 'center', paddingVertical: 8, opacity: tab === id ? 1 : 0.55 }}>
                <Text style={{ fontSize: 20 }}>{icon}</Text>
                <Text style={{ fontSize: 12, color: tab === id ? C.green : C.ink, fontWeight: tab === id ? '700' : '400' }}>{label}</Text>
              </Pressable>
            ))}
          </View>
        )}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
