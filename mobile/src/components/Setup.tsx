import { useState } from 'react';
import { View, ViewStyle } from 'react-native';

import { GOALS } from '@/art/library';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Env, ENVS, Level, LEVELS, usePrefs } from '@/lib/prefs';
import { radius, useTheme } from '@/lib/theme';

import { Button, Chip, IconButton, Segmented, Sheet, T } from './ui';

/** Your level, where you train and your goal. Saved on the phone, and to the account for
    members. */
export function useSetup() {
  const { level, env, goal, set } = usePrefs();
  const { me } = useAuth();
  const change = (next: { level?: Level; env?: Env; goal?: string }) => {
    set(next);
    if (me?.kind === 'member') api('/me/profile', { body: next }).catch(() => {});
  };
  return { level, env, goal, change };
}

export function Setup({ labels, goals }: { labels?: boolean; goals?: boolean }) {
  const { level, env, goal, change } = useSetup();
  return (
    <View style={{ gap: labels ? 16 : 8 }}>
      <View style={{ gap: 6 }}>
        {labels ? <T kind="label">Where you train</T> : null}
        <Segmented
          label="Where you train"
          options={ENVS}
          value={env}
          onChange={(v) => change({ env: v })}
        />
      </View>
      <View style={{ gap: 6 }}>
        {labels ? <T kind="label">Your level</T> : null}
        <Segmented
          label="Your level"
          options={LEVELS}
          value={level}
          onChange={(v) => change({ level: v })}
        />
      </View>
      {goals ? (
        <View style={{ gap: 6 }}>
          <T kind="label">Your goal</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {GOALS.map(([key, text]) => (
              <Chip
                key={key}
                label={text}
                on={key === goal}
                onPress={() => change({ goal: key })}
              />
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}

/** On Home until it's been answered or waved away, like on the website. */
export function SetupCard() {
  const { dark } = useTheme();
  const { asked, set } = usePrefs();
  const [open, setOpen] = useState(false);
  const done = () => {
    setOpen(false);
    set({ asked: true });
  };
  if (asked) return null;
  return (
    <View
      style={[s.card, { backgroundColor: dark ? 'rgba(255,255,255,.1)' : 'rgba(255,255,255,.55)' }]}
    >
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong">Make Qiltsim yours</T>
        <T kind="note" muted>
          Your level, where you train and your goal. Three taps.
        </T>
      </View>
      <Button title="Set up" kind="ink" small onPress={() => setOpen(true)} />
      <IconButton icon="x-lg" label="Not now" size={14} onPress={done} />
      <Sheet open={open} onClose={done} title="Make Qiltsim yours">
        <Setup labels goals />
        <Button title="Done" onPress={done} style={{ marginTop: 4 }} />
      </Sheet>
    </View>
  );
}

/** "Intermediate · Gym": opens the choice where a screen has no room for it. */
export function SetupButton(props: {
  levelOnly?: boolean;
  /** What the page shows instead of theirs (a shared link), until they've been in here. */
  sent?: { level: string; env: string };
  onDone?: () => void;
}) {
  const { levelOnly, sent, onDone } = props;
  const prefs = usePrefs();
  const { level, env } = sent ?? prefs;
  const [open, setOpen] = useState(false);
  const close = () => {
    setOpen(false);
    onDone?.();
  };
  const name = LEVELS.find(([k]) => k === level)?.[1] ?? '';
  const place = ENVS.find(([k]) => k === env)?.[1];
  return (
    <>
      <Button
        title={levelOnly ? name : `${name} · ${place}`}
        label={`Change level${levelOnly ? '' : ' and place'}: ${name}${levelOnly ? '' : `, ${place}`}`}
        kind="line"
        small
        opens
        onPress={() => setOpen(true)}
      />
      <Sheet open={open} onClose={close} title={levelOnly ? 'Your level' : 'Level and place'}>
        <Setup labels />
        <Button title="Done" onPress={close} style={{ marginTop: 4 }} />
      </Sheet>
    </>
  );
}

const s = {
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingLeft: 16,
    paddingRight: 6,
    paddingVertical: 14,
    borderRadius: radius.lg,
  } as ViewStyle,
};
