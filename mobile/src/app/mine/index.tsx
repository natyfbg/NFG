import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { FavoritesTab, OwnTab } from '@/components/Favorites';
import { Notebook } from '@/components/Notebook';
import { Head } from '@/components/Top';
import { isOlder, TrainedTab, useTrained } from '@/components/Trained';
import { Segmented, Title } from '@/components/ui';
import { useTheme } from '@/lib/theme';
import { useWorkout } from '@/lib/workout';

type Tab = 'progress' | 'own' | 'favorites';
const TABS: [Tab, string][] = [
  ['progress', 'Progress'],
  ['own', 'Your Own'],
  ['favorites', 'Favorites'],
];

/** My Workouts, like on the website: how it's going, what they built, and what has a heart. */
export default function Mine() {
  const { c } = useTheme();
  const { tab: asked } = useLocalSearchParams<{ tab?: Tab }>();
  const [picked, setTab] = useState(TABS.find(([key]) => key === asked)?.[0]);
  const { data, error, isFetching } = useTrained();
  const { unsent } = useWorkout();
  // Nothing finished yet: it opens on what they can start. Settled once, so the page doesn't
  // change under a finger when newer numbers come in.
  if (!picked && (data?.total || (!isFetching && (data || isOlder(error))))) {
    setTab(data?.total || unsent.length ? 'progress' : 'own');
  }
  const tab = picked ?? 'progress';
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Head>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <Notebook size={40} />
          <Title>My Workouts</Title>
        </View>
        <Segmented label="My Workouts" options={TABS} value={tab} onChange={setTab} />
      </Head>
      {tab === 'progress' ? <TrainedTab /> : null}
      {tab === 'own' ? <OwnTab /> : null}
      {tab === 'favorites' ? <FavoritesTab /> : null}
    </View>
  );
}
