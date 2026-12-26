import { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View, ViewStyle } from 'react-native';

export const C = {
  bg: '#FAF7F1',
  card: '#FFFFFF',
  ink: '#1D2A24',
  soft: '#5F6B65',
  line: '#E6E0D4',
  green: '#1F6B4F',
  tint: '#E3F0E9',
  warn: '#8A4B08',
  warnBg: '#FDF0DC',
};

export function Button({ title, onPress, kind = 'primary', disabled }: { title: string; onPress: () => void; kind?: 'primary' | 'plain'; disabled?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [u.button, kind === 'primary' ? u.primary : u.plain, (pressed || disabled) && { opacity: 0.5 }]}
    >
      <Text style={[u.buttonText, { color: kind === 'primary' ? '#fff' : C.green }]}>{title}</Text>
    </Pressable>
  );
}

export function Chip({ label, on, onPress, multi }: { label: string; on: boolean; onPress: () => void; multi?: boolean }) {
  return (
    <Pressable
      accessibilityRole={multi ? 'checkbox' : 'radio'}
      accessibilityState={{ checked: on }}
      onPress={onPress}
      style={[u.chip, on && { backgroundColor: C.green, borderColor: C.green }]}
    >
      <Text style={{ color: on ? '#fff' : C.ink, fontSize: 15 }}>{label}</Text>
    </Pressable>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[u.card, style]}>{children}</View>;
}

export function CheckRow({ label, detail, checked, onPress }: { label: string; detail?: string; checked: boolean; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked }} accessibilityLabel={detail ? `${label}, ${detail}` : label} onPress={onPress} style={u.row}>
      <View style={[u.box, checked && { backgroundColor: C.green, borderColor: C.green }]}>
        {checked && <Text style={{ color: '#fff', fontWeight: '700' }}>✓</Text>}
      </View>
      <Text style={[u.body, { flex: 1 }, checked && u.done]}>{label}</Text>
      {detail && <Text style={[u.soft, checked && u.done]}>{detail}</Text>}
    </Pressable>
  );
}

export const u = StyleSheet.create({
  page: { padding: 16, paddingBottom: 32, gap: 14 },
  h1: { fontSize: 28, fontWeight: '700', color: C.ink },
  h2: { fontSize: 17, fontWeight: '700', color: C.ink },
  body: { fontSize: 16, color: C.ink, lineHeight: 22 },
  soft: { fontSize: 14, color: C.soft, lineHeight: 20 },
  card: { backgroundColor: C.card, borderRadius: 14, padding: 14, gap: 8, borderWidth: 1, borderColor: C.line },
  button: { minHeight: 48, borderRadius: 12, paddingHorizontal: 16, justifyContent: 'center', alignItems: 'center' },
  primary: { backgroundColor: C.green },
  plain: { backgroundColor: C.tint },
  buttonText: { fontSize: 16, fontWeight: '600' },
  chip: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 22, borderWidth: 1, borderColor: C.line, backgroundColor: C.card },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 44 },
  box: { width: 24, height: 24, borderRadius: 7, borderWidth: 2, borderColor: '#A9B3AD', alignItems: 'center', justifyContent: 'center' },
  done: { color: C.soft, textDecorationLine: 'line-through' },
  input: { flex: 1, minHeight: 48, borderWidth: 1, borderColor: C.line, borderRadius: 12, paddingHorizontal: 14, fontSize: 16, color: C.ink, backgroundColor: C.card },
});
