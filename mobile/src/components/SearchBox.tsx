import { useEffect, useRef } from 'react';
import {
  Pressable,
  TextInput,
  type TextInputInstance,
  TextStyle,
  View,
  ViewStyle,
} from 'react-native';

import { Colors, font, radius, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { IconButton, T } from './ui';

type Props = {
  value: string;
  onChange: (text: string) => void;
  /** What it searches. */
  label?: string;
  /** For a search that waits for the keyboard's Search key. */
  onSubmit?: () => void;
  /** Opens the keyboard, once the page has slid in (an Android misses it before that), and
      again whenever it changes. */
  focus?: string;
};

export function SearchBox({ label = 'Search exercises', focus, ...props }: Props) {
  const s = useStyles(make);
  const { c } = useTheme();
  const box = useRef<TextInputInstance>(null);
  useEffect(() => {
    if (!focus) return;
    const timer = setTimeout(() => box.current?.focus(), 350);
    return () => clearTimeout(timer);
  }, [focus]);
  return (
    <View style={s.search}>
      <Icon name="search" size={17} color={c.muted} />
      <TextInput
        ref={box}
        accessibilityLabel={label}
        placeholder={label}
        placeholderTextColor={c.muted}
        value={props.value}
        onChangeText={props.onChange}
        autoCorrect={false}
        returnKeyType="search"
        onSubmitEditing={props.onSubmit}
        style={s.input}
      />
      {props.value ? (
        <IconButton icon="x-lg" label="Clear search" size={14} onPress={() => props.onChange('')} />
      ) : null}
    </View>
  );
}

/** Looks like the search box; a tap goes to the page that searches. */
export function SearchButton({ label, onPress }: { label: string; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="search"
      accessibilityLabel={label}
      onPress={onPress}
      style={({ pressed }) => [s.search, pressed && { opacity: 0.7 }]}
    >
      <Icon name="search" size={17} color={c.muted} />
      <T muted>{label}</T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  search: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 50,
    paddingLeft: 16,
    paddingRight: 6,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.surface,
  } as ViewStyle,
  input: {
    flex: 1,
    minWidth: 0,
    minHeight: 48,
    color: c.text,
    fontFamily: font.medium,
    fontSize: 16,
  } as TextStyle,
});
