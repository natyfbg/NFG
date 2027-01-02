import AsyncStorage from '@react-native-async-storage/async-storage';
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import { QueryClient } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import Constants from 'expo-constants';
import { useFonts } from 'expo-font';
import { type ErrorBoundaryProps, Stack, usePathname, useRouter, useSegments } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { Linking, Platform, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { SwipeBack } from '@/components/SwipeBack';
import { TopBar } from '@/components/TopBar';
import { Button, T } from '@/components/ui';
import { planWeighIn, whenReminderTapped } from '@/lib/alerts';
import { ApiError } from '@/lib/api';
import { AuthProvider, useAuth } from '@/lib/auth';
import { FoodProvider } from '@/lib/food';
import { FONTS } from '@/lib/fonts';
import { useVersion } from '@/lib/signin';
import { isOlder } from '@/lib/outbox';
import { PrefsProvider, usePrefs } from '@/lib/prefs';
import { onScreen, tellBroken, watchForCrashes } from '@/lib/report';
import { useTheme } from '@/lib/theme';
import { useFreshApp } from '@/lib/updates';
import { WorkoutProvider } from '@/lib/workout';

void SplashScreen.preventAutoHideAsync();
watchForCrashes();

const WEEK = 7 * 24 * 3600 * 1000;

// Everything seen before is kept for a week, so screens open at once and read fine offline.
// networkMode 'always': with no signal a button says so now, instead of going off later.
const queries = new QueryClient({
  defaultOptions: {
    mutations: { networkMode: 'always' },
    queries: {
      networkMode: 'always',
      staleTime: 60 * 1000,
      gcTime: WEEK,
      retry: (tries, error) =>
        tries < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
});
/** Android can't read back a saved value over 2 MB: past this, the oldest screens go. */
const MOST = 1_500_000;
const persister = createAsyncStoragePersister({
  storage: AsyncStorage,
  key: 'qiltsim.cache',
  throttleTime: 2000,
  serialize: (client) => {
    let list = [...client.clientState.queries].sort(
      (a, b) => b.state.dataUpdatedAt - a.state.dataUpdatedAt,
    );
    for (;;) {
      const text = JSON.stringify({
        ...client,
        clientState: { ...client.clientState, queries: list },
      });
      if (text.length < MOST || !list.length) return text;
      list = list.slice(0, Math.floor(list.length * 0.75));
    }
  },
});

export default function RootLayout() {
  return (
    <PersistQueryClientProvider
      client={queries}
      persistOptions={{
        persister,
        maxAge: WEEK,
        buster: '2',
        dehydrateOptions: {
          // The workout in progress has its own, safer place (outbox.ts).
          shouldDehydrateQuery: (q) => q.state.status === 'success' && q.queryKey[0] !== 'workout',
        },
      }}
    >
      <PrefsProvider>
        <AuthProvider>
          <WorkoutProvider>
            <FoodProvider>
              <GestureHandlerRootView style={{ flex: 1 }}>
                <Screens />
              </GestureHandlerRootView>
            </FoodProvider>
          </WorkoutProvider>
        </AuthProvider>
      </PrefsProvider>
    </PersistQueryClientProvider>
  );
}

/** A screen that breaks says so and can be opened again, instead of going blank. We get to know
    what broke (report.ts). */
export function ErrorBoundary({ error, retry }: ErrorBoundaryProps) {
  const { c } = useTheme();
  useEffect(() => {
    // A moment later: then it's known which screen this is.
    setTimeout(() => tellBroken(error), 300);
  }, [error]);
  return (
    <View
      style={{ flex: 1, justifyContent: 'center', gap: 16, padding: 24, backgroundColor: c.bg }}
    >
      <T kind="heading">This screen stopped working</T>
      <T muted>Your workout and your sets are safe. Try it again.</T>
      <Button title="Try again" onPress={() => void retry()} />
    </View>
  );
}

/** Every screen on its own: when one breaks, the top bar, the other tabs and the workout that's
    running stay. */
export const unstable_settings = { screenErrorBoundary: ErrorBoundary };

const MEMBERS = [
  '(tabs)',
  'session/[key]',
  'mix',
  'browse',
  'search',
  'exercise/[slug]',
  'train',
  'mine/index',
  'mine/[id]',
  'mine/history',
  'workout/[id]',
  'program/[slug]/index',
  'program/[slug]/day',
  'program/build',
  'coach/index',
  'coach/[slug]',
  'recipe/[slug]',
  'targets',
  'add-food',
  'progress',
  'account',
  'about',
  'sources',
  'feedback',
];
/** Nothing to go back to: the tabs swipe between themselves. */
const FIRST = new Set(['(tabs)', 'welcome']);
const PLAY_PAGE = 'https://play.google.com/store/apps/details?id=com.qiltsim.app';

/** `appStore`: the app's page in the App Store, from the server, which can still learn it when
    this version is too old to. */
function UpdateNeeded({ appStore }: { appStore?: string }) {
  const page = Platform.OS === 'ios' ? appStore : PLAY_PAGE;
  const { c } = useTheme();
  return (
    <View
      style={{ flex: 1, justifyContent: 'center', gap: 16, padding: 24, backgroundColor: c.bg }}
    >
      <T kind="title">Time to update</T>
      <T muted>This version of the app is too old to work with Qiltsim. Your workouts are safe.</T>
      {page ? (
        <Button title="Get the update" onPress={() => void Linking.openURL(page)} />
      ) : (
        <T muted>You’ll find the new one where you got this one.</T>
      )}
    </View>
  );
}

function Screens() {
  const { c, dark } = useTheme();
  const auth = useAuth();
  const prefs = usePrefs();
  const [fonts, fontError] = useFonts(FONTS);
  const ready = auth.ready && prefs.ready && (fonts || !!fontError);

  useEffect(() => {
    if (ready) void SplashScreen.hideAsync();
  }, [ready]);
  useEffect(() => {
    void SystemUI.setBackgroundColorAsync(c.bg);
  }, [c.bg]);

  const { weighInDay, set } = prefs;
  const router = useRouter();
  const path = usePathname();
  const segments = useSegments();
  useEffect(() => onScreen(segments.join('/') || 'index'), [segments]);
  useEffect(() => {
    if (!ready || !weighInDay) return;
    if (auth.signedIn) return whenReminderTapped(() => router.push('/progress'));
    // Signed out: the reminder was theirs.
    set({ weighInDay: 0 });
    void planWeighIn(null).catch(() => {});
  }, [ready, weighInDay, auth.signedIn, set, router]);

  useFreshApp();

  // The oldest version the server still talks to. No signal: nothing to say about it.
  const server = useVersion();
  const mine = Constants.expoConfig?.version ?? '';
  const old = !!mine && !!server.data && isOlder(mine, server.data.min_app_version);

  if (!ready) return null;
  if (old) return <UpdateNeeded appStore={server.data?.app_store} />;
  return (
    <>
      <StatusBar style={dark ? 'light' : 'dark'} />
      {path === '/welcome' ? null : <TopBar />}
      <Stack
        screenLayout={({ route, children }) =>
          FIRST.has(route.name) ? <>{children}</> : <SwipeBack>{children}</SwipeBack>
        }
        screenOptions={{ headerShown: false, contentStyle: { backgroundColor: c.bg } }}
      >
        <Stack.Protected guard={auth.signedIn} redirectTo="welcome">
          {MEMBERS.map((name) => (
            <Stack.Screen key={name} name={name} />
          ))}
        </Stack.Protected>
        <Stack.Protected guard={!auth.signedIn} redirectTo="(tabs)">
          <Stack.Screen name="welcome" />
        </Stack.Protected>
        <Stack.Screen name="sign-in" />
        <Stack.Screen name="register" />
        <Stack.Screen name="apple" />
        <Stack.Screen name="google" />
        <Stack.Screen name="+not-found" />
      </Stack>
    </>
  );
}
