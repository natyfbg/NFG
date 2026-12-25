import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import {
  alertsOnTime,
  alertsPossible,
  askOnTime,
  planRestAlert,
  planWeighIn,
  turnOnAlerts,
} from '@/lib/alerts';
import { usePrefs } from '@/lib/prefs';
import { useTheme } from '@/lib/theme';
import type { Rest } from '@/lib/workout';

import { Button, Card, Segmented, Sheet, T } from './ui';

const ASKED = 'qiltsim.rest-alert-asked';

function Refused({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title="Notifications are off">
      <T muted>
        This phone doesn’t let Qiltsim send notifications. You can allow them in its settings.
      </T>
      <Button
        title="Open settings"
        onPress={() => {
          onClose();
          void Linking.openSettings();
        }}
      />
      <Button title="Not now" kind="line" onPress={onClose} />
    </Sheet>
  );
}

/** The two steps of turning it on: the phone's permission, then (Android) exact alarms,
    without which the alert can come minutes late. */
function useTurnOn(done?: () => void) {
  const { set } = usePrefs();
  const [step, setStep] = useState<'' | 'refused' | 'exact'>('');
  const start = async () => {
    if (!(await turnOnAlerts())) return setStep('refused');
    set({ restAlerts: true });
    done?.();
    if (!(await alertsOnTime())) setStep('exact');
  };
  const sheet = (
    <>
      <Refused open={step === 'refused'} onClose={() => setStep('')} />
      <Sheet open={step === 'exact'} onClose={() => setStep('')} title="One more thing">
        <T muted>
          Android can hold alerts back to save battery. Allow alarms for Qiltsim and they come right
          when rest ends.
        </T>
        <Button
          title="Allow alarms"
          onPress={() => {
            setStep('');
            void askOnTime();
          }}
        />
        <Button title="Not now" kind="line" onPress={() => setStep('')} />
      </Sheet>
    </>
  );
  return { start, sheet };
}

/** Under the rest timer, until they've said yes or no once. */
export function RestAlertOffer({ rest }: { rest: Rest }) {
  const { c } = useTheme();
  const { restAlerts } = usePrefs();
  const [asked, setAsked] = useState(true);
  useEffect(() => {
    AsyncStorage.getItem(ASKED).then(
      (v) => setAsked(!!v),
      () => {},
    );
  }, []);
  const answer = () => {
    setAsked(true);
    AsyncStorage.setItem(ASKED, '1').catch(() => {});
  };
  const { start, sheet } = useTurnOn(() => void planRestAlert(rest.endsAt));
  if (!alertsPossible) return null;
  return (
    <>
      {asked || restAlerts ? null : (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16, minHeight: 36 }}>
          <T kind="small" muted style={{ flex: 1 }}>
            Get an alert when the phone is locked?
          </T>
          <Pressable
            accessibilityRole="button"
            hitSlop={10}
            onPress={() => {
              answer();
              void start();
            }}
          >
            <T kind="label" color={c.goldText}>
              Turn on
            </T>
          </Pressable>
          <Pressable accessibilityRole="button" hitSlop={10} onPress={answer}>
            <T kind="label" muted>
              No
            </T>
          </Pressable>
        </View>
      )}
      {sheet}
    </>
  );
}

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const NAMES = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const OFF_ON: ['off' | 'on', string][] = [
  ['off', 'Off'],
  ['on', 'On'],
];

/** Both on the Account page: the alert when rest ends, and the weekly weigh-in. */
export function AlertSettings() {
  const { restAlerts, weighInDay, set } = usePrefs();
  const { start, sheet } = useTurnOn();
  const [refused, setRefused] = useState(false);
  if (!alertsPossible) return null;
  const weekly = async (day: number) => {
    const fine = await planWeighIn(day || null).catch(() => false);
    if (fine) set({ weighInDay: day });
    else setRefused(true);
  };
  return (
    <Card style={{ gap: 16 }}>
      <View style={{ gap: 6 }}>
        <T kind="label">Alert when rest ends</T>
        <Segmented
          label="Alert when rest ends"
          options={OFF_ON}
          value={restAlerts ? 'on' : 'off'}
          onChange={(v) => {
            if (v === 'on') void start();
            else {
              set({ restAlerts: false });
              void planRestAlert(null);
            }
          }}
        />
        <T kind="small" muted>
          For when the phone is locked or you’re in another app.
        </T>
      </View>
      <View style={{ gap: 6 }}>
        <T kind="label">Weekly weigh-in reminder</T>
        <Segmented
          label="Weekly weigh-in reminder"
          options={OFF_ON}
          value={weighInDay ? 'on' : 'off'}
          onChange={(v) => void weekly(v === 'on' ? weighInDay || 1 : 0)}
        />
        {weighInDay ? (
          <>
            <Segmented
              label="Which day"
              options={DAYS.map((d, i): [string, string] => [String(i + 1), d])}
              value={String(weighInDay)}
              onChange={(d) => void weekly(Number(d))}
            />
            <T kind="small" muted>
              {NAMES[weighInDay - 1]} at 8 in the morning.
            </T>
          </>
        ) : null}
      </View>
      {sheet}
      <Refused open={refused} onClose={() => setRefused(false)} />
    </Card>
  );
}
