import { Inter_500Medium } from '@expo-google-fonts/inter/500Medium';
import { Inter_600SemiBold } from '@expo-google-fonts/inter/600SemiBold';
import { Inter_700Bold } from '@expo-google-fonts/inter/700Bold';
import { Inter_800ExtraBold } from '@expo-google-fonts/inter/800ExtraBold';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import { QueryClient } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { useFonts } from 'expo-font';
import { type ErrorBoundaryProps, Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { View } from 'react-native';

import { Button, T } from '@/components/ui';
import { ApiError } from '@/lib/api';
import { AuthProvider, useAuth } from '@/lib/auth';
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
const persister = createAsyncStoragePersister({ storage: AsyncStorage, key: 'qiltsim.cache' });

export default function RootLayout() {
  return (
    <PersistQueryClientProvider
      client={queries}
      persistOptions={{ persister, maxAge: WEEK, buster: '1' }}
    >
      <PrefsProvider>
        <AuthProvider>
          <WorkoutProvider>
            <Screens />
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

  if (!ready) return null;
  return (
    <>
      <StatusBar style={dark ? 'light' : 'dark'} />
      <Stack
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
          <Stack.Screen name="exercise/[slug]" />
          <Stack.Screen name="train" options={{ headerShown: false }} />
          <Stack.Screen name="workout/[id]" options={{ title: 'Workout' }} />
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
