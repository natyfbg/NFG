import { usePathname, useRouter, useSegments } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useAuth } from '@/lib/auth';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { Menu } from './Menu';
import { IconButton, T } from './ui';

const TALL = 52;

/** The website's top bar, over every page: the name (home), the search over everything, My
    workouts, the account and the menu, and a way back once there's a page to go back to. It's above the pages, not in them,
    so it stays where it is while they change. */
export function TopBar() {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const path = usePathname();
  const inTabs = useSegments()[0] === '(tabs)';
  const { width } = useWindowDimensions();
  const { signedIn } = useAuth();

  const back = () => {
    if (router.canGoBack()) router.back();
    else router.replace('/');
  };
  const open = (to: '/search' | '/mine' | '/account') => {
    if (path !== to) router.push(to);
  };
  return (
    <View
      style={[
        s.bar,
        { paddingTop: edge.top, height: edge.top + TALL },
        { backgroundColor: dark ? c.bg : c.surface },
      ]}
    >
      {inTabs ? null : <IconButton icon="chevron-left" label="Back" size={20} onPress={back} />}
      <Pressable
        accessibilityRole="link"
        accessibilityLabel="Qiltsim, home"
        hitSlop={8}
        onPress={() => (inTabs ? router.navigate('/') : router.dismissTo('/'))}
        style={({ pressed }) => [s.brand, inTabs && { marginLeft: 8 }, pressed && { opacity: 0.7 }]}
      >
        <View style={s.mark}>
          <Icon name="mark" size={19} color={c.onGold} />
        </View>
        {/* On a narrow phone the mark says it: the name wouldn't fit beside four buttons. */}
        {signedIn && width < (inTabs ? 310 : 350) ? null : (
          <T kind="heading" numberOfLines={1} maxFontSizeMultiplier={1.1}>
            Qiltsim
          </T>
        )}
      </Pressable>
      {signedIn ? (
        <>
          <IconButton icon="search" label="Search" size={19} onPress={() => open('/search')} />
          <IconButton
            icon="journal-check"
            label="My workouts"
            size={21}
            onPress={() => open('/mine')}
          />
          <Avatar onPress={() => open('/account')} />
          <Menu top={edge.top + TALL} />
        </>
      ) : null}
    </View>
  );
}

/** Their initial in gold, like on the website; a figure for a guest. */
function Avatar({ onPress }: { onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const { me } = useAuth();
  const label = 'Account and settings';
  if (!me?.username) {
    return <IconButton icon="person-circle" label={label} size={23} onPress={onPress} />;
  }
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => [s.avatar, pressed && { opacity: 0.7 }]}
    >
      <T kind="strong" color={c.onGold}>
        {me.username[0].toUpperCase()}
      </T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  bar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    borderBottomWidth: 1,
    borderBottomColor: c.border,
  } as ViewStyle,
  brand: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 9 } as ViewStyle,
  mark: {
    width: 30,
    height: 30,
    borderRadius: 9,
    backgroundColor: c.gold,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  avatar: {
    width: 32,
    height: 32,
    marginHorizontal: 4,
    borderRadius: radius.pill,
    backgroundColor: c.gold,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
});
