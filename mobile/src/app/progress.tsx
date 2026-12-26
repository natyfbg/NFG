import { useLocalSearchParams, useRouter } from 'expo-router';

import { ProgressPanel, ProgressTab, TABS } from '@/components/Progress';
import { Page, Title } from '@/components/ui';

/** Where the weekly weigh-in reminder leads: the same as Progress on Macros, weight first. */
export default function ProgressScreen() {
  const router = useRouter();
  const { tab } = useLocalSearchParams<{ tab?: ProgressTab }>();
  return (
    <Page>
      <Title>Progress</Title>
      <ProgressPanel
        tab={TABS.find(([k]) => k === tab)?.[0] ?? 'weight'}
        setTab={(next) => router.setParams({ tab: next })}
      />
    </Page>
  );
}
