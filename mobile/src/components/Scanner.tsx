import { CameraView, useCameraPermissions } from 'expo-camera';
import { useEffect, useRef, useState } from 'react';
import { Linking, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BAR } from '@/lib/theme';
import { buzz } from '@/lib/workout';

import { Modal } from './Modal';
import { Button, IconButton, T } from './ui';

type Props = {
  onClose: () => void;
  onCode: (code: string, type: string) => void;
};

/** The camera, reading the barcode on a pack. Nothing it sees is kept or sent, only the
    digits. Shown only while scanning, so the camera is off the rest of the time. */
export function Scanner({ onClose, onCode }: Props) {
  const edge = useSafeAreaInsets();
  const [allowed, ask] = useCameraPermissions();
  const [light, setLight] = useState(false);
  // The camera reports the same code many times a second.
  const read = useRef(false);
  const canAsk = !!allowed && !allowed.granted && allowed.canAskAgain;
  useEffect(() => {
    if (canAsk) void ask();
  }, [canAsk, ask]);

  return (
    <Modal visible animationType="slide" onRequestClose={onClose} statusBarTranslucent>
      <View style={{ flex: 1, backgroundColor: '#101112' }}>
        {allowed?.granted ? (
          <CameraView
            style={StyleSheet.absoluteFill}
            facing="back"
            enableTorch={light}
            barcodeScannerSettings={{ barcodeTypes: ['ean13', 'ean8', 'upc_a', 'upc_e'] }}
            onBarcodeScanned={({ data, type }) => {
              if (read.current || !data) return;
              read.current = true;
              buzz('done');
              onCode(data, type);
            }}
          />
        ) : null}
        <View
          style={{
            flexDirection: 'row',
            justifyContent: 'space-between',
            paddingTop: edge.top + 8,
            paddingHorizontal: 12,
          }}
        >
          <IconButton icon="x-lg" label="Close" color="#fff" bg={SHADE} onPress={onClose} />
          {allowed?.granted ? (
            <IconButton
              icon="lightbulb"
              label={light ? 'Light off' : 'Light on'}
              color={light ? '#171714' : '#fff'}
              bg={light ? BAR.mark : SHADE}
              onPress={() => setLight(!light)}
            />
          ) : null}
        </View>
        <View style={{ flex: 1, justifyContent: 'center', padding: 32 }}>
          {allowed?.granted ? (
            <View style={frame} pointerEvents="none" />
          ) : allowed && !canAsk ? (
            <View style={{ gap: 14 }}>
              <T kind="heading" color="#fff">
                The camera is off for Qiltsim
              </T>
              <T color="#d9d8d2">
                It’s only used to read barcodes, and no picture is kept or sent. You can allow it in
                the phone’s settings.
              </T>
              <Button title="Open settings" onPress={() => void Linking.openSettings()} />
            </View>
          ) : null}
        </View>
        {allowed?.granted ? (
          <T
            kind="strong"
            color="#fff"
            style={{ textAlign: 'center', padding: 20, paddingBottom: edge.bottom + 36 }}
          >
            Hold the barcode inside the frame
          </T>
        ) : null}
      </View>
    </Modal>
  );
}

const SHADE = 'rgba(0,0,0,.45)';
const frame = {
  height: 170,
  borderRadius: 20,
  borderWidth: 3,
  borderColor: BAR.mark,
} as const;
