import { Linking, Pressable, View } from 'react-native';

import { CARE, CARE_TITLE, LEAD, SOURCES, TITLE } from '@/art/sources';
import { Card, Page, T, Title } from '@/components/ui';
import { useTheme } from '@/lib/theme';

/** What our numbers are based on. The website has the same page (templates/sources.html), and
    the words of both are in backend/sources.py. Apple wants these inside the app, easy to
    find (App Review Guideline 1.4.1). */
export default function Sources() {
  const { c } = useTheme();
  return (
    <Page
      top={
        <View style={{ gap: 6 }}>
          <Title>{TITLE}</Title>
          <T muted>{LEAD}</T>
        </View>
      }
    >
      <Card style={{ gap: 6 }}>
        <T kind="heading">{CARE_TITLE}</T>
        <T kind="small" muted>
          {CARE}
        </T>
      </Card>
      {SOURCES.map((section) => (
        <View key={section.title} style={{ gap: 14 }}>
          <T kind="heading" accessibilityRole="header" style={{ marginTop: 6 }}>
            {section.title}
          </T>
          {section.items.map((item) => (
            <View key={item.title} style={{ gap: 2 }}>
              <T kind="strong">{item.title}</T>
              <T kind="small" muted>
                {item.text}
              </T>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 18 }}>
                {item.links.map((link) => (
                  <Pressable
                    key={link.url}
                    accessibilityRole="link"
                    onPress={() => void Linking.openURL(link.url)}
                    style={({ pressed }) => [
                      { minHeight: 40, justifyContent: 'center' },
                      pressed && { opacity: 0.5 },
                    ]}
                  >
                    <T kind="label" color={c.goldText} style={{ textDecorationLine: 'underline' }}>
                      {link.name}
                    </T>
                  </Pressable>
                ))}
              </View>
            </View>
          ))}
        </View>
      ))}
    </Page>
  );
}
