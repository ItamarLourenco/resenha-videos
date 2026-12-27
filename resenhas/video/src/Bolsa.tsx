import { AbsoluteFill, Easing, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { Day, Edition, Logo, TEXT, isDay, shades } from './Day'
import { Air, BODY, Body, Card, FPS, HEAD, HEADER, LookContext, Title, WIPE, Wipe, clamp, lengths, useEnter } from './Time'
import type { Look, TeamVoice } from './Time'

// Narrated recap of a stock exchange session (9:16, 1:15), with Resenha Bolsa's brand. online/write_market.py writes
// src/times/bolsa.json.

type Stock = { ticker: string; name: string; price: string; change: number; why?: string; logo?: boolean }
type Tile = { label: string; value: string; change: number }
type Scene =
  | { type: 'intro' | 'end'; say: string }
  | { type: 'index'; say: string; title: string; change: number; closes: number[]; period: string; lines: string[] }
  | { type: 'movers'; say: string; title: string; stocks: Stock[] }
  | { type: 'news'; extra?: boolean; say: string; title: string; items: { tag: string; name: string; text: string }[] }
export type BolsaScript = { date: string; session: string; edition?: string; lead: string; label: string; site: string; seconds: number; cover: { topics: string[]; tiles: Tile[] }; scenes: Scene[] }
export type BolsaProps = { script: BolsaScript; voice: TeamVoice }

const NAVY = '#0a1f44'
const DEEP = '#04102a'
const GOLD = '#e2a72e'
const WHITE = '#ffffff'
const NOTICE = 350 // the scenes end above the notice at the bottom
const LOOK: Look = { accent: GOLD, brand: '', wipe: [GOLD, WHITE] }
const tone = (change: number, onDark = false) => change < 0 ? (onDark ? '#ff6b6b' : '#c92a2a') : (onDark ? '#4ade80' : '#0b7a43')
const pct = (change: number, digits = 2) => `${Math.abs(change).toFixed(digits).replace('.', ',')}%`
// as the voice says it: 8,8% and 1%
const short = (change: number, final = true) => final ? pct(change, 1).replace(',0%', '%') : pct(change, 1)
const Arrow = ({ change, size, color }: { change: number; size: number; color: string }) => (
  <svg width={size} height={size} viewBox="0 0 10 10" style={{ flexShrink: 0 }}><path d={change < 0 ? 'M0.5 1.5h9L5 9z' : 'M0.5 8.5h9L5 1z'} fill={color} /></svg>
)

// A slow price line crosses the background.
const DARK = { top: NAVY, bottom: DEEP, text: WHITE, frame: WHITE, line: WHITE }
const LIGHT = { top: '#ffffff', bottom: '#f3dca6', text: DEEP, frame: DEEP, line: DEEP }

const Background = () => {
  const f = useCurrentFrame()
  const points = Array.from({ length: 40 }, (_, i) => `${i * 60},${420 - i * 7 + Math.sin(i * 1.7) * 60 + Math.sin(i * 0.6) * 90}`).join(' ')
  return (
    <AbsoluteFill style={{ background: `linear-gradient(170deg, var(--top), var(--bottom))`, overflow: 'hidden' }}>
      {Array.from({ length: 9 }, (_, i) => <div key={i} style={{ position: 'absolute', left: 0, right: 0, top: 120 + i * 220, height: 2, background: 'var(--line)', opacity: 0.07 }} />)}
      <svg width={2400} height={700} style={{ position: 'absolute', top: 1080, left: -f * 0.6 }}><polyline points={points} fill="none" stroke={GOLD} strokeWidth={10} strokeLinejoin="round" opacity={0.13} /></svg>
    </AbsoluteFill>
  )
}

const Header = ({ s }: { s: BolsaScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
      <Logo file="bolsa/simbolo" style={{ height: 96 }} />
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, lineHeight: 1.2, color: TEXT }}>{s.label}<br /><span style={{ fontWeight: 500, opacity: 0.8 }}>{s.session}</span></div>
    </div>
    <Logo file="bolsa/nome" style={{ width: 380 }} />
  </div>
)

const Notice = () => (
  <div style={{ position: 'absolute', left: 80, right: 80, top: 1582, textAlign: 'center', fontFamily: BODY, fontWeight: 500, fontSize: 30, color: TEXT, opacity: 0.75 }}>Conteúdo informativo. Não é recomendação de investimento.</div>
)

const Badge = ({ s, size }: { s: Stock; size: number }) => s.logo === false
  ? <div style={{ width: size, height: size, flexShrink: 0, borderRadius: size * 0.24, background: NAVY, color: WHITE, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: size * 0.29 }}>{s.ticker.slice(0, 4)}</div>
  : <Img src={staticFile(`bolsa/${s.ticker}.png`)} style={{ width: size, height: size, flexShrink: 0, borderRadius: size * 0.24 }} />

// Ends as the cover: everything between y 240 and 1640, the date huge (see Intro in Time.tsx).
const Intro = ({ s, cues }: { s: BolsaScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const hit = spring({ frame: f, fps, config: { damping: 13, mass: 0.9 } })
  const move = spring({ frame: f - 16, fps, config: { damping: 18, mass: 0.7 } })
  const date = useEnter(24, 13)
  const mix = (a: number, b: number) => a + (b - a) * move
  return (
    <AbsoluteFill>
      <Logo file="bolsa/simbolo" style={{ position: 'absolute', left: mix(140, 70), top: mix(600, 300), width: mix(800, 320), transform: `translateX(${(1 - hit) * -900}px)` }} />
      <div style={{ position: 'absolute', left: 420, top: 300, height: 244, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 22, opacity: date }}>
        <Logo file="bolsa/nome" style={{ width: 590 }} />
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 50, color: TEXT }}>{s.lead}{!s.lead.includes('edição') && <Edition s={s} size={40} />}</div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 575, height: 285, borderRadius: 44, background: GOLD, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${date})`,
        fontFamily: HEAD, fontWeight: 800, fontSize: 306, letterSpacing: -10, color: DEEP, fontVariantNumeric: 'tabular-nums' }}>{s.date.slice(0, 5)}</div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 885 }}>
        {s.cover.topics.map((t, i) => (
          <Card key={i} from={cues[1] + i * 6}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 28, height: 88 }}>
              <div style={{ width: 16, height: 56, borderRadius: 8, background: GOLD, flexShrink: 0 }} />
              <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(66, 1450 / t.length), letterSpacing: -1, color: TEXT, whiteSpace: 'nowrap' }}>{t}</div>
            </div>
          </Card>
        ))}
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 1190, display: 'flex', gap: 22 }}>
        {s.cover.tiles.map((t, i) => (
          <div key={i} style={{ flex: '1 1 0', minWidth: 0 }}>
            <Card from={cues[2] - 2 + i * 5}>
              <div style={{ background: WHITE, borderRadius: 34, height: 290, color: DEEP, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 10 }}>
                <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 42 }}>{t.label}</div>
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(66, 430 / t.value.length), letterSpacing: -2, whiteSpace: 'nowrap' }}>{t.value}</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontFamily: HEAD, fontWeight: 800, fontSize: 48, color: tone(t.change) }}><Arrow change={t.change} size={36} color={tone(t.change)} />{pct(t.change)}</div>
              </div>
            </Card>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  )
}

// The index: its closes are drawn from left to right while the points count up to the last one.
const Index = ({ d, cues }: { d: Extract<Scene, { type: 'index' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const w = 920, h = 400, r = 16
  const low = Math.min(...d.closes), high = Math.max(...d.closes)
  const xy = d.closes.map((c, i) => [r + i / (d.closes.length - 1) * (w - 2 * r), h - r - (c - low) / (high - low) * (h - 2 * r)] as const)
  const drawn = interpolate(f, [8, 62], [0, xy.length - 1], { ...clamp, easing: Easing.inOut(Easing.cubic) })
  const k = Math.floor(drawn), t = drawn - k, next = xy[Math.min(k + 1, xy.length - 1)]
  const head = [xy[k][0] + (next[0] - xy[k][0]) * t, xy[k][1] + (next[1] - xy[k][1]) * t] as const
  const line = [...xy.slice(0, k + 1), head].map(p => p.join(',')).join(' ')
  const points = useEnter(cues[1] - 4)
  const now = d.closes[Math.min(xy.length - 1, Math.round(drawn))]
  return (
    <Body bottom={NOTICE}>
      <Title text={d.title} size={112} />
      <div style={{ display: 'flex', alignItems: 'center', gap: 24, marginTop: 14, color: tone(d.change, true), fontFamily: HEAD, fontWeight: 800, fontSize: 210, lineHeight: 1.1, letterSpacing: -8, whiteSpace: 'nowrap' }}><Arrow change={d.change} size={130} color={tone(d.change, true)} />{pct(d.change)}</div>
      <svg width={w} height={h} style={{ display: 'block', overflow: 'visible', marginTop: 10 }}>
        <defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={GOLD} stopOpacity={0.4} /><stop offset="1" stopColor={GOLD} stopOpacity={0} /></linearGradient></defs>
        <polygon points={`${xy[0][0]},${h} ${line} ${head[0]},${h}`} fill="url(#area)" />
        <polyline points={line} fill="none" stroke={GOLD} strokeWidth={10} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={head[0]} cy={head[1]} r={r} fill={WHITE} />
      </svg>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 14, color: TEXT }}>
        <span style={{ fontFamily: BODY, fontWeight: 500, fontSize: 40, opacity: 0.8 }}>{d.period}</span>
        <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 62, fontVariantNumeric: 'tabular-nums', transform: `scale(${1 + Math.sin(points * Math.PI) * 0.08})`, transformOrigin: 'right center' }}>{now.toLocaleString('pt-BR')} pontos</span>
      </div>
      {d.lines.map((l, i) => (
        <Card key={i} from={cues[i + 2] - 4}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 24, marginTop: 24, fontFamily: BODY, fontWeight: 700, fontSize: 50, lineHeight: 1.2, color: TEXT }}><div style={{ width: 14, height: 52, borderRadius: 7, background: GOLD, flexShrink: 0 }} />{l}</div>
        </Card>
      ))}
    </Body>
  )
}

// Each stock's bar is as long as its change, against the biggest of the scene.
const Movers = ({ d, cues }: { d: Extract<Scene, { type: 'movers' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const most = Math.max(...d.stocks.map(s => Math.abs(s.change)))
  return (
    <Body bottom={NOTICE}>
      <Title text={d.title} size={116} />
      <div style={{ marginTop: 26 }}>
        {d.stocks.map((s, i) => {
          const from = cues[i + 1] - 4
          const grow = interpolate(f, [from + 8, from + 34], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) })
          return (
            <Card key={s.ticker} from={from} side={i % 2 ? -1 : 1}>
              <div style={{ background: WHITE, borderRadius: 40, padding: '30px 36px', marginTop: 26, color: DEEP }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 28 }}>
                  <Badge s={s} size={128} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(66, 560 / s.name.length), lineHeight: 1.05, letterSpacing: -1, whiteSpace: 'nowrap' }}>{s.name}</div>
                    <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 38, marginTop: 6 }}>{s.ticker} · {s.price}</div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontFamily: HEAD, fontWeight: 800, fontSize: 72, letterSpacing: -2, color: tone(s.change), fontVariantNumeric: 'tabular-nums' }}><Arrow change={s.change} size={46} color={tone(s.change)} />{short(s.change * grow, grow === 1)}</div>
                </div>
                <div style={{ height: 16, borderRadius: 8, background: '#e6e9f0', marginTop: 24 }}><div style={{ height: 16, borderRadius: 8, width: `${Math.abs(s.change) / most * grow * 100}%`, background: tone(s.change) }} /></div>
                {s.why && <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 38, lineHeight: 1.2, marginTop: 20 }}>{s.why}</div>}
              </div>
            </Card>
          )
        })}
      </div>
    </Body>
  )
}

const News = ({ d, cues }: { d: Extract<Scene, { type: 'news' }>; cues: number[] }) => (
  <Body bottom={NOTICE}>
    <Title text={d.title} />
    <div style={{ marginTop: 30 }}>
      {d.items.map((it, i) => (
        <Card key={i} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 36, background: WHITE, borderRadius: 44, padding: '40px 36px', marginTop: 30, color: DEEP }}>
            <div style={{ width: 230, flexShrink: 0, borderRadius: 30, padding: '30px 0', background: GOLD, textAlign: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(68, 400 / it.tag.length), letterSpacing: -1, whiteSpace: 'nowrap' }}>{it.tag}</div>
            <div>
              <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 64, lineHeight: 1.05, letterSpacing: -1 }}>{it.name}</div>
              <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 42, lineHeight: 1.25, marginTop: 10, textWrap: 'balance' }}>{it.text}</div>
            </div>
          </div>
        </Card>
      ))}
    </div>
  </Body>
)

const End = ({ s, cues }: { s: BolsaScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const a = useEnter(0, 13)
  const b = useEnter(cues[1], 12)
  const pulse = 1 + Math.max(0, Math.sin((f - cues[1]) / 7)) * 0.03
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Logo file="bolsa/simbolo" style={{ width: 600, transform: `translateX(${(1 - a) * -900}px)` }} />
      <Logo file="bolsa/nome" style={{ width: 820, marginTop: 60, opacity: a }} />
      <div style={{ marginTop: 100, padding: '40px 90px', borderRadius: 999, background: GOLD, color: DEEP, fontFamily: HEAD, fontWeight: 800, fontSize: 68, transform: `scale(${b * pulse})` }}>Siga a gente no Insta</div>
      <div style={{ marginTop: 40, fontFamily: BODY, fontWeight: 700, fontSize: 52, color: TEXT, opacity: b }}>{s.site}</div>
    </AbsoluteFill>
  )
}

export const Bolsa = (p: BolsaProps) => {
  const { script: s, voice } = p
  const len = lengths(p)
  const starts = len.map((_, i) => len.slice(0, i).reduce((a, b) => a + b, 0))
  return (
    <LookContext.Provider value={LOOK}><Day.Provider value={isDay(s)}>
      <AbsoluteFill style={shades(DARK, LIGHT, s)}>
        <Background />
        {s.scenes.slice(0, voice.length).map((d, i) => {
          const cues = voice[i].cues.map(c => c + 5)
          return (
            <Sequence key={i} from={starts[i]} durationInFrames={len[i]}>
              <Air>
              {d.type !== 'intro' && d.type !== 'end' && <Header s={s} />}
              {d.type === 'intro' && <Intro s={s} cues={cues} />}
              {d.type === 'index' && <Index d={d} cues={cues} />}
              {d.type === 'movers' && <Movers d={d} cues={cues} />}
              {d.type === 'news' && <News d={d} cues={cues} />}
              {d.type === 'end' && <End s={s} cues={cues} />}
              </Air>
              <Sequence from={5}><Html5Audio src={staticFile(voice[i].src)} /></Sequence>
            </Sequence>
          )
        })}
        <Air><Notice /></Air>
        {starts.slice(1).map(at => <Sequence key={at} from={at - WIPE / 2} durationInFrames={WIPE + 2}><Wipe /></Sequence>)}
      </AbsoluteFill>
    </Day.Provider></LookContext.Provider>
  )
}

export const bolsaDuration = (p: BolsaProps) => p.script.seconds * FPS
