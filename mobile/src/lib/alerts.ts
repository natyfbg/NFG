/* "Rest is over" as a notification, for when the phone is locked or in another app. Made
   on the phone itself (nothing is sent from a server). Off until someone turns it on. */
import type * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

const CHANNEL = 'rest';
let kit: typeof Notifications | null = null;
let planned: string | null = null;
let turn = 0;

export const alertsPossible = Platform.OS !== 'web';

/** Loaded only when it's used: it asks nothing of people who never turn it on. */
function load(): typeof Notifications {
  if (!kit) {
    kit = require('expo-notifications') as typeof Notifications;
    // With the app open, the rest bar and the buzz already say it.
    kit.setNotificationHandler({
      handleNotification: async () => ({
        shouldShowBanner: false,
        shouldShowList: false,
        shouldPlaySound: false,
        shouldSetBadge: false,
      }),
    });
  }
  return kit;
}

/** Asks the phone for permission. False if it said no. */
export async function turnOnAlerts(): Promise<boolean> {
  if (!alertsPossible) return false;
  const n = load();
  if (Platform.OS === 'android') {
    await n.setNotificationChannelAsync(CHANNEL, {
      name: 'Rest timer',
      importance: n.AndroidImportance.HIGH,
      vibrationPattern: [0, 250, 150, 250],
    });
  }
  const { granted } = await n.requestPermissionsAsync();
  return granted;
}

/** Android may hold a notification back for minutes unless exact alarms are allowed. */
export async function alertsOnTime(): Promise<boolean> {
  if (Platform.OS !== 'android') return true;
  return (await load().getExactAlarmPermissionsAsync()).granted;
}

export async function askOnTime(): Promise<void> {
  if (Platform.OS === 'android') await load().requestExactAlarmPermissionsAsync();
}

/** Plan the alert for this moment, or none. Replaces the one planned before. */
export async function planRestAlert(endsAt: number | null): Promise<void> {
  if (!alertsPossible || (!kit && endsAt === null)) return;
  const mine = ++turn;
  try {
    const n = load();
    if (planned) await n.cancelScheduledNotificationAsync(planned);
    planned = null;
    if (endsAt === null || endsAt <= Date.now() || mine !== turn) return;
    const id = await n.scheduleNotificationAsync({
      content: { title: 'Rest is over', body: 'Time for your next set.', sound: true },
      trigger: {
        type: n.SchedulableTriggerInputTypes.DATE,
        date: endsAt,
        channelId: CHANNEL,
      },
    });
    if (mine === turn) planned = id;
    else await n.cancelScheduledNotificationAsync(id);
  } catch {
    // No alert is never worth a broken workout.
  }
}
