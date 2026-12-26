import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { Linking, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { formatQuantity, GroceryItem, isBought, listAsText } from '../logic/grocery';
import { formatMoney, monthTotal, parseAmount, SHOPS } from '../logic/orders';
import { toIsoDate } from '../logic/planner';
import { AppState, Update } from '../store';
import { Button, C, Card, Chip, u } from '../ui';

export function OrderScreen({ state, update, items }: { state: AppState; update: Update; items: GroceryItem[] }) {
  const [copied, setCopied] = useState<string | null>(null);
  const [amount, setAmount] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  const shop = SHOPS.find((s) => s.id === state.shop) ?? SHOPS[0];
  const left = items.filter((i) => !isBought(i, state.bought));
  const extras = state.extras.filter((e) => !e.bought);
  const count = left.length + extras.length;
  const today = toIsoDate(new Date());
  const parsed = parseAmount(amount);

  const copy = async (text: string, mark: string) => {
    try {
      await Clipboard.setStringAsync(text);
      setCopied(mark);
      setMessage(null);
    } catch {
      setMessage('Couldn’t copy. Please try again.');
    }
  };
  const openShop = () => {
    Linking.openURL(shop.url).catch(() => setMessage(`Couldn’t open ${shop.name}.`));
  };
  const placed = () => {
    if (parsed === null) return;
    update((s) => ({
      orders: [{ id: String(Date.now()), shop: shop.id, date: today, amount: parsed, itemCount: count }, ...s.orders],
      bought: { ...s.bought, ...Object.fromEntries(left.map((i) => [i.id, i.quantity])) },
      extras: s.extras.map((e) => ({ ...e, bought: true })),
    }));
    setAmount('');
    setCopied(null);
    setMessage('Order saved. Everything on the list is ticked off.');
  };

  const rows = [
    ...left.map((i) => ({ key: i.id as string, name: i.name, detail: formatQuantity(i.quantity, i.unit) })),
    ...extras.map((e) => ({ key: e.id, name: e.name, detail: '' })),
  ];

  return (
    <ScrollView contentContainerStyle={u.page} keyboardShouldPersistTaps="handled">
      <Text style={u.h1}>Order</Text>
      {message && <Card style={{ backgroundColor: C.tint }}><Text accessibilityLiveRegion="polite" style={u.body}>{message}</Text></Card>}
      {count === 0 ? (
        <Text style={u.body}>Nothing left to buy.</Text>
      ) : (
        <>
          <Text style={u.h2}>1. Choose where to shop</Text>
          <View style={u.wrap}>
            {SHOPS.map((s) => <Chip key={s.id} label={s.name} on={s.id === shop.id} onPress={() => update(() => ({ shop: s.id }))} />)}
          </View>
          <Text style={u.h2}>2. Add the items in {shop.name}</Text>
          <Text style={u.soft}>Tap an item to copy its name, then paste it into {shop.name}’s search. You check out and pay in {shop.name}.</Text>
          <Button title={`Open ${shop.name}`} onPress={openShop} />
          <Button
            kind="plain"
            title={copied === 'all' ? 'List copied ✓' : `Copy all ${count} ${count === 1 ? 'item' : 'items'}`}
            onPress={() => copy(listAsText(left, extras.map((e) => e.name)), 'all')}
          />
          <Card style={{ gap: 0 }}>
            {rows.map((r) => (
              <Pressable key={r.key} accessibilityRole="button" accessibilityLabel={`Copy ${r.name}`} style={u.row} onPress={() => copy(r.name, r.key)}>
                <Text style={[u.body, { flex: 1 }]}>{r.name}</Text>
                <Text style={u.soft}>{r.detail}</Text>
                <Text style={{ color: C.green, width: 58, textAlign: 'right' }}>{copied === r.key ? 'Copied' : 'Copy'}</Text>
              </Pressable>
            ))}
          </Card>
          <Text style={u.h2}>3. Save the order</Text>
          <Text style={u.soft}>After you’ve paid in {shop.name}, enter the total to track your spending.</Text>
          <TextInput style={[u.input, { flex: 0 }]} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder={`Total in ${state.currency}`} placeholderTextColor={C.soft} accessibilityLabel={`Total in ${state.currency}`} />
          {amount.trim() !== '' && parsed === null && <Text style={{ color: C.warn }}>Enter an amount like 120.50</Text>}
          <Button title="I placed this order" onPress={placed} disabled={parsed === null} />
        </>
      )}
      {state.orders.length > 0 && (
        <Card>
          <Text style={u.h2}>Spent this month: {formatMoney(monthTotal(state.orders, today.slice(0, 7)), state.currency)}</Text>
          {state.orders.slice(0, 20).map((o) => (
            <View key={o.id} style={u.row}>
              <Text style={[u.body, { flex: 1 }]}>{SHOPS.find((s) => s.id === o.shop)?.name} · {o.date}</Text>
              <Text style={u.soft}>{formatMoney(o.amount, state.currency)}</Text>
              <Pressable accessibilityRole="button" accessibilityLabel={`Delete order from ${o.date}`} onPress={() => update((s) => ({ orders: s.orders.filter((x) => x.id !== o.id) }))} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={{ color: C.soft }}>✕</Text>
              </Pressable>
            </View>
          ))}
        </Card>
      )}
    </ScrollView>
  );
}
