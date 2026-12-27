/* Charts drawn on the phone. One line of words above says what's under your finger: tap or
   slide along the chart to move it; until then it's the latest. */
import { ReactNode, useState } from 'react';
import { GestureResponderEvent, View } from 'react-native';
import Svg, { Circle, Line, Path, Text as SvgText } from 'react-native-svg';

import { evenly, fitting, nearest, type Scale, scale } from '@/lib/chart';
import { CHART, font, useTheme } from '@/lib/theme';

import { OwnSwipe } from './SwipeBack';
import { T } from './ui';

const TOP = 10;
const BOTTOM = 24;
const RIGHT = 8;
const SIZE = 11;

type FrameProps = {
  height: number;
  range: Scale;
  tick: (v: number) => string;
  at: number[];
  /** Room at both ends, so the first and last bars fit. */
  inset?: number;
  /** For screen readers: what the chart shows. */
  label: string;
  readout: (i: number) => string;
  /** Words under the chart: how far along, and which end of the word goes there. */
  under: { at: number; text: string; anchor?: 'start' | 'middle' | 'end' }[];
  children: (box: Box, picked: number) => ReactNode;
};
type Box = { x: (at: number) => number; y: (v: number) => number; base: number; wide: number };

function Frame(props: FrameProps) {
  const { c } = useTheme();
  const [width, setWidth] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const { range, height, at, tick, inset = 0 } = props;
  const now = picked !== null && picked < at.length ? picked : at.length - 1;
  const left = Math.max(...range.ticks.map((t) => tick(t).length)) * 6.6 + 8;
  const wide = Math.max(1, width - left - RIGHT - 2 * inset);
  const base = height - BOTTOM;
  const box: Box = {
    x: (a) => left + inset + a * wide,
    y: (v) => base - ((v - range.lo) / (range.hi - range.lo)) * (base - TOP),
    base,
    wide,
  };
  const pick = (e: GestureResponderEvent) =>
    setPicked(nearest(at, (e.nativeEvent.locationX - left - inset) / wide));
  const words = { fill: c.muted, fontSize: SIZE, fontFamily: font.semi };
  return (
    <View style={{ gap: 6 }}>
      <T kind="small" muted accessibilityLiveRegion="polite">
        {props.readout(now)}
      </T>
      <OwnSwipe>
        <View
          accessible
          accessibilityRole="image"
          accessibilityLabel={props.label}
          onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
          onStartShouldSetResponder={() => true}
          onMoveShouldSetResponder={() => true}
          // Not `true` from here: that would keep the page from scrolling under a finger that
          // came down on the chart.
          onResponderGrant={pick}
          onResponderMove={pick}
          style={{ height }}
        >
          {width ? (
            <View style={{ pointerEvents: 'none' }}>
              <Svg width={width} height={height}>
                {range.ticks.map((t) => (
                  <Line
                    key={t}
                    x1={left}
                    x2={width}
                    y1={box.y(t)}
                    y2={box.y(t)}
                    stroke={c.border}
                    strokeWidth={1}
                  />
                ))}
                {range.ticks.map((t) => (
                  <SvgText key={t} x={left - 7} y={box.y(t) + 4} textAnchor="end" {...words}>
                    {tick(t)}
                  </SvgText>
                ))}
                {props.children(box, now)}
                {fitting(props.under, wide).map((u) => (
                  <SvgText
                    key={`${u.at}${u.text}`}
                    x={box.x(u.at)}
                    y={height - 6}
                    textAnchor={u.anchor ?? 'middle'}
                    {...words}
                  >
                    {u.text}
                  </SvgText>
                ))}
              </Svg>
            </View>
          ) : null}
        </View>
      </OwnSwipe>
    </View>
  );
}

const path = (box: Box, at: number[], values: number[]) =>
  'M' + values.map((v, i) => `${box.x(at[i]).toFixed(1)},${box.y(v).toFixed(1)}`).join('L');

export function LineChart(props: {
  values: number[];
  /** A second line, dashed. */
  other?: number[];
  /** Dots around the line: what was measured, when the line is its trend. */
  dots?: number[];
  /** Where each point is, from 0 to 1. Evenly spaced without it. */
  at?: number[];
  ends: string[];
  label: string;
  readout: (i: number) => string;
  height?: number;
}) {
  const { c, dark } = useTheme();
  const { values, dots, other, ends } = props;
  const color = CHART[dark ? 'dark' : 'light'];
  const at = props.at ?? evenly(values.length);
  const range = scale([...values, ...(dots ?? []), ...(other ?? [])]);
  const places = ends.length === 3 ? [0, 0.5, 1] : [0, 1];
  return (
    <Frame
      height={props.height ?? 180}
      range={range}
      tick={(v) => v.toFixed(range.digits)}
      at={at}
      inset={6}
      label={props.label}
      readout={props.readout}
      under={ends.map((text, i) => ({
        at: places[i],
        text,
        anchor: i === 0 ? 'start' : i === ends.length - 1 ? 'end' : 'middle',
      }))}
    >
      {(box, now) => {
        const line = path(box, at, values);
        const mark = (v: number, fill: string) => (
          <Circle
            cx={box.x(at[now])}
            cy={box.y(v)}
            r={5}
            fill={fill}
            stroke={c.surface}
            strokeWidth={2}
          />
        );
        return (
          <>
            {dots || other || values.length < 2 ? null : (
              <Path
                d={`${line}L${box.x(at[at.length - 1])},${box.base}L${box.x(at[0])},${box.base}Z`}
                fill={color.wash}
              />
            )}
            <Line
              x1={box.x(at[now])}
              x2={box.x(at[now])}
              y1={TOP}
              y2={box.base}
              stroke={c.borderStrong}
              strokeWidth={1}
            />
            {dots?.map((v, i) => (
              <Circle
                key={i}
                cx={box.x(at[i])}
                cy={box.y(v)}
                r={2.5}
                fill={c.muted}
                fillOpacity={0.6}
              />
            ))}
            {other ? (
              <Path
                d={path(box, at, other)}
                fill="none"
                stroke={c.muted}
                strokeWidth={2}
                strokeDasharray="5 4"
              />
            ) : null}
            {values.length > 1 ? (
              <Path
                d={line}
                fill="none"
                stroke={color.line}
                strokeWidth={2}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            ) : null}
            {!dots && !other && values.length <= 16
              ? values.map((v, i) => (
                  <Circle key={i} cx={box.x(at[i])} cy={box.y(v)} r={3} fill={color.line} />
                ))
              : null}
            {other ? mark(other[now], c.muted) : null}
            {dots ? <Circle cx={box.x(at[now])} cy={box.y(dots[now])} r={4} fill={c.text} /> : null}
            {mark(values[now], color.line)}
          </>
        );
      }}
    </Frame>
  );
}

export function BarChart(props: {
  bars: { key: string; value: number; short: string }[];
  target: number;
  label: string;
  readout: (i: number) => string;
  tick: (v: number) => string;
  height?: number;
}) {
  const { c, dark } = useTheme();
  const { bars, target } = props;
  const color = CHART[dark ? 'dark' : 'light'];
  const at = evenly(bars.length);
  return (
    <Frame
      height={props.height ?? 180}
      range={scale([target, ...bars.map((b) => b.value)], true)}
      tick={props.tick}
      at={at}
      inset={bars.length > 20 ? 5 : 18}
      label={props.label}
      readout={props.readout}
      under={bars.flatMap((b, i) => (b.short ? [{ at: at[i], text: b.short }] : []))}
    >
      {(box, now) => {
        const step = box.wide / Math.max(1, bars.length - 1);
        const w = Math.max(2, Math.min(26, step - (step > 12 ? 8 : 2)));
        return (
          <>
            {bars.map((b, i) => {
              const r = Math.min(4, w / 2, box.base - box.y(b.value));
              if (!b.value) return null;
              const x = box.x(at[i]) - w / 2;
              const y = box.y(b.value);
              return (
                <Path
                  key={b.key}
                  d={`M${x},${box.base}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${box.base}Z`}
                  fill={i === now ? c.ink : color.line}
                />
              );
            })}
            {bars[now].value ? null : (
              <Line
                x1={box.x(at[now])}
                x2={box.x(at[now])}
                y1={TOP}
                y2={box.base}
                stroke={c.borderStrong}
                strokeWidth={1}
              />
            )}
            <Line
              x1={box.x(0) - w / 2 - 3}
              x2={box.x(1) + w / 2 + 3}
              y1={box.y(target)}
              y2={box.y(target)}
              stroke={c.text}
              strokeWidth={1.5}
              strokeDasharray="5 3"
              strokeOpacity={0.75}
            />
          </>
        );
      }}
    </Frame>
  );
}

/** What each line or dot is. */
export function Legend({ items }: { items: [mark: 'line' | 'dashed' | 'goal' | 'dot', string][] }) {
  const { c, dark } = useTheme();
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 4 }}>
      {items.map(([mark, text]) => (
        <View key={text} style={{ flexDirection: 'row', alignItems: 'center', gap: 7 }}>
          <Svg width={mark === 'dot' ? 7 : 18} height={8}>
            {mark === 'dot' ? (
              <Circle cx={3.5} cy={4} r={3} fill={c.muted} fillOpacity={0.7} />
            ) : (
              <Line
                x1={0}
                x2={18}
                y1={4}
                y2={4}
                strokeWidth={2}
                stroke={
                  mark === 'line'
                    ? CHART[dark ? 'dark' : 'light'].line
                    : mark === 'goal'
                      ? c.text
                      : c.muted
                }
                strokeDasharray={mark === 'line' ? undefined : '5 3'}
              />
            )}
          </Svg>
          <T kind="label" muted>
            {text}
          </T>
        </View>
      ))}
    </View>
  );
}
