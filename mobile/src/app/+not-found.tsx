/* A link to something that isn't in the app (any more). Without this, Expo shows its own page. */
import { useRouter } from 'expo-router';

import { Button, Page, T } from '@/components/ui';

export default function NotFound() {
  const router = useRouter();
  return (
    <Page>
      <T kind="title">That page isn’t here</T>
      <T muted>The link may be old. Everything else is where you left it.</T>
      <Button title="Go to Home" onPress={() => router.replace('/')} />
    </Page>
  );
}
