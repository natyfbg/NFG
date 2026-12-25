import { TextInput, TextStyle, View, ViewStyle } from 'react-native';

import { Colors, font, radius, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { IconButton } from './ui';

type Props = {
  value: string;
  onChange: (text: string) => void;
  /** What it searches. */
  label?: string;
  /** For a search that waits for the keyboard's Search key. */
  onSubmit?: () => void;
};

export function SearchBox({ label = 'Search exercises', ...props }: Props) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <View style={s.search}>
      <Icon name="search" size={17} color={c.muted} />
      <TextInput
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

const make = (c: Colors) => ({
  search: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 50,
    paddingLeft: 14,
    paddingRight: 4,
    borderRadius: radius.md,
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
