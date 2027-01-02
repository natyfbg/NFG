import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View, ViewStyle } from 'react-native';

import { ExerciseRow, Rows } from '@/components/ExerciseRow';
import { Heart } from '@/components/Heart';
import { LockCode } from '@/components/LockCode';
import { MakeOwn } from '@/components/MakeOwn';
import { Drawn, Pill } from '@/components/Poster';
import { ShareButton } from '@/components/ShareButton';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Page, Sheet, T, Title, Waiting } from '@/components/ui';
import { asksForCode, coachQuery, useTakeBack } from '@/lib/coach';
import { Colors, useStyles } from '@/lib/theme';

/** One of the coach's workouts: what it's for, what's in it, Start. */
export default function CoachWorkoutPage() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const s = useStyles(make);
  const router = useRouter();
  const { data, error, refetch } = useQuery(coachQuery(slug));
  const off = useTakeBack();
  const [asking, setAsking] = useState(false);
  const [code, setCode] = useState('');
  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  return (
    <>
      <Page
        color={data.color}
        footer={
          <StartWorkout
            from={{ from: 'coach', slug }}
            trainKey={data.train_key}
            beside={
              <>
                <Heart
                  round
                  workout={{
                    ...{ kind: 'coach', slug, title: data.title, color: data.color, drawing: '' },
                    text: `Coach ${data.by} · ${data.minutes} min`,
                    picture: data.picture,
                    ...{ train_key: data.train_key, start: { from: 'coach', slug } },
                  }}
                />
                <ShareButton round path={`/coach/${slug}`} />
              </>
            }
          />
        }
        top={
          <View style={s.top}>
            <View style={{ flex: 1, gap: 10 }}>
              <Title>{data.title}</Title>
              <View style={s.pills}>
                <Pill label={data.day} />
                {data.minutes ? <Pill label={`${data.minutes} min`} /> : null}
                <Pill label={`${data.level} · ${data.place}`} />
              </View>
            </View>
            {data.picture_big ? (
              <Drawn path={data.picture_big} width={122} height={140} style={s.picture} />
            ) : null}
          </View>
        }
      >
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={s.face}>
            <T kind="strong" style={s.letter}>
              {data.by[0]}
            </T>
          </View>
          <View style={{ flex: 1 }}>
            <T kind="strong">Coach {data.by}</T>
            {data.note ? (
              <T kind="small" muted>
                {data.note}
              </T>
            ) : null}
          </View>
        </View>
        <Rows>
          {data.items.map((item, i) => (
            <ExerciseRow key={item.key} item={item} n={i + 1} first={!i} color={data.color} />
          ))}
        </Rows>
        <T kind="small" muted>
          No machine for one of these? Tap Swap on it once you’ve started.
        </T>
        <MakeOwn from={{ from: 'coach', slug }} />
        {data.admin ? (
          <View style={s.admin}>
            <T kind="strong">Only you see this</T>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
              {data.saved_id ? (
                <Button
                  title="Change it"
                  icon="pencil"
                  kind="line"
                  small
                  onPress={() =>
                    router.push({ pathname: '/mine/[id]', params: { id: data.saved_id } })
                  }
                />
              ) : null}
              <Button title="Take it back" kind="line" small onPress={() => setAsking(true)} />
            </View>
          </View>
        ) : null}
      </Page>
      <Sheet open={asking} onClose={() => setAsking(false)} title="Take it back?">
        <T muted>
          It leaves the app and the website for everyone. Your own copy stays, so you can publish it
          again.
        </T>
        <LockCode error={off.error} code={code} onChange={setCode} />
        <Button
          title="Take it back"
          kind="danger"
          busy={off.isPending}
          onPress={() =>
            off.mutate(
              { slug, code: asksForCode(off.error) ? code : '' },
              {
                onSuccess: () => {
                  setAsking(false);
                  router.dismissTo('/programs');
                },
              },
            )
          }
        />
        <Button title="Leave it up" kind="line" onPress={() => setAsking(false)} />
      </Sheet>
    </>
  );
}

const make = (c: Colors) => ({
  top: { flexDirection: 'row', alignItems: 'flex-end', gap: 4 } as ViewStyle,
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 } as ViewStyle,
  picture: { marginRight: -6, marginVertical: -4 } as ViewStyle,
  face: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.ink,
  } as ViewStyle,
  letter: { color: c.onInk },
  admin: {
    gap: 10,
    padding: 16,
    borderRadius: 18,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: c.borderStrong,
  } as ViewStyle,
});
