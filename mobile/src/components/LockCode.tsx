import { asksForCode } from '@/lib/coach';
import { useTheme } from '@/lib/theme';

import { Field, T } from './ui';

/** The second lock on Admin (backend/second_lock.py): a phone gives the code once a month,
    when the server asks for it. Shows any other error as it is. */
export function LockCode(props: {
  error: Error | null;
  code: string;
  onChange: (code: string) => void;
}) {
  const { error, code, onChange } = props;
  const { c } = useTheme();
  if (!error) return null;
  if (!asksForCode(error)) {
    return (
      <T kind="small" color={c.danger}>
        {error.message}
      </T>
    );
  }
  return (
    <Field
      label="Code from your authenticator app"
      value={code}
      onChangeText={onChange}
      error={error.message}
      keyboardType="number-pad"
      autoComplete="one-time-code"
      maxLength={7}
      autoFocus
    />
  );
}
