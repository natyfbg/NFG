import { useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { asksForCode, usePublish } from '@/lib/coach';
import type { Publishing } from '@/lib/types';

import { LockCode } from './LockCode';
import { Button, Field, Segmented, Sheet, T } from './ui';

/** Only the admin gets here: one of his workouts, for everyone (backend/coach.py). */
export function PublishSheet(props: {
  open: boolean;
  onClose: () => void;
  id: string;
  title: string;
  start: Publishing;
}) {
  const { open, onClose, id, title, start } = props;
  const router = useRouter();
  const publish = usePublish();
  const [note, setNote] = useState(start.note);
  const [level, setLevel] = useState(start.level);
  const [place, setPlace] = useState(start.place);
  const [code, setCode] = useState('');
  const visit = (slug: string) => router.push({ pathname: '/coach/[slug]', params: { slug } });
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={start.slug ? 'Update it for everyone' : 'Publish for everyone'}
      footer={
        <Button
          title={`${start.slug ? 'Update' : 'Publish'} ${title}`}
          busy={publish.isPending}
          onPress={() =>
            publish.mutate(
              { id, note, level, place, code: asksForCode(publish.error) ? code : '' },
              {
                onSuccess: ({ workout }) => {
                  onClose();
                  visit(workout.slug);
                },
              },
            )
          }
        />
      }
    >
      <T kind="small" muted>
        Only you see this. {title} shows up on Train and on Home right away, in the app and on the
        website. You can take it back any time.
      </T>
      <Field
        tall
        multiline
        label="Your note"
        value={note}
        onChangeText={setNote}
        maxLength={start.note_max}
        placeholder="What it’s for and how it should feel, in a line or two"
        autoCapitalize="sentences"
        autoCorrect
      />
      <View style={{ gap: 6 }}>
        <T kind="label">For</T>
        <Segmented fit options={start.levels} value={level} onChange={setLevel} label="For" />
      </View>
      <View style={{ gap: 6 }}>
        <T kind="label">Where</T>
        <Segmented options={start.places} value={place} onChange={setPlace} label="Where" />
      </View>
      <LockCode error={publish.error} code={code} onChange={setCode} />
      {start.slug ? (
        <Button
          title="See what everyone sees"
          kind="quiet"
          onPress={() => {
            onClose();
            visit(start.slug);
          }}
        />
      ) : null}
    </Sheet>
  );
}
