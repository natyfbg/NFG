import { Inter_500Medium } from '@expo-google-fonts/inter/500Medium';
import { Inter_600SemiBold } from '@expo-google-fonts/inter/600SemiBold';
import { Inter_700Bold } from '@expo-google-fonts/inter/700Bold';
import { Inter_800ExtraBold } from '@expo-google-fonts/inter/800ExtraBold';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import { QueryClient, useQuery } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import Constants from 'expo-constants';
import { useFonts } from 'expo-font';
import { type ErrorBoundaryProps, Stack, useRouter } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { Linking, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { SwipeBack } from '@/components/SwipeBack';
import { Button, T } from '@/components/ui';
import { planWeighIn, whenReminderTapped } from '@/lib/alerts';
import { api, ApiError } from '@/lib/api';
import { AuthProvider, useAuth } from '@/lib/auth';
import { FoodProvider } from '@/lib/food';
import { isOlder } from '@/lib/outbox';
import { PrefsProvider, usePrefs } from '@/lib/prefs';
import { font, useTheme } from '@/lib/theme';
import { WorkoutProvider } from '@/lib/workout';

void SplashScreen.preventAutoHideAsync();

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

/** A screen that breaks says so and can be opened again, instead of going blank. */
export function ErrorBoundary({ retry }: ErrorBoundaryProps) {
  const { c } = useTheme();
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

/** Nothing to go back to: the tabs swipe between themselves. */
const FIRST = new Set(['(tabs)', 'welcome']);
const STORE_PAGE = 'https://play.google.com/store/apps/details?id=com.qiltsim.app';

function UpdateNeeded() {
  const { c } = useTheme();
  return (
    <View
      style={{ flex: 1, justifyContent: 'center', gap: 16, padding: 24, backgroundColor: c.bg }}
    >
      <T kind="title">Time to update</T>
      <T muted>This version of the app is too old to work with Qiltsim. Your workouts are safe.</T>
      <Button title="Get the update" onPress={() => void Linking.openURL(STORE_PAGE)} />
    </View>
  );
}

function Screens() {
  const { c, dark } = useTheme();
  const auth = useAuth();
  const prefs = usePrefs();
  const [fonts, fontError] = useFonts({
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
    Inter_800ExtraBold,
  });
  const ready = auth.ready && prefs.ready && (fonts || !!fontError);

  useEffect(() => {
    if (ready) void SplashScreen.hideAsync();
  }, [ready]);
  useEffect(() => {
    void SystemUI.setBackgroundColorAsync(c.bg);
  }, [c.bg]);

  const { weighInDay, set } = prefs;
  const router = useRouter();
  useEffect(() => {
    if (!ready || !weighInDay) return;
    if (auth.signedIn) return whenReminderTapped(() => router.push('/progress'));
    // Signed out: the reminder was theirs.
    set({ weighInDay: 0 });
    void planWeighIn(null).catch(() => {});
  }, [ready, weighInDay, auth.signedIn, set, router]);

  // The oldest version the server still talks to. No signal: nothing to say about it.
  const server = useQuery({
    queryKey: ['version'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<{ min_app_version: string }>(''),
  });
  const mine = Constants.expoConfig?.version ?? '';
  const old = !!mine && !!server.data && isOlder(mine, server.data.min_app_version);

  if (!ready) return null;
  if (old) return <UpdateNeeded />;
  return (
    <>
      <StatusBar style={dark ? 'light' : 'dark'} />
      <Stack
        screenLayout={({ route, children }) =>
          FIRST.has(route.name) ? <>{children}</> : <SwipeBack>{children}</SwipeBack>
        }
        screenOptions={{
          title: '',
          headerStyle: { backgroundColor: c.bg },
          headerTintColor: c.text,
          headerTitleStyle: { fontFamily: font.bold, fontSize: 17 },
          headerShadowVisible: false,
          headerBackButtonDisplayMode: 'minimal',
          contentStyle: { backgroundColor: c.bg },
        }}
      >
        <Stack.Protected guard={auth.signedIn} redirectTo="welcome">
          <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
          <Stack.Screen name="session/[key]" />
          <Stack.Screen name="mix" options={{ title: 'Muscle Mixer' }} />
          <Stack.Screen name="browse" options={{ title: 'Browse exercises' }} />
          <Stack.Screen name="exercise/[slug]" />
          <Stack.Screen name="train" options={{ headerShown: false }} />
          <Stack.Screen name="mine/index" options={{ title: 'My workouts' }} />
          <Stack.Screen name="mine/[id]" />
          <Stack.Screen name="workout/[id]" options={{ title: 'Workout' }} />
          <Stack.Screen name="program/[slug]/index" />
          <Stack.Screen name="program/[slug]/day" />
          <Stack.Screen name="recipe/[slug]" />
          <Stack.Screen name="targets" options={{ title: 'Your targets' }} />
          <Stack.Screen name="add-food" options={{ title: 'Add food' }} />
          <Stack.Screen name="progress" options={{ title: 'Progress' }} />
          <Stack.Screen name="account" options={{ title: 'Account' }} />
        </Stack.Protected>
        <Stack.Protected guard={!auth.signedIn} redirectTo="(tabs)">
          <Stack.Screen name="welcome" options={{ headerShown: false }} />
        </Stack.Protected>
        <Stack.Screen name="sign-in" options={{ title: 'Sign in' }} />
        <Stack.Screen name="register" options={{ title: 'Create account' }} />
      </Stack>
    </>
  );
}
