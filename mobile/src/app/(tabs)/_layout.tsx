import { TopTabs } from 'expo-router/js-top-tabs';
import { useEffect, useState } from 'react';

import { TabBar } from '@/components/TabBar';
import { useTheme } from '@/lib/theme';

const TABS = [
  ['index', 'Home'],
  ['exercises', 'Exercises'],
  ['programs', 'Programs'],
  ['food', 'Recipes'],
];
/** The other tabs load by themselves, one at a time after the first, so opening the app stays
    quick and a swipe never shows a blank one. */
const EACH = 450;

/** "Top" tabs because those can be swiped; the bar is our own, floating at the bottom. */
export default function TabsLayout() {
  const { c } = useTheme();
  const [loaded, setLoaded] = useState(0);
  useEffect(() => {
    if (loaded === TABS.length) return;
    const timer = setTimeout(() => setLoaded(loaded + 1), EACH);
    return () => clearTimeout(timer);
  }, [loaded]);
  return (
    <TopTabs
      tabBarPosition="bottom"
      tabBar={(props) => <TabBar {...props} />}
      // A tap on the bar goes there at once; only a swipe slides.
      screenOptions={{ sceneStyle: { backgroundColor: c.bg }, animationEnabled: false }}
    >
      {TABS.map(([name, title], i) => (
        <TopTabs.Screen key={name} name={name} options={{ title, lazy: i > loaded }} />
      ))}
    </TopTabs>
  );
}
