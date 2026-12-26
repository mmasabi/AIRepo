import { useState } from 'react';
import { Pressable, ScrollView, Share, Text, TextInput, View } from 'react-native';
import { AISLES, formatQuantity, GroceryItem, isBought, listAsText } from '../logic/grocery';
import { AppState, Update } from '../store';
import { Button, C, Card, CheckRow, u } from '../ui';

export function GroceryScreen({ state, update, items, goOrder }: { state: AppState; update: Update; items: GroceryItem[]; goOrder: () => void }) {
  const [text, setText] = useState('');
  const left = items.filter((i) => !isBought(i, state.bought));
  const extrasLeft = state.extras.filter((e) => !e.bought);
  const count = left.length + extrasLeft.length;

  const add = () => {
    const name = text.trim();
    if (!name) return;
    update((s) => ({ extras: [...s.extras, { id: `${Date.now()}-${s.extras.length}`, name, bought: false }] }));
    setText('');
  };

  return (
    <ScrollView contentContainerStyle={u.page} keyboardShouldPersistTaps="handled">
      <Text style={u.h1}>Groceries</Text>
      <Text style={u.soft}>{count} left to buy. Tick anything you already have at home.</Text>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <TextInput style={u.input} value={text} onChangeText={setText} onSubmitEditing={add} placeholder="Add something else" placeholderTextColor={C.soft} accessibilityLabel="Add something else" returnKeyType="done" maxLength={80} />
        <Button title="Add" onPress={add} disabled={!text.trim()} />
      </View>
      {state.extras.length > 0 && (
        <Card>
          <Text style={u.h2}>Your extras</Text>
          {state.extras.map((e) => (
            <View key={e.id} style={{ flexDirection: 'row' }}>
              <View style={{ flex: 1 }}>
                <CheckRow label={e.name} checked={e.bought} onPress={() => update((s) => ({ extras: s.extras.map((x) => (x.id === e.id ? { ...x, bought: !x.bought } : x)) }))} />
              </View>
              <Pressable accessibilityRole="button" accessibilityLabel={`Remove ${e.name}`} onPress={() => update((s) => ({ extras: s.extras.filter((x) => x.id !== e.id) }))} style={{ width: 44, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={{ fontSize: 18, color: C.soft }}>✕</Text>
              </Pressable>
            </View>
          ))}
        </Card>
      )}
      {items.length === 0 && <Text style={u.body}>Plan some meals and their ingredients will appear here.</Text>}
      {AISLES.map((aisle) => {
        const group = items.filter((i) => i.aisle === aisle);
        if (group.length === 0) return null;
        return (
          <Card key={aisle}>
            <Text style={u.h2}>{aisle}</Text>
            {group.map((i) => (
              <CheckRow
                key={i.id}
                label={i.name}
                detail={formatQuantity(i.quantity, i.unit)}
                checked={isBought(i, state.bought)}
                onPress={() =>
                  update((s) => {
                    const bought = { ...s.bought };
                    if (isBought(i, bought)) delete bought[i.id];
                    else bought[i.id] = i.quantity;
                    return { bought };
                  })
                }
              />
            ))}
          </Card>
        );
      })}
      {count > 0 && (
        <>
          <Button title={`Order ${count} ${count === 1 ? 'item' : 'items'}`} onPress={goOrder} />
          <Button kind="plain" title="Share list" onPress={() => { Share.share({ message: listAsText(left, extrasLeft.map((e) => e.name)) }).catch(() => {}); }} />
        </>
      )}
    </ScrollView>
  );
}
