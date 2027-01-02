/* The small set of parts every screen is made of. */
import { createContext, ReactNode, Ref, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  ScrollViewInstance,
  StyleProp,
  StyleSheet,
  Text,
  TextInput,
  TextInputInstance,
  TextInputProps,
  TextProps,
  TextStyle,
  useWindowDimensions,
  View,
  ViewInstance,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { IconName } from '@/art/icons';
import { ApiError } from '@/lib/api';
import {
  Colors,
  font,
  gutter,
  on as textOn,
  radius,
  topColor,
  useStyles,
  useTheme,
} from '@/lib/theme';

import { Icon } from './Icon';
import { Modal } from './Modal';
import { NoSwipe } from './SwipeBack';
import { Colored, lift, Strip } from './Top';

const sizes = {
  title: { fontFamily: font.head, fontSize: 34, lineHeight: 37, letterSpacing: -0.5 },
  /** A number or a name that stands out on a card. */
  big: { fontFamily: font.head, fontSize: 28, lineHeight: 33, letterSpacing: -0.4 },
  heading: { fontFamily: font.head, fontSize: 21, lineHeight: 26, letterSpacing: -0.2 },
  strong: { fontFamily: font.bold, fontSize: 16, lineHeight: 22, letterSpacing: -0.1 },
  body: { fontFamily: font.medium, fontSize: 16, lineHeight: 24 },
  small: { fontFamily: font.medium, fontSize: 14, lineHeight: 20 },
  label: { fontFamily: font.semi, fontSize: 13, lineHeight: 18 },
  note: { fontFamily: font.medium, fontSize: 12.5, lineHeight: 17 },
} satisfies Record<string, TextStyle>;

type TProps = TextProps & { kind?: keyof typeof sizes; muted?: boolean; color?: string };

export function T({ kind = 'body', muted, color, style, ...rest }: TProps) {
  const { c } = useTheme();
  return (
    <Text
      maxFontSizeMultiplier={1.5}
      {...rest}
      style={[sizes[kind], { color: color ?? (muted ? c.muted : c.text) }, style]}
    />
  );
}

type ButtonProps = {
  title: string;
  onPress: () => void;
  /** `ink` on a gold top, where gold wouldn't show. */
  kind?: 'gold' | 'ink' | 'line' | 'quiet' | 'danger' | 'apple';
  icon?: IconName;
  /** A picture of its own instead of an icon (Google's mark). */
  mark?: ReactNode;
  busy?: boolean;
  disabled?: boolean;
  small?: boolean;
  /** Opens a choice: a small arrow after the title. */
  opens?: boolean;
  /** For screen readers, when the title alone isn't clear. */
  label?: string;
  style?: StyleProp<ViewStyle>;
};

export function Button(props: ButtonProps) {
  const {
    title,
    onPress,
    kind = 'gold',
    icon,
    mark,
    opens,
    busy,
    disabled,
    small,
    label,
    style,
  } = props;
  const { c } = useTheme();
  const look = {
    gold: { bg: c.gold, fg: c.onGold, line: c.gold },
    ink: { bg: c.ink, fg: c.onInk, line: c.ink },
    line: { bg: c.surface, fg: c.text, line: c.borderStrong },
    quiet: { bg: 'transparent', fg: c.text, line: 'transparent' },
    danger: { bg: 'transparent', fg: c.danger, line: c.danger },
    apple: { bg: '#fff', fg: '#000', line: '#000' }, // Apple's rules: black and white only
  }[kind];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled || !!busy, busy }}
      disabled={disabled || busy}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        small && styles.buttonSmall,
        { backgroundColor: look.bg, borderColor: look.line },
        (pressed || disabled) && { opacity: disabled ? 0.45 : 0.8 },
        style,
      ]}
    >
      {busy ? (
        <ActivityIndicator color={look.fg} />
      ) : (
        <>
          {icon ? <Icon name={icon} size={small ? 15 : 18} color={look.fg} /> : mark}
          <T kind={small ? 'label' : 'strong'} color={look.fg} numberOfLines={1}>
            {title}
          </T>
          {opens ? <Icon name="chevron-down" size={12} color={look.fg} /> : null}
        </>
      )}
    </Pressable>
  );
}

export function IconButton(props: {
  icon: IconName;
  label: string;
  onPress: () => void;
  size?: number;
  color?: string;
  bg?: string;
  disabled?: boolean;
}) {
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={props.label}
      accessibilityState={{ disabled: !!props.disabled }}
      disabled={props.disabled}
      onPress={props.onPress}
      hitSlop={6}
      style={({ pressed }) => [
        styles.iconButton,
        { backgroundColor: props.bg ?? 'transparent', opacity: pressed ? 0.6 : 1 },
      ]}
    >
      <Icon name={props.icon} size={props.size ?? 18} color={props.color ?? c.text} />
    </Pressable>
  );
}

/** As tall as the main button it stands beside. */
export function RoundButton(props: {
  icon: IconName;
  label: string;
  onPress: () => void;
  size?: number;
  color?: string;
}) {
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={props.label}
      onPress={props.onPress}
      style={({ pressed }) => [
        styles.round,
        { backgroundColor: c.surface, borderColor: c.borderStrong, opacity: pressed ? 0.6 : 1 },
      ]}
    >
      <Icon name={props.icon} size={props.size ?? 20} color={props.color ?? c.text} />
    </Pressable>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const s = useStyles(themed);
  return <View style={[s.card, style]}>{children}</View>;
}

export function Chip(props: {
  label?: string;
  /** Before the label, or alone (then with a hint). */
  lead?: IconName;
  on?: boolean;
  dot?: string;
  /** Filled with a colour of its own while it's on. */
  fill?: string;
  /** After the label. */
  icon?: IconName;
  hint?: string;
  onPress?: () => void;
}) {
  const { c } = useTheme();
  const { label, on, dot, icon, onPress } = props;
  const full = props.fill ?? c.ink;
  const ink = !on ? c.text : props.fill ? textOn(props.fill) : c.onInk;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: !!on }}
      accessibilityLabel={props.hint}
      disabled={!onPress}
      onPress={onPress}
      hitSlop={{ top: 4, bottom: 4 }}
      style={({ pressed }) => [
        styles.chip,
        {
          backgroundColor: on ? full : c.surface,
          borderColor: on ? full : c.border,
          opacity: pressed ? 0.7 : 1,
        },
      ]}
    >
      {dot ? <View style={[styles.dot, { backgroundColor: dot }]} /> : null}
      {props.lead ? <Icon name={props.lead} size={16} color={ink} /> : null}
      {label ? (
        <T kind="label" color={ink}>
          {label}
        </T>
      ) : null}
      {icon ? <Icon name={icon} size={12} color={on ? ink : c.muted} /> : null}
    </Pressable>
  );
}

/** A small number beside a heading. */
export function Count({ n }: { n: number }) {
  const { c } = useTheme();
  return (
    <View style={[styles.count, { backgroundColor: c.inset }]}>
      <T kind="label">{n}</T>
    </View>
  );
}

/** A fact in a pill, not a button; `inCard` on a card, where white wouldn't show. */
export function Tag({ label, inCard }: { label: string; inCard?: boolean }) {
  const { c } = useTheme();
  const look = inCard
    ? { backgroundColor: c.inset, borderColor: c.inset }
    : { backgroundColor: c.surface, borderColor: c.border };
  return (
    <View style={[styles.tag, look]}>
      <T kind="label">{label}</T>
    </View>
  );
}

export function Segmented<K extends string>(props: {
  options: [K, string][];
  value: K;
  onChange: (key: K) => void;
  label: string;
  /** Long words on a small screen: each choice as wide as its text needs. */
  fit?: boolean;
}) {
  const s = useStyles(themed);
  const { c } = useTheme();
  return (
    <View style={s.segmented} accessibilityRole="radiogroup" accessibilityLabel={props.label}>
      {props.options.map(([key, text]) => {
        const on = key === props.value;
        return (
          <Pressable
            key={key}
            accessibilityRole="radio"
            accessibilityState={{ checked: on }}
            onPress={() => props.onChange(key)}
            style={[s.segment, props.fit && { flexBasis: 'auto' }, on && s.segmentOn]}
          >
            <T kind="label" color={on ? c.onInk : c.muted} numberOfLines={1}>
              {text}
            </T>
          </Pressable>
        );
      })}
    </View>
  );
}

export function Field({
  label,
  error,
  secret,
  tall,
  ...rest
}: TextInputProps & {
  label: string;
  error?: string;
  secret?: boolean;
  /** Room for a few lines. */
  tall?: boolean;
  ref?: Ref<TextInputInstance>;
}) {
  const s = useStyles(themed);
  const { c } = useTheme();
  const [show, setShow] = useState(false);
  return (
    <View style={{ gap: 6 }}>
      <T kind="label">{label}</T>
      <View>
        <TextInput
          accessibilityLabel={label}
          placeholderTextColor={c.muted}
          secureTextEntry={secret && !show}
          autoCapitalize="none"
          autoCorrect={false}
          // An iPhone's number keys have no way to close them.
          inputAccessoryViewButtonLabel={rest.keyboardType?.endsWith('pad') ? 'Done' : undefined}
          {...rest}
          style={[
            s.input,
            error ? { borderColor: c.danger } : null,
            secret && { paddingRight: 64 },
            tall && { minHeight: 130, paddingVertical: 12 },
          ]}
        />
        {secret ? (
          <Pressable onPress={() => setShow(!show)} style={styles.reveal} hitSlop={8}>
            <T kind="label" muted>
              {show ? 'Hide' : 'Show'}
            </T>
          </Pressable>
        ) : null}
      </View>
      {error ? (
        <T kind="small" color={c.danger} accessibilityLiveRegion="polite">
          {error}
        </T>
      ) : null}
    </View>
  );
}

/** A screen that ends where the keyboard starts. New Androids don't make room for it any
    more: it lies over the page, and hid the boxes low down. The screen has to know how far
    down the window it starts (under a header) to get out of the way. */
export function KeyboardRoom({ children }: { children: ReactNode }) {
  const { c } = useTheme();
  const box = useRef<ViewInstance>(null);
  const [from, setFrom] = useState(0);
  return (
    <View
      ref={box}
      collapsable={false}
      style={{ flex: 1, backgroundColor: c.bg }}
      onLayout={() => box.current?.measureInWindow((_x, y) => setFrom(Math.max(0, y || 0)))}
    >
      <KeyboardAvoidingView style={{ flex: 1 }} behavior="padding" keyboardVerticalOffset={from}>
        {children}
      </KeyboardAvoidingView>
    </View>
  );
}

/** A page that scrolls, with room for the phone's lower edge. */
/** For what's dragged inside a page (Sortable.tsx): hold the page still, or move it by so much;
    `by` says how far it really went. */
export const PageScroll = createContext<{
  lock: (on: boolean) => void;
  by: (far: number) => number;
} | null>(null);

export function Page(props: {
  children: ReactNode;
  /** Its name and what belongs to it, on the page's color (Top.tsx). */
  top?: ReactNode;
  /** That color: a muscle's, a day's, a meal's. Gold without one. */
  color?: string;
  /** The first card lies half on it. */
  over?: boolean;
  /** Under a head of its own that stays put (My Workouts). */
  inside?: boolean;
  bottom?: number;
  footer?: ReactNode;
}) {
  const edge = useSafeAreaInsets();
  const theme = useTheme();
  const { top, over, inside } = props;
  const color = topColor(props.color, theme);
  const tall = useRef(0);
  const [past, setPast] = useState(false);
  const view = useRef<ScrollViewInstance>(null);
  const at = useRef({ y: 0, high: 0, all: 0 });
  const [locked, setLocked] = useState(false);
  const scroll = useMemo(
    () => ({
      lock: setLocked,
      by: (far: number) => {
        const { y, high, all } = at.current;
        const next = Math.max(0, Math.min(Math.max(0, all - high), y + far));
        at.current.y = next;
        view.current?.scrollTo({ y: next, animated: false });
        return next - y;
      },
    }),
    [],
  );
  return (
    <KeyboardRoom>
      {inside ? null : <Strip color={top && !past ? color : undefined} />}
      <ScrollView
        ref={view}
        scrollEnabled={!locked}
        keyboardShouldPersistTaps="handled"
        scrollEventThrottle={32}
        onLayout={(e) => (at.current.high = e.nativeEvent.layout.height)}
        onContentSizeChange={(_, all) => (at.current.all = all)}
        onScroll={(e) => {
          const { y } = e.nativeEvent.contentOffset;
          at.current.y = y;
          if (top) setPast(y > tall.current - 12);
        }}
        contentContainerStyle={{
          paddingBottom: (props.footer ? 16 : edge.bottom + 24) + (props.bottom ?? 0),
        }}
      >
        {top ? (
          <Colored color={color} over={over} onTall={(height) => (tall.current = height)}>
            {top}
          </Colored>
        ) : null}
        <View style={{ paddingHorizontal: gutter, gap: 16, marginTop: top ? lift(over) : 14 }}>
          <PageScroll value={scroll}>{props.children}</PageScroll>
        </View>
      </ScrollView>
      {props.footer}
    </KeyboardRoom>
  );
}

/** A page's name, and what can be done with it at the right of it (a heart, Save, Edit). */
export function Title({ children, action }: { children: ReactNode; action?: ReactNode }) {
  const title = (
    <T kind="title" accessibilityRole="header" style={{ flex: action ? 1 : undefined }}>
      {children}
    </T>
  );
  if (!action) return title;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: 8 }}>
      {title}
      {action}
    </View>
  );
}

/** The bar under a page that holds its main button. */
export function Footer({ children }: { children: ReactNode }) {
  const s = useStyles(themed);
  const edge = useSafeAreaInsets();
  return <View style={[s.footer, { paddingBottom: Math.max(edge.bottom, 12) }]}>{children}</View>;
}

export function Sheet(props: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  /** Stays in sight under what scrolls. */
  footer?: ReactNode;
}) {
  const s = useStyles(themed);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  return (
    <Modal
      visible={props.open}
      transparent
      animationType="slide"
      onRequestClose={props.onClose}
      statusBarTranslucent
    >
      <KeyboardAvoidingView
        style={{ flex: 1, justifyContent: 'flex-end' }}
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      >
        <Pressable
          accessibilityLabel="Close"
          onPress={props.onClose}
          style={[StyleSheet.absoluteFill, { backgroundColor: c.scrim }]}
        />
        <View style={[s.sheet, { paddingBottom: Math.max(edge.bottom, 16) }]}>
          <View style={s.sheetHead}>
            <T kind="heading" style={{ flex: 1 }}>
              {props.title}
            </T>
            <IconButton icon="x-lg" label="Close" onPress={props.onClose} size={16} />
          </View>
          <ScrollView
            style={{ flexGrow: 0, flexShrink: 1 }}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={{ gap: 12, paddingBottom: 4 }}
          >
            <NoSwipe>{props.children}</NoSwipe>
          </ScrollView>
          {props.footer}
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

/** A small card near the top, like the website's: for typing a number or two, where no
    keyboard can cover it. */
export function PopUp(props: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  onShow?: () => void;
}) {
  const s = useStyles(themed);
  const { c } = useTheme();
  const { height } = useWindowDimensions();
  return (
    <Modal
      visible={props.open}
      transparent
      animationType="fade"
      onRequestClose={props.onClose}
      onShow={afterShow(props.onShow)}
      statusBarTranslucent
    >
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Close"
        onPress={props.onClose}
        style={[StyleSheet.absoluteFill, { backgroundColor: c.scrim }]}
      />
      <View style={[s.popUp, { marginTop: height * 0.13 }]}>
        <View style={s.sheetHead}>
          <T kind="heading" style={{ flex: 1 }}>
            {props.title}
          </T>
          <IconButton icon="x-lg" label="Close" onPress={props.onClose} size={16} />
        </View>
        {props.children}
      </View>
    </Modal>
  );
}

/** Right away Android doesn't open the keyboard: what's shown isn't in front yet. */
const afterShow = (fn?: () => void) => () => {
  if (fn) setTimeout(fn, 60);
};

/** What a screen shows while it has nothing to show: loading, or what went wrong. */
export function Waiting({ error, retry }: { error?: Error | null; retry?: () => void }) {
  const { c } = useTheme();
  const offline = error instanceof ApiError && error.offline;
  if (!error) return <ActivityIndicator color={c.muted} style={{ marginVertical: 48 }} />;
  return (
    <View style={styles.empty}>
      {offline ? <Icon name="wifi-off" size={26} color={c.muted} /> : null}
      <T muted style={{ textAlign: 'center' }}>
        {error.message}
      </T>
      {retry ? <Button title="Try again" kind="line" small onPress={retry} /> : null}
    </View>
  );
}

export function Empty({
  title,
  text,
  children,
}: {
  title: string;
  text: string;
  children?: ReactNode;
}) {
  return (
    <View style={styles.empty}>
      <T kind="heading">{title}</T>
      <T muted style={{ textAlign: 'center' }}>
        {text}
      </T>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: 52,
    paddingHorizontal: 20,
    borderRadius: radius.pill,
    borderWidth: 1.5,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  buttonSmall: { minHeight: 40, paddingHorizontal: 14 },
  round: {
    width: 52,
    height: 52,
    borderRadius: 26,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconButton: {
    width: 40,
    height: 40,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  chip: {
    minHeight: 38,
    paddingHorizontal: 14,
    borderRadius: radius.pill,
    borderWidth: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
  },
  tag: { paddingHorizontal: 11, paddingVertical: 4, borderRadius: radius.pill, borderWidth: 1 },
  count: {
    minWidth: 24,
    alignItems: 'center',
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: radius.pill,
  },
  dot: { width: 8, height: 8, borderRadius: 4 },
  reveal: { position: 'absolute', right: 14, top: 0, bottom: 0, justifyContent: 'center' },
  empty: { alignItems: 'center', gap: 10, paddingVertical: 48, paddingHorizontal: 24 },
});

const themed = (c: Colors) => ({
  card: {
    backgroundColor: c.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    padding: 16,
  } as ViewStyle,
  segmented: {
    flexDirection: 'row',
    backgroundColor: c.inset,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: c.border,
    padding: 3,
  } as ViewStyle,
  segment: {
    flex: 1,
    minHeight: 40,
    paddingHorizontal: 4,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  segmentOn: { backgroundColor: c.ink } as ViewStyle,
  input: {
    minHeight: 52,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.surface,
    paddingHorizontal: 14,
    color: c.text,
    fontFamily: font.medium,
    fontSize: 16,
  } as TextStyle,
  footer: {
    backgroundColor: c.bg,
    borderTopWidth: 1,
    borderTopColor: c.border,
    paddingHorizontal: gutter,
    paddingTop: 12,
    gap: 8,
  } as ViewStyle,
  sheet: {
    backgroundColor: c.surface,
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    paddingHorizontal: gutter,
    paddingTop: 14,
    maxHeight: '86%',
    gap: 10,
  } as ViewStyle,
  popUp: {
    alignSelf: 'center',
    width: '92%',
    maxWidth: 400,
    backgroundColor: c.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    padding: 16,
    paddingTop: 10,
    gap: 12,
  } as ViewStyle,
  sheetHead: { flexDirection: 'row', alignItems: 'center' } as ViewStyle,
});
