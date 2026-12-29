import { useEffect, useState } from 'react';
import { Modal as PhoneModal, type ModalProps, Platform } from 'react-native';

const ONE_AT_A_TIME = Platform.OS === 'ios';
const SLIDE = 500; // ms until one that closes has left the screen
let closedAt = 0;

/** React Native's Modal, for every sheet and pop-up here. An iPhone shows one at a time: one
    that opens while another is still sliding away never appears (scan a barcode, and the sheet
    with the food is lost). There it waits for its turn; anywhere else it opens right away. */
export function Modal({ visible = true, ...rest }: ModalProps) {
  const [turn, setTurn] = useState(false);
  useEffect(() => {
    if (!ONE_AT_A_TIME || !visible) return;
    const timer = setTimeout(() => setTurn(true), Math.max(0, closedAt + SLIDE - Date.now()));
    // One that closes says so before the next one asks: React cleans up first.
    return () => {
      clearTimeout(timer);
      setTurn(false);
      closedAt = Date.now();
    };
  }, [visible]);
  return <PhoneModal {...rest} visible={visible && (turn || !ONE_AT_A_TIME)} />;
}
