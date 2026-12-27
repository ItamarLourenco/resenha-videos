import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion'
import { BODY, HEAD } from './Time'

// The two editions of the day at a glance: in the morning the sun rises in a window next to the date; at night the panel of the date
// goes dark, the date takes the account's color and the window has the moon. The same drawings, small, go by the date in the scenes.
const isNight = (edition: string) => edition === 'noite'
const NIGHT = '#0b1030'

const Sun = ({ size, spin = 0 }: { size: number; spin?: number }) => (
  <svg viewBox="-50 -50 100 100" style={{ width: size, height: size, display: 'block', overflow: 'visible' }}>
    <g transform={`rotate(${spin})`}>{Array.from({ length: 12 }, (_, i) => <path key={i} d="M-4.500 -32L0 -48L4.500 -32Z" fill={i % 2 ? '#ffd83d' : '#ff9d1c'} transform={`rotate(${i * 30})`} />)}</g>
    <circle r={28} fill="#ffc61a" stroke="#fff3c4" strokeWidth={4} />
  </svg>
)
const Moon = ({ size }: { size: number }) => (
  <svg viewBox="-50 -50 100 100" style={{ width: size, height: size, display: 'block' }}>
    <path d="M14 -40A41 41 0 1 0 40 18A34 34 0 1 1 14 -40Z" fill="#ffeeb0" />
  </svg>
)
const Star = ({ x, y, r, o }: { x: number; y: number; r: number; o: number }) => (
  <path d={`M${x} ${y - r}L${x + r * 0.25} ${y - r * 0.25}L${x + r} ${y}L${x + r * 0.25} ${y + r * 0.25}L${x} ${y + r}L${x - r * 0.25} ${y + r * 0.25}L${x - r} ${y}L${x - r * 0.25} ${y - r * 0.25}Z`} fill="#ffffff" opacity={o} />
)

// Small, for the header: a disc with the sky of the hour.
export const Hour = ({ edition, size }: { edition?: string; size: number }) => edition ? (
  <span style={{ display: 'inline-flex', width: size, height: size, borderRadius: '50%', alignItems: 'center', justifyContent: 'center', flexShrink: 0, background: isNight(edition) ? NIGHT : '#38a9f0', boxShadow: `0 0 0 ${size * 0.05}px #ffffff` }}>
    {isNight(edition) ? <Moon size={size * 0.66} /> : <Sun size={size * 0.86} />}
  </span>
) : null

// The sky, w x h, with the sun rising or the moon coming out from frame `from` on.
const Window = ({ night, w, h, from }: { night: boolean; w: number; h: number; from: number }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const up = spring({ frame: f - from, fps, config: { damping: 15, mass: 1.1 } })
  return (
    <div style={{ position: 'relative', width: w, height: h, borderRadius: 32, overflow: 'hidden', flexShrink: 0, background: night ? 'linear-gradient(180deg, #131a4d, #3a2f80)' : 'linear-gradient(180deg, #2f9ff0, #9fdcff 60%, #ffe3a6)' }}>
      {night && <svg width={w} height={h} style={{ position: 'absolute' }}>{[[34, 44, 13], [84, 150, 8], [w - 30, 38, 9], [w - 38, h - 78, 12], [46, h - 84, 7], [w / 2 + 10, 24, 6]].map(([x, y, r], i) => <Star key={i} x={x} y={y} r={r} o={0.55 + 0.45 * Math.sin(f / 9 + i * 2)} />)}</svg>}
      <div style={{ position: 'absolute', left: (w - h * 0.62) / 2, top: h * 0.08 + (1 - up) * h }}>
        {night ? <div style={{ transform: `rotate(${(1 - up) * -50}deg)` }}><Moon size={h * 0.62} /></div> : <Sun size={h * 0.62} spin={f * 0.7} />}
      </div>
      {!night && <svg width={w} height={h} style={{ position: 'absolute' }}><g transform={`translate(${interpolate(f, [0, 200], [-14, 22], { extrapolateRight: 'clamp' })} 0)`} fill="#ffffff" opacity={0.92}><circle cx={26} cy={h * 0.56} r={18} /><circle cx={50} cy={h * 0.52} r={24} /><circle cx={76} cy={h * 0.57} r={17} /></g></svg>}
      <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: h * 0.25, display: 'flex', alignItems: 'center', justifyContent: 'center', background: night ? '#0b1030' : '#ffffff', fontFamily: HEAD, fontWeight: 800, fontSize: h * 0.2, lineHeight: 1, color: night ? '#ffeeb0' : '#0d3f73' }}><span style={{ position: 'relative', top: -h * 0.012 }}>{night ? 'NOITE' : 'MANHÃ'}</span></div>
    </div>
  )
}

// The panel of the date on the cover. `color` is the account's, `ink` goes over it.
export const DatePanel = ({ date, edition, top, height, color, ink, show, size, down = 0, track = -10 }:
  { date: string; edition?: string; top: number; height: number; color: string; ink: string; show: number; size: number; down?: number; track?: number }) => {
  const night = !!edition && isNight(edition)
  const letter = edition ? size * 0.78 : size
  return (
    <div style={{ position: 'absolute', left: 80, right: 80, top, height, boxSizing: 'border-box', borderRadius: 44, background: night ? NIGHT : color, border: night ? `8px solid ${color}` : undefined,
      display: 'flex', alignItems: 'center', justifyContent: edition ? 'space-between' : 'center', padding: edition ? (night ? '0 14px 0 24px' : '0 22px 0 32px') : 0, transform: `scale(${show})`,
      fontFamily: HEAD, fontWeight: 800, fontSize: letter, letterSpacing: track, color: night ? `color-mix(in srgb, ${color} 82%, white)` : ink, fontVariantNumeric: 'tabular-nums' }}>
      <span style={{ position: 'relative', top: -down * (edition ? 0.78 : 1), flex: edition ? 1 : undefined, textAlign: 'center', whiteSpace: 'nowrap' }}>{date.slice(0, 5)}</span>
      {edition && <div style={{ letterSpacing: 0 }}><Window night={night} w={232} h={height - 44} from={34} /></div>}
    </div>
  )
}

// Over the background of the whole video: a warm light coming up in the morning, stars at night.
export const Sky = ({ edition }: { edition?: string }) => {
  const f = useCurrentFrame()
  if (!edition) return null
  return isNight(edition) ? (
    <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(5,7,30,.5), rgba(5,7,30,.12) 60%)' }}>
      <svg width={1080} height={1920}>{Array.from({ length: 26 }, (_, i) => <Star key={i} x={(i * 397 + 60) % 1080} y={(i * 283 + 40) % 1900} r={6 + (i * 7) % 13} o={0.16 + 0.14 * Math.sin(f / 13 + i * 1.9)} />)}</svg>
    </AbsoluteFill>
  ) : <AbsoluteFill style={{ background: `radial-gradient(circle at 88% ${4 - Math.min(f / 400, 1) * 4}%, rgba(255,196,60,.42), rgba(255,150,40,.13) 34%, transparent 58%)` }} />
}
