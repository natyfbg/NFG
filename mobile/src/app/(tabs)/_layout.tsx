import { SwipeTabs } from '@/components/SwipeTabs';
import { TabBar } from '@/components/TabBar';

const TABS = [
  ['index', 'Home'],
  ['exercises', 'Exercises'],
  ['programs', 'Programs'],
  ['food', 'Recipes'],
];

/** Four pages to swipe between, and our own bar floating at the bottom. */
export default function TabsLayout() {
  return (
    <SwipeTabs bar={(props) => <TabBar {...props} />}>
      {TABS.map(([name, title]) => (
        <SwipeTabs.Screen key={name} name={name} options={{ title }} />
      ))}
    </SwipeTabs>
  );
}
