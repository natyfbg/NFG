import { useMutation } from '@tanstack/react-query';
import Constants from 'expo-constants';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking, Platform, Pressable, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { Button, Card, Chip, Empty, Field, Page, T } from '@/components/ui';
import { api, SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useTheme } from '@/lib/theme';

/** The same as on the website (backend/feedback.py). */
const TOPICS = [
  ['workouts', 'Workouts'],
  ['exercises', 'Exercises'],
  ['programs', 'Programs'],
  ['nutrition', 'Recipes & macros'],
  ['bug', 'Something’s broken'],
  ['idea', 'An idea'],
];
const WORDS = ['Poor', 'Not great', 'OK', 'Good', 'Love it'];
const android = Platform.OS === 'android' ? Platform.constants.Release : '';
const SYSTEM = android ? `Android ${android}` : `iOS ${String(Platform.Version)}`;

export default function Feedback() {
  const { c } = useTheme();
  const router = useRouter();
  const { me } = useAuth();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const [stars, setStars] = useState(0);
  const [topic, setTopic] = useState('');
  const [message, setMessage] = useState('');
  const [email, setEmail] = useState(me?.email ?? '');
  const [quote, setQuote] = useState(false);
  const send = useMutation({
    mutationFn: () =>
      api('/feedback', {
        body: {
          message,
          topic,
          email,
          rating: stars,
          name: me?.username,
          may_share: quote ? 1 : 0,
          screen: from,
          version: Constants.expoConfig?.version,
          system: SYSTEM,
        },
      }),
  });

  if (send.isSuccess) {
    return (
      <Page>
        <Empty
          title="Thanks for the feedback"
          text="It goes straight to the person building Qiltsim. If you left your email, you may hear back."
        >
          <Button
            title="Back to Qiltsim"
            onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))}
          />
        </Empty>
      </Page>
    );
  }
  return (
    <Page
      top={
        <View style={{ gap: 6 }}>
          <T kind="title" accessibilityRole="header">
            How’s Qiltsim working for you?
          </T>
          <T muted>What you like, what’s confusing, what’s missing. Every note gets read.</T>
        </View>
      }
    >
      <Card style={{ gap: 16 }}>
        <View style={{ gap: 6 }}>
          <T kind="label">Your rating (optional)</T>
          <View
            style={{ flexDirection: 'row', alignItems: 'center' }}
            accessibilityRole="radiogroup"
          >
            {WORDS.map((word, i) => (
              <Pressable
                key={word}
                accessibilityRole="radio"
                accessibilityState={{ checked: stars === i + 1 }}
                accessibilityLabel={`${i + 1} of 5, ${word}`}
                onPress={() => setStars(stars === i + 1 ? 0 : i + 1)}
                style={{ paddingVertical: 8, paddingRight: 10 }}
              >
                <Icon name="star-fill" size={28} color={i < stars ? c.gold : c.borderStrong} />
              </Pressable>
            ))}
            <T kind="small" muted style={{ flex: 1 }} numberOfLines={1}>
              {stars ? WORDS[stars - 1] : ''}
            </T>
          </View>
        </View>
        <View style={{ gap: 8 }}>
          <T kind="label">About (optional)</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {TOPICS.map(([key, label]) => (
              <Chip
                key={key}
                label={label}
                on={topic === key}
                onPress={() => setTopic(topic === key ? '' : key)}
              />
            ))}
          </View>
        </View>
        <Field
          label="Your feedback"
          value={message}
          onChangeText={setMessage}
          placeholder="What’s working, what isn’t, what you’d add"
          multiline
          maxLength={3000}
          autoCapitalize="sentences"
          autoCorrect
          textAlignVertical="top"
          tall
        />
        <Field
          label="Email (for a reply)"
          value={email}
          onChangeText={setEmail}
          autoComplete="email"
          keyboardType="email-address"
        />
        <Pressable
          accessibilityRole="checkbox"
          accessibilityState={{ checked: quote }}
          onPress={() => setQuote(!quote)}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 44 }}
        >
          <View
            style={{
              width: 24,
              height: 24,
              borderRadius: 7,
              borderWidth: 1.5,
              borderColor: quote ? c.gold : c.borderStrong,
              backgroundColor: quote ? c.gold : 'transparent',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {quote ? <Icon name="check-lg" size={14} color={c.onGold} /> : null}
          </View>
          <T kind="small" style={{ flex: 1 }}>
            Qiltsim may quote this on the website (first name only)
          </T>
        </Pressable>
        {send.error ? (
          <T kind="small" color={c.danger} accessibilityLiveRegion="polite">
            {send.error.message}
          </T>
        ) : null}
        <Button
          title="Send feedback"
          busy={send.isPending}
          disabled={message.trim().length < 3}
          onPress={() => send.mutate()}
        />
      </Card>
      <T kind="note" muted>
        We also note the page you came from and your type of phone, to help fix problems.{' '}
        <T
          kind="note"
          color={c.goldText}
          accessibilityRole="link"
          onPress={() => void Linking.openURL(`${SITE}/privacy`)}
        >
          Privacy
        </T>
      </T>
    </Page>
  );
}
