import { ReactNode } from 'react';
import { Platform, Share, View } from 'react-native';

import { SITE } from '@/lib/api';

import { IconButton, RoundButton } from './ui';

/** Opens the phone's own sheet with a link to the website: it opens on any phone, with or
    without the app, and comes with a picture (backend/share_cards.py). */
export const share = (path: string) =>
  // An iPhone shows the picture in its sheet when it gets a link, not a text with one in it.
  Share.share(Platform.OS === 'ios' ? { url: SITE + path } : { message: SITE + path }).catch(
    () => null,
  );

export const ShareButton = ({ path, round }: { path: string; round?: boolean }) => {
  const Shown = round ? RoundButton : IconButton;
  return <Shown icon="box-arrow-up" label="Share" size={20} onPress={() => void share(path)} />;
};

/** Share and the heart, at the right of a page's name. */
export const ShareAnd = ({ path, children }: { path: string; children: ReactNode }) => (
  <View style={{ flexDirection: 'row', marginRight: -8 }}>
    <ShareButton path={path} />
    {children}
  </View>
);
