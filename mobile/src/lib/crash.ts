/* What the app says when something breaks: what, where in the code, and on which screen. Never
   who: no account, no phone id, and an error's words are cleaned before they leave the phone
   (backend/crashes.py cleans them again, and turns them into one email to us). */

export type Crash = { error: string; where: string; screen: string; closed?: boolean };

/** An error's words, without addresses, what's after a ? in a link, and long ids. */
export const withoutNames = (text: string) =>
  text
    .replace(/[^\s@"'<>(]+@[^\s@"'<>)]+\.\w+/g, '(email)')
    .replace(/(https?:\/\/[^\s?#"')]+)[?#][^\s"')]*/g, '$1')
    .replace(/\b[0-9a-f]{20,}\b|\b[\w-]{32,}\b/gi, '(id)');

/** The first lines of a stack: only those that say where ("at …"), because the others repeat the
    error's own words, and without the long path of the file. */
function firstLines(stack: string, most = 8): string {
  return stack
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.startsWith('at '))
    .slice(0, most)
    .map((line) => line.replace(/\(?(?:address at )?\S*\/([^/\s]+?)\)?$/, '($1)').slice(0, 140))
    .join('\n');
}

export function whatBroke(error: unknown, screen: string, closed = false): Crash {
  const e = error instanceof Error ? error : new Error(String(error));
  return {
    error: withoutNames(`${e.name}: ${e.message}`).slice(0, 300),
    where: firstLines(e.stack ?? ''),
    screen: screen.slice(0, 80),
    ...(closed ? { closed: true } : {}),
  };
}

/** The same thing breaking again, so one phone doesn't say it over and over. */
export const sameCrash = (a: Crash, b: Crash) => a.error === b.error && a.screen === b.screen;
