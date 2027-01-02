import { useMutation } from '@tanstack/react-query';
import { type Href, usePathname, useRouter } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { IconName } from '@/art/icons';
import { SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { ThemeChoice, usePrefs } from '@/lib/prefs';
import { Colors, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { Modal } from './Modal';
import { share } from './ShareButton';
import { IconButton, T } from './ui';

const THEMES: [ThemeChoice, string][] = [
  ['system', 'Auto'],
  ['light', 'Light'],
  ['dark', 'Dark'],
];

/** The website's menu: a small card under the button, with what the bars don't show.
    `top` is where the bar ends. */
export function Menu({ top }: { top: number }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const path = usePathname();
  const { me, logout } = useAuth();
  const { theme, set } = usePrefs();
  const [open, setOpen] = useState(false);
  const out = useMutation({ mutationFn: logout, onSettled: () => setOpen(false) });
  const member = me?.kind === 'member';

  const row = (icon: IconName, title: string, onPress: () => void, here = false) => (
    <Pressable
      accessibilityRole="menuitem"
      accessibilityState={{ selected: here }}
      onPress={onPress}
      style={({ pressed }) => [s.row, here && s.here, pressed && { backgroundColor: c.inset }]}
    >
      <Icon name={icon} size={17} color={here ? c.goldText : c.muted} />
      <T kind="label" style={s.name} numberOfLines={1}>
        {title}
      </T>
    </Pressable>
  );
  const page = (icon: IconName, title: string, to: string) =>
    row(
      icon,
      title,
      () => {
        setOpen(false);
        // Feedback says which page it was about, like on the website.
        if (path !== to) router.push({ pathname: to, params: { from: path } } as Href);
      },
      path === to,
    );
  return (
    <>
      <IconButton icon="list" label="Menu" size={24} onPress={() => setOpen(true)} />
      <Modal
        visible={open}
        transparent
        animationType="fade"
        onRequestClose={() => setOpen(false)}
        statusBarTranslucent
      >
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Close the menu"
          onPress={() => setOpen(false)}
          style={StyleSheet.absoluteFill}
        />
        <View style={[s.card, { top: top + 6, maxHeight: `${edge.bottom ? 82 : 86}%` }]}>
          <ScrollView
            accessibilityRole="menu"
            bounces={false}
            contentContainerStyle={{ padding: 6 }}
          >
            {page('journal-check', 'My workouts', '/mine')}
            {page('shuffle', 'Muscle Mixer', '/mix')}
            {row('pie-chart', 'Macros', () => {
              setOpen(false);
              router.dismissTo({ pathname: '/food', params: { tab: 'today' } });
            })}
            {page('info-circle', 'About Qiltsim', '/about')}
            {page('chat-heart', 'Send feedback', '/feedback')}
            {/* An iPhone shows its sheet on top of the menu, so that closes afterwards. */}
            {row('box-arrow-up', 'Share Qiltsim', () => share('/').then(() => setOpen(false)))}
            <View style={s.line} />
            <View style={s.theme}>
              <Icon name="circle-half" size={17} color={c.muted} />
              <T kind="label" style={[s.name, { flex: 1 }]}>
                Theme
              </T>
              <View style={s.choices} accessibilityRole="radiogroup" accessibilityLabel="Theme">
                {THEMES.map(([key, title]) => (
                  <Pressable
                    key={key}
                    accessibilityRole="radio"
                    accessibilityState={{ checked: key === theme }}
                    onPress={() => set({ theme: key })}
                    hitSlop={{ top: 8, bottom: 8 }}
                    style={[s.choice, key === theme && { backgroundColor: c.ink }]}
                  >
                    <T
                      kind="note"
                      color={key === theme ? c.onInk : c.muted}
                      maxFontSizeMultiplier={1.1}
                    >
                      {title}
                    </T>
                  </Pressable>
                ))}
              </View>
            </View>
            <View style={s.line} />
            {page('person-circle', 'Your account', '/account')}
            {member && me?.is_admin
              ? row('gear', 'Admin', () => {
                  setOpen(false);
                  void WebBrowser.openBrowserAsync(`${SITE}/admin`);
                })
              : null}
            {member ? (
              row('box-arrow-right', out.isPending ? 'Signing out…' : 'Sign out', () => {
                if (!out.isPending) out.mutate();
              })
            ) : (
              <>
                {page('box-arrow-in-right', 'Sign in', '/sign-in')}
                {page('person-plus', 'Create an account', '/register')}
              </>
            )}
          </ScrollView>
        </View>
      </Modal>
    </>
  );
}

const make = (c: Colors) => ({
  card: {
    position: 'absolute',
    right: 8,
    width: 280,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
    boxShadow: '0 18px 40px rgba(0,0,0,.26), 0 2px 6px rgba(0,0,0,.1)',
  } as ViewStyle,
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 46,
    paddingHorizontal: 12,
    borderRadius: 12,
  } as ViewStyle,
  here: { backgroundColor: c.inset } as ViewStyle,
  name: { fontSize: 15, lineHeight: 20 },
  line: {
    height: 1,
    marginVertical: 6,
    marginHorizontal: 8,
    backgroundColor: c.border,
  } as ViewStyle,
  theme: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 46,
    paddingLeft: 12,
    paddingRight: 6,
  } as ViewStyle,
  choices: {
    flexDirection: 'row',
    gap: 2,
    padding: 2,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.inset,
  } as ViewStyle,
  choice: {
    minWidth: 46,
    height: 28,
    paddingHorizontal: 9,
    borderRadius: 999,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
});
