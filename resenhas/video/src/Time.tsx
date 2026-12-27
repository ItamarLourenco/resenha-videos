import { createContext, useContext, useLayoutEffect, useRef, useState } from 'react'
import { AbsoluteFill, Easing, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { loadFont as bricolage } from '@remotion/google-fonts/BricolageGrotesque'
import { loadFont as dmSans } from '@remotion/google-fonts/DMSans'
import { loadFont as barlowCondensed } from '@remotion/google-fonts/BarlowCondensed'
import { loadFont as barlow } from '@remotion/google-fonts/Barlow'
import { loadFont as poppins } from '@remotion/google-fonts/Poppins'
import { loadFont as kanit } from '@remotion/google-fonts/Kanit'
import { loadFont as anton } from '@remotion/google-fonts/Anton'
import { loadFont as baloo } from '@remotion/google-fonts/Baloo2'
import { loadFont as russo } from '@remotion/google-fonts/RussoOne'

// One-minute narrated recap of one team (9:16). The script is src/times/<slug>.json; the voice files and
// the cues (frame when each part of the narration starts) are src/times/<slug>.voice.json, written by
// scripts/narrate_team.py. Every element enters on the cue of the words that mention it.

type Game = { cup: string; home: string; away: string; score?: number[]; when?: string }
type Scene = { subs?: string } & (
  | { type: 'intro' | 'end'; say: string }
  | { type: 'scores' | 'next'; say: string; title: string; games: Game[] }
  | { type: 'table'; say: string; title: string; note: string; rows: { pos: number; crest: string; name: string; pts: number; me?: boolean }[] }
  | { type: 'big'; say: string; title: string; big: string; lines: string[] }
  | { type: 'agenda'; say: string; title: string; cup: string; parts?: number[]; rows: { when: string; time: string; home?: string; away?: string; cup?: string; text?: string }[] }
  | { type: 'list'; say: string; title: string; items: { crest: string; name: string; text: string }[] }
)
type Cover = { topics: string[]; games: { when: string; home: string; away: string; score: number[] }[] }
export type TeamScript = { team: string; crest: string; color: string; date: string; profile: string; look?: 'lime'; seconds: number; subtitles?: boolean; cover?: Cover; scenes: Scene[] }
// The drums and the crowd under the voice are mixed afterwards, by online/mix.py.
export type TeamVoice = { src: string; frames: number; cues: number[] }[]
export type TimeProps = { script: TeamScript; voice: TeamVoice }

export const FPS = 30
declare const process: { env: Record<string, string | undefined> } // filled in by Remotion's bundler
// Titles and text. Barlow is the one in use; REMOTION_FONT picks another pair, e.g. REMOTION_FONT=poppins npx remotion render ...
const SETS = ['latin', 'latin-ext'] as ('latin' | 'latin-ext')[]
const FONTS = {
  bricolage: () => [bricolage('normal', { weights: ['700', '800'], subsets: SETS }), dmSans('normal', { weights: ['500', '700'], subsets: SETS })],
  barlow: () => [barlowCondensed('normal', { weights: ['700', '800'], subsets: SETS }), barlow('normal', { weights: ['500', '700'], subsets: SETS })],
  poppins: () => [poppins('normal', { weights: ['500', '700', '800'], subsets: SETS }), poppins('normal', { weights: ['500', '700', '800'], subsets: SETS })],
  kanit: () => [kanit('italic', { weights: ['700', '800'], subsets: SETS }), barlow('normal', { weights: ['500', '700'], subsets: SETS })],
  anton: () => [anton('normal', { weights: ['400'], subsets: SETS }), barlow('normal', { weights: ['500', '700'], subsets: SETS })],
  baloo: () => [baloo('normal', { weights: ['500', '700', '800'], subsets: SETS }), baloo('normal', { weights: ['500', '700', '800'], subsets: SETS })],
  russo: () => [russo('normal', { weights: ['400'], subsets: SETS }), barlow('normal', { weights: ['500', '700'], subsets: SETS })],
}
const FONT = (process.env.REMOTION_FONT || 'barlow') as keyof typeof FONTS
export const [HEAD, BODY] = FONTS[FONT]().map(f => f.fontFamily)
// The cover's date: size, and how far down its digits sit in the line (px)
const [DATE, DATE_DOWN] = { bricolage: [306, 0], barlow: [320, 16], poppins: [252, 0], kanit: [306, 11], anton: [262, 0], baloo: [306, -8], russo: [280, 0] }[FONT]
// Fonts already tight, with a single weight, get no negative spacing (nor a fake bold: fontSynthesis below)
const track = (px: number) => (FONT === 'anton' || FONT === 'russo' ? 0 : px)
// Resenha's lime only goes with a green team: on the others the brand is black and white.
export type Look = { accent: string; brand: '' | '-pb'; wipe: [string, string] }
const LIME: Look = { accent: '#c6ff0a', brand: '', wipe: ['#c6ff0a', '#ffffff'] }
const PLAIN: Look = { accent: '#ffffff', brand: '-pb', wipe: ['#0c0c0c', '#ffffff'] }
export const LookContext = createContext(LIME)
const useLook = () => useContext(LookContext)
const WHITE = '#ffffff'
const DARK = '#04150d'
export const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const
export const WIPE = 16

export const timeDuration = (p: TimeProps) => p.script.seconds * FPS

// The spare time (video length minus voice) is shared by the scenes, so each one breathes after its last word.
export const lengths = (p: { script: { seconds: number }; voice: TeamVoice }) => {
  const spare = p.script.seconds * FPS - p.voice.reduce((a, v) => a + v.frames, 0)
  if (spare < 0) throw new Error(`the voice is ${-spare} frames longer than the video`)
  const each = Math.floor(spare / p.voice.length)
  return p.voice.map((v, i) => v.frames + each + (i === p.voice.length - 1 ? spare - each * p.voice.length : 0))
}

export const useEnter = (from: number, damping = 16) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  return spring({ frame: f - from, fps, config: { damping, mass: 0.7 } })
}

// "txt:Cerrado" is a club without a crest file: its name on a plain badge.
const Crest = ({ name, size, style }: { name: string; size: number; style?: React.CSSProperties }) => name.startsWith('txt:') ? (
  <div style={{ width: size, height: size, flexShrink: 0, borderRadius: '50%', background: '#e4e7e5', border: `${size * 0.03}px solid ${DARK}`, boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center',
    fontFamily: BODY, fontWeight: 700, lineHeight: 1.05, color: DARK, fontSize: size * Math.min(0.24, 1.4 / Math.max(...name.slice(4).split(' ').map(w => w.length))), ...style }}>{name.slice(4)}</div>
) : (
  <Img src={staticFile(`escudos/${name}.png`)} style={{ width: size, height: size, objectFit: 'contain', ...style }} />
)

// White disc behind the crests, so every club's colors read on the green.
const Disc = ({ name, size, fill = 0.84 }: { name: string; size: number; fill?: number }) => (
  <div style={{ width: size, height: size, flexShrink: 0, borderRadius: '50%', background: WHITE, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
    <Crest name={name} size={size * fill} style={{ flexShrink: 0 }} />
  </div>
)

const Background = ({ color, crest }: { color: string; crest: string }) => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: color, overflow: 'hidden' }}>
      {[0, 1, 2, 3, 4, 5].map(i => (
        <div key={i} style={{ position: 'absolute', left: -500, width: 2200, height: 170, top: ((i * 400 + f * 1.1) % 2400) - 300,
          background: DARK, opacity: 0.16, transform: 'rotate(-14deg)' }} />
      ))}
      <Crest name={crest} size={1500} style={{ position: 'absolute', left: 210, top: 760, opacity: 0.07, transform: `rotate(${f / 14}deg)` }} />
    </AbsoluteFill>
  )
}

// In the feed and in ads Instagram shows only the middle 4:5 of the video, y 285 to 1635, and in the reels
// tab it draws its buttons over the top and the caption over the bottom: everything stays inside y 305 to 1615,
// the header and the scene never over each other.
export const HEADER = 310
// ... and the whole scene is drawn a little smaller, for some 70 px of air at the edges of the feed.
export const Air = ({ children }: { children: React.ReactNode }) => <AbsoluteFill style={{ transform: 'scale(0.92)' }}>{children}</AbsoluteFill>
const TOP = 450
const BOTTOM = 305
const WIDTH = 920

const Header = ({ s }: { s: TeamScript }) => {
  const look = useLook()
  return (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, display: 'flex', alignItems: 'center', gap: 24 }}>
    <Disc name={s.crest} size={104} />
    <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 38, color: WHITE, flex: 1, lineHeight: 1.2 }}>
      {s.team}<br /><span style={{ fontWeight: 500, opacity: 0.8 }}>{s.date}</span>
    </div>
    <Img src={staticFile(`nome-claro${look.brand}.png`)} style={{ width: 290 }} />
  </div>
  )
}

// Title words rise one after the other from behind their own line.
export const Title = ({ text, size: wanted = 124, from = 2 }: { text: string; size?: number; from?: number }) => {
  const size = Math.min(wanted, WIDTH / (0.64 * Math.max(...text.split(' ').map(w => w.length)))) // the longest word fits in a line
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  return (
    <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: size, lineHeight: 1.04, letterSpacing: track(-3), color: 'var(--text, #ffffff)', display: 'flex', flexWrap: 'wrap', columnGap: size * 0.22 }}>
      {text.replace(/ (\S{1,3})$/, '\u00a0$1').split(' ').map((w, i) => {
        const s = spring({ frame: f - from - i * 3, fps, config: { damping: 18, mass: 0.6 } })
        return <span key={i} style={{ overflow: 'hidden', paddingBottom: size * 0.14, marginBottom: -size * 0.14 }}>
          <span style={{ display: 'inline-block', transform: `translateY(${(1 - s) * 120}%)` }}>{w}</span>
        </span>
      })}
    </div>
  )
}

export const ABOVE = 430 // the scenes end above the subtitles
const BottomContext = createContext(BOTTOM)

// What the voice says, a few words at a time, in a strip of its own under the scene ("subs": the same parts as
// "say" with the numbers in digits). Within a part, the time of each piece follows its length.
export const Subtitles = ({ d, cues, end }: { d: { say: string; subs?: string }; cues: number[]; end: number }) => {
  const f = useCurrentFrame()
  const pieces = (d.subs ?? d.say).split('|').flatMap((part, i) => {
    const text = part.trim()
    const words = text.split(/\s+/)
    const size = text.length / Math.ceil(text.length / 30)
    const lines: string[] = []
    for (const w of words) {
      const last = lines[lines.length - 1]
      if (last !== undefined && last.length + w.length / 2 < size) lines[lines.length - 1] = `${last} ${w}`
      else {
        // "contra o" at the end of a line reads badly: the short word goes down with the next one
        const cut = last?.match(/^(.+) ([a-zà-ú]{1,3})$/)
        if (cut) lines[lines.length - 1] = cut[1]
        lines.push(cut ? `${cut[2]} ${w}` : w)
      }
    }
    const until = cues[i + 1] ?? end
    let at = cues[i]
    return lines.map(line => {
      const from = at
      at += ((until - cues[i]) * line.length) / lines.reduce((n, l) => n + l.length, 0)
      return { line, from, to: at }
    })
  })
  const now = pieces.find(p => f >= p.from && f < p.to)
  return now ? (
    <div style={{ position: 'absolute', left: 60, right: 60, top: 1512, height: 92, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ background: 'rgba(3,8,26,.88)', borderRadius: 20, padding: '10px 30px 14px', fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(60, 2050 / now.line.length), lineHeight: 1.1, color: WHITE, whiteSpace: 'nowrap' }}>{now.line}</div>
    </div>
  ) : null
}

// Whatever the script says, the scene fits: it is measured and shrunk when it is taller than its space.
export const Body = ({ children, bottom: wanted }: { children: React.ReactNode; bottom?: number }) => {
  const usual = useContext(BottomContext)
  const bottom = wanted ?? usual
  const ref = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(1)
  const { height } = useVideoConfig()
  const space = height - TOP - bottom
  useLayoutEffect(() => {
    const el = ref.current
    if (el) setScale(Math.min(1, space / el.offsetHeight))
  })
  return (
    <div style={{ position: 'absolute', left: 80, top: TOP, width: WIDTH, height: space, display: 'flex', alignItems: 'center' }}>
      <div ref={ref} style={{ width: WIDTH, flexShrink: 0, transform: `scale(${scale})` }}>{children}</div>
    </div>
  )
}

export const Card = ({ from, children, side = 1 }: { from: number; children: React.ReactNode; side?: number }) => {
  const s = useEnter(from)
  return <div style={{ opacity: Math.min(1, s * 1.4), transform: `translateX(${(1 - s) * 500 * side}px)` }}>{children}</div>
}

const WEEKDAYS = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado']
export const weekday = (date: string) => {
  const [d, m, y] = date.split('/').map(Number)
  return WEEKDAYS[new Date(y, m - 1, d).getDay()]
}

// The opening ends as the video's cover: Instagram shows its last still moment (online/mix.py) in the
// profile's grid, small and cropped, so the date is huge and everything stays between y 240 and 1640.
const Intro = ({ s, cues }: { s: TeamScript; cues: number[] }) => {
  const look = useLook()
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const hit = spring({ frame: f, fps, config: { damping: 13, mass: 0.9 } })
  const move = spring({ frame: f - 16, fps, config: { damping: 18, mass: 0.7 } }) // from the middle to its corner
  const date = useEnter(24, 13)
  const mark = useEnter(cues[2] + 6)
  const { topics, games } = s.cover ?? { topics: [], games: [] }
  const mix = (from: number, to: number) => from + (to - from) * move
  const size = mix(700, 240)
  return (
    <AbsoluteFill>
      {[0, 1, 2].map(i => {
        const r = interpolate(f, [6 + i * 6, 46 + i * 6], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) })
        return <div key={i} style={{ position: 'absolute', top: 60, left: -160, width: 1400, height: 1400, borderRadius: '50%', border: `10px solid ${i === 1 ? look.accent : WHITE}`, transform: `scale(${r})`, opacity: (1 - r) * 0.8 }} />
      })}
      <div style={{ position: 'absolute', left: mix(190, 80), top: mix(510, 305), transform: `scale(${2.6 - hit * 1.6}) rotate(${(1 - hit) * -140}deg)`, opacity: interpolate(f, [0, 5], [0, 1], clamp) }}>
        <Disc name={s.crest} size={size} fill={s.crest === 'palmeiras' ? 1.18 : s.crest === 'sao-paulo' ? 0.68 : 0.8} />
      </div>
      <div style={{ position: 'absolute', left: 355, right: 60, top: 305, height: 240, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <div style={{ display: 'flex', overflow: 'hidden' }}>
          {[...s.team.toUpperCase()].map((c, i) => {
            const u = spring({ frame: f - 20 - i * 2, fps, config: { damping: 14, mass: 0.6 } })
            return <span key={i} style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(106, 930 / s.team.length), lineHeight: 1.15, letterSpacing: track(-3), color: WHITE, whiteSpace: 'pre', transform: `translateY(${(1 - u) * 110}%)` }}>{c}</span>
          })}
        </div>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 52, color: WHITE, opacity: date }}>Resumo de {weekday(s.date)}</div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 570, height: 292, borderRadius: 44, background: look.accent, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${date})`,
        fontFamily: HEAD, fontWeight: 800, fontSize: DATE, letterSpacing: track(-10), color: DARK, fontVariantNumeric: 'tabular-nums' }}><span style={{ position: 'relative', top: -DATE_DOWN }}>{s.date.slice(0, 5)}</span></div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 888 }}>
        {topics.map((t, i) => (
          <Card key={i} from={cues[1] + i * 6}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 28, height: 88 }}>
              <div style={{ width: 16, height: 56, borderRadius: 8, background: look.accent, flexShrink: 0 }} />
              <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(66, 1450 / t.length), letterSpacing: track(-1), color: WHITE, whiteSpace: 'nowrap' }}>{t}</div>
            </div>
          </Card>
        ))}
      </div>
      {games.length > 0 && <div style={{ position: 'absolute', left: 80, right: 80, top: 1176 }}>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 46, color: WHITE, opacity: mark }}>Últimos jogos</div>
        <div style={{ display: 'flex', gap: 22, marginTop: 16 }}>
          {games.map((g, i) => (
            <div key={i} style={{ flex: '1 1 0', minWidth: 0 }}>
              <Card from={cues[2] - 2 + i * 5}>
                <div style={{ background: WHITE, borderRadius: 34, height: 220, color: DARK, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Crest name={g.home} size={80} />
                    <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 60, letterSpacing: track(-2), whiteSpace: 'nowrap' }}>{g.score[0]}<span style={{ fontSize: 34, opacity: 0.45, margin: '0 4px' }}>x</span>{g.score[1]}</span>
                    <Crest name={g.away} size={80} />
                  </div>
                  <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 38, lineHeight: 1 }}>{g.when}</div>
                </div>
              </Card>
            </div>
          ))}
        </div>
      </div>}
      <Img src={staticFile(`nome-claro${look.brand}.png`)} style={{ position: 'absolute', top: 1524, left: 330, width: 420, opacity: mark, transform: `scale(${0.7 + mark * 0.3})` }} />
    </AbsoluteFill>
  )
}

const Score = ({ g, from }: { g: Game; from: number }) => {
  const f = useCurrentFrame()
  const n = (v: number) => Math.round(interpolate(f, [from + 14, from + 40], [0, v], clamp))
  return (
    <div style={{ background: WHITE, borderRadius: 44, padding: '40px 44px 46px', marginTop: 44 }}>
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 42, color: DARK, textAlign: 'center', marginBottom: 26 }}>{g.cup}</div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Crest name={g.home} size={240} />
        {g.score
          ? <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.max(...g.score) > 9 ? 124 : 176, lineHeight: 1, color: DARK, display: 'flex', alignItems: 'center', gap: 26, fontVariantNumeric: 'tabular-nums' }}>
              {n(g.score[0])}<span style={{ fontSize: 80, opacity: 0.45 }}>x</span>{n(g.score[1])}
            </div>
          : <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(100, 640 / (g.when ?? '').length), color: DARK, whiteSpace: 'nowrap' }}>{g.when}</div>}
        <Crest name={g.away} size={240} />
      </div>
    </div>
  )
}

const Games = ({ d, cues }: { d: Extract<Scene, { type: 'scores' | 'next' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} />
    {d.games.map((g, i) => <Card key={i} from={cues[i + 1] - 6} side={i % 2 ? -1 : 1}><Score g={g} from={cues[i + 1]} /></Card>)}
  </Body>
)

const Table = ({ d, cues }: { d: Extract<Scene, { type: 'table' }>; cues: number[] }) => {
  const look = useLook()
  const f = useCurrentFrame()
  const note = useEnter(cues[2])
  return (
    <Body>
      <Title text={d.title} />
      <div style={{ marginTop: 50 }}>
        {d.rows.map((r, i) => {
          const w = interpolate(f, [cues[1] + i * 5, cues[1] + 30 + i * 5], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) })
          return (
            <Card key={i} from={6 + i * 5}>
              <div style={{ position: 'relative', overflow: 'hidden', borderRadius: 36, marginBottom: 26, height: 190, background: 'rgba(4,21,13,.45)' }}>
                {r.me && <div style={{ position: 'absolute', inset: 0, width: `${w * 100}%`, background: WHITE }} />}
                <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', gap: 30, padding: '0 40px', color: r.me && w > 0.4 ? DARK : WHITE }}>
                  <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 84, width: 74 }}>{r.pos}</span>
                  <Disc name={r.crest} size={124} />
                  <span style={{ flex: 1, fontFamily: BODY, fontWeight: 700, fontSize: 58 }}>{r.name}</span>
                  <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 88, color: r.me && w > 0.9 ? DARK : WHITE, fontVariantNumeric: 'tabular-nums' }}>{Math.round(r.pts * w)}</span>
                </div>
              </div>
            </Card>
          )
        })}
      </div>
      <div style={{ marginTop: 20, fontFamily: HEAD, fontWeight: 800, fontSize: 66, color: look.accent, opacity: note, transform: `translateY(${(1 - note) * 50}px)` }}>{d.note}</div>
    </Body>
  )
}

const Big = ({ d, cues }: { d: Extract<Scene, { type: 'big' }>; cues: number[] }) => {
  const look = useLook()
  const s = useEnter(cues[2] - 4, 12)
  return (
    <Body>
      <Title text={d.title} />
      <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(400, 1300 / d.big.length), lineHeight: 1, letterSpacing: track(-12), whiteSpace: 'nowrap', color: look.accent, margin: '16px 0 24px', transformOrigin: 'left center', transform: `scale(${s})` }}>{d.big}</div>
      {d.lines.map((l, i) => (
        <Card key={i} from={cues[i + 1]}>
          <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 60, lineHeight: 1.25, color: WHITE, marginTop: 14 }}>{l}</div>
        </Card>
      ))}
    </Body>
  )
}

const List = ({ d, cues }: { d: Extract<Scene, { type: 'list' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} />
    <div style={{ marginTop: 40 }}>
      {d.items.map((it, i) => (
        <Card key={i} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 40, background: WHITE, borderRadius: 44, padding: '44px 40px', marginTop: 34 }}>
            <Crest name={it.crest} size={190} style={{ flexShrink: 0 }} />
            <div>
              <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 74, lineHeight: 1.05, letterSpacing: track(-1), color: DARK }}>{it.name}</div>
              <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 48, lineHeight: 1.25, color: DARK, marginTop: 12, textWrap: 'balance' }}>{it.text}</div>
            </div>
          </div>
        </Card>
      ))}
    </div>
  </Body>
)

// Up to 3 fixtures of a championship: the next one enters with its own words, the others together.
// With "parts" it is the calendar instead: one row per championship, entering with the part that names it.
const Calendar = ({ d, cues }: { d: Extract<Scene, { type: 'agenda' }>; cues: number[] }) => {
  const enter = (d.parts ?? []).flatMap((n, p) => Array.from({ length: n }, (_, i) => cues[p + 1] - 4 + i * 14))
  return (
    <Body>
      <Title text={d.title} />
      <div style={{ marginTop: 30 }}>
        {d.rows.map((r, i) => (
          <Card key={i} from={enter[i]} side={i % 2 ? -1 : 1}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: WHITE, borderRadius: 40, padding: '0 40px', height: 190, marginTop: 22, color: DARK }}>
              <div>
                <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 42, lineHeight: 1.15 }}>{r.cup}</div>
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(72, 620 / r.when.length), lineHeight: 1.05, letterSpacing: track(-2), whiteSpace: 'nowrap' }}>{r.when}{r.time && <span style={{ fontSize: 48, letterSpacing: 0 }}> {r.time}</span>}</div>
              </div>
              {r.home && r.away
                ? <div style={{ display: 'flex', alignItems: 'center', gap: 20, flexShrink: 0 }}>
                    <Crest name={r.home} size={136} /><span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 46, opacity: 0.45 }}>x</span><Crest name={r.away} size={136} />
                  </div>
                : <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 42, lineHeight: 1.2, textAlign: 'right', maxWidth: 380, textWrap: 'balance' }}>{r.text}</div>}
            </div>
          </Card>
        ))}
      </div>
    </Body>
  )
}

const Agenda = ({ d, cues }: { d: Extract<Scene, { type: 'agenda' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} />
    <div style={{ marginTop: 40 }}>
      {d.rows.map((r, i) => (
        <Card key={i} from={i === 0 ? cues[1] - 4 : (cues[2] ?? cues[1] + 40) - 4 + (i - 1) * 12} side={i % 2 ? -1 : 1}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: WHITE, borderRadius: 44, padding: '38px 44px', marginTop: 30, color: DARK }}>
            <div>
              <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(88, 730 / r.when.length), lineHeight: 1.05, letterSpacing: track(-2), whiteSpace: 'nowrap' }}>{r.when}</div>
              <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: r.time ? 56 : 40, lineHeight: 1.2, marginTop: 6 }}>{r.time || 'Hora a definir'}</div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
              <Crest name={r.home!} size={190} />
              <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 56, opacity: 0.45 }}>x</span>
              <Crest name={r.away!} size={190} />
            </div>
          </div>
        </Card>
      ))}
    </div>
  </Body>
)

const End = ({ s, cues }: { s: TeamScript; cues: number[] }) => {
  const look = useLook()
  const f = useCurrentFrame()
  const a = useEnter(0, 13)
  const b = useEnter(cues[1], 12)
  const pulse = 1 + Math.max(0, Math.sin((f - cues[1]) / 7)) * 0.03
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Img src={staticFile(`simbolo${look.brand}.png`)} style={{ width: 520, transform: `translateX(${(1 - a) * -900}px) rotate(${(1 - a) * -50}deg)` }} />
      <Img src={staticFile(`nome-claro${look.brand}.png`)} style={{ width: 820, marginTop: 60, opacity: a, transform: `translateY(${(1 - a) * 80}px)` }} />
      <div style={{ marginTop: 110, padding: '40px 90px', borderRadius: 999, background: look.accent, color: DARK, fontFamily: HEAD, fontWeight: 800, fontSize: 68, transform: `scale(${b * pulse})` }}>Siga a gente no Insta</div>
      <div style={{ marginTop: 44, fontFamily: BODY, fontWeight: 700, fontSize: 52, color: WHITE, opacity: b }}>{s.profile}</div>
    </AbsoluteFill>
  )
}

// Diagonal lime and white panels cross the screen over each cut.
export const Wipe = () => {
  const look = useLook()
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      {look.wipe.map((c, i) => {
        const x = interpolate(f, [i * 2, WIPE - 2 + i * 2], [-2300, 1700], clamp)
        return <div key={c} style={{ position: 'absolute', top: -300, height: 2520, width: 1500, left: x, background: c, transform: 'skewX(-14deg)' }} />
      })}
    </AbsoluteFill>
  )
}

// With "subtitles" the scenes leave the strip under them; the opening, laid out to the bottom, is drawn smaller.
const SceneView = ({ s, d, cues, end }: { s: TeamScript; d: Scene; cues: number[]; end: number }) => (
  <BottomContext.Provider value={s.subtitles ? ABOVE : BOTTOM}>
  <Air>
    {d.type !== 'intro' && d.type !== 'end' && <Header s={s} />}
    {d.type === 'intro' && <AbsoluteFill style={s.subtitles ? { transform: 'scale(0.9)', transformOrigin: '540px 305px' } : {}}><Intro s={s} cues={cues} /></AbsoluteFill>}
    {(d.type === 'scores' || d.type === 'next') && <Games d={d} cues={cues} />}
    {d.type === 'table' && <Table d={d} cues={cues} />}
    {d.type === 'big' && <Big d={d} cues={cues} />}
    {d.type === 'list' && <List d={d} cues={cues} />}
    {d.type === 'agenda' && (d.parts ? <Calendar d={d} cues={cues} /> : <Agenda d={d} cues={cues} />)}
    {d.type === 'end' && <End s={s} cues={cues} />}
    {s.subtitles && <Subtitles d={d} cues={cues} end={end} />}
  </Air>
  </BottomContext.Provider>
)

export const Time = (p: TimeProps) => {
  const { script: s, voice } = p
  const total = timeDuration(p)
  const len = lengths(p)
  const starts = len.map((_, i) => len.slice(0, i).reduce((a, b) => a + b, 0))
  return (
    <LookContext.Provider value={s.look === 'lime' ? LIME : PLAIN}>
    <AbsoluteFill style={{ fontSynthesis: 'none' }}>
      <Background color={s.color} crest={s.crest} />
      {s.scenes.slice(0, voice.length).map((d, i) => {
        const cues = voice[i].cues.map(c => c + 5)
        return (
          <Sequence key={i} from={starts[i]} durationInFrames={len[i]}>
            <SceneView s={s} d={d} cues={cues} end={voice[i].frames + 5} />
            <Sequence from={5}><Html5Audio src={staticFile(voice[i].src)} /></Sequence>
          </Sequence>
        )
      })}
      {starts.slice(1).map(at => <Sequence key={at} from={at - WIPE / 2} durationInFrames={WIPE + 2}><Wipe /></Sequence>)}
    </AbsoluteFill>
    </LookContext.Provider>
  )
}
