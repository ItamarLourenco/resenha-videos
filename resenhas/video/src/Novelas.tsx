import { AbsoluteFill, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { Day, Edition, FRAME, Logo, TEXT, isDay, shades } from './Day'
import { Air, BODY, Body, Card, FPS, HEAD, HEADER, LookContext, Title, WIPE, Wipe, clamp, lengths, useEnter } from './Time'
import type { Look, TeamVoice } from './Time'
import { Photo } from './Fofocas'

// Narrated recap of last night's telenovelas (9:16, 1:15), with Resenha Novelas' brand. online/write_novelas.py writes
// src/times/novelas.json. The photos are free ones of the actors; a character without one gets a card with the name.
// What has not aired yet only appears in the "spoiler" scene, which opens with a warning.

type Character = { who: string; photo?: string; credit?: string }
type Scene =
  | { type: 'intro' | 'end'; say: string }
  | { type: 'novela'; say: string; title: string; name: string; chapter?: number | null; info: string; extra?: boolean; beats: (Character & { text: string })[] }
  | { type: 'spoiler'; extra?: boolean; say: string; title: string; items: (Character & { name: string; text: string })[] }
export type NovelasScript = { date: string; edition?: string; lead: string; site: string; seconds: number; cover: { topics: string[]; novelas: (Character & { name: string })[] }; scenes: Scene[] }
export type NovelasProps = { script: NovelasScript; voice: TeamVoice }

const PLUM = '#3a0d4a'
const NAVY = '#0a1230'
const PINK = '#e8197f'
const WHITE = '#ffffff'
const NOTICE = 350 // the scenes end above the notice at the bottom
const LOOK: Look = { accent: PINK, brand: '', wipe: [PINK, WHITE] }
const Face = ({ c, tag, whole }: { c: Character; tag: number; whole?: boolean }) => <Photo p={{ ...c, name: c.who }} tag={tag} whole={whole} folder="novelas" tint={PINK} ink={WHITE} />

// Soft lights drift up behind everything, like a stage.
const DARK = { top: PLUM, bottom: NAVY, text: WHITE, frame: WHITE, line: WHITE }
const LIGHT = { top: '#ffffff', bottom: '#ffc4de', text: NAVY, frame: NAVY, line: PINK }

const Background = () => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: `linear-gradient(165deg, var(--top), var(--bottom) 75%)`, overflow: 'hidden' }}>
      {Array.from({ length: 12 }, (_, i) => {
        const size = 60 + (i * 53) % 190
        return <div key={i} style={{ position: 'absolute', left: (i * 211) % 1080 - 60, top: 2000 - ((f * (0.9 + (i % 4) * 0.4) + i * 390) % 2300), width: size, height: size, borderRadius: '50%', background: i % 3 ? PINK : 'var(--line)', opacity: 0.09 }} />
      })}
    </AbsoluteFill>
  )
}

const Header = ({ s }: { s: NovelasScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
      <Logo file="novelas/simbolo" style={{ height: 104 }} />
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, lineHeight: 1.2, color: TEXT }}>Resumo do dia<br /><span style={{ fontWeight: 500, opacity: 0.8 }}>{s.date}{s.edition && ` · ${s.edition}`}</span></div>
    </div>
    <Logo file="novelas/nome" style={{ width: 380 }} />
  </div>
)

const Notice = () => (
  <div style={{ position: 'absolute', left: 80, right: 80, top: 1582, textAlign: 'center', fontFamily: BODY, fontWeight: 500, fontSize: 30, color: TEXT, opacity: 0.75 }}>Página de fãs. Fotos de arquivo dos atores.</div>
)

const Chapter = ({ n, size }: { n: number; size: number }) => (
  <div style={{ borderRadius: 999, background: PINK, color: WHITE, padding: `${size * 0.22}px ${size * 0.55}px`, fontFamily: HEAD, fontWeight: 800, fontSize: size, lineHeight: 1.1, whiteSpace: 'nowrap' }}>Cap. {n}</div>
)

// Ends as the cover: everything between y 240 and 1640, the date huge (see Intro in Time.tsx).
const Intro = ({ s, cues }: { s: NovelasScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const hit = spring({ frame: f, fps, config: { damping: 13, mass: 0.9 } })
  const move = spring({ frame: f - 16, fps, config: { damping: 18, mass: 0.7 } })
  const date = useEnter(24, 13)
  const mix = (a: number, b: number) => a + (b - a) * move
  return (
    <AbsoluteFill>
      <Logo file="novelas/simbolo" style={{ position: 'absolute', left: mix(140, 70), top: mix(600, 300), width: mix(800, 330), transform: `translateX(${(1 - hit) * -900}px)` }} />
      <div style={{ position: 'absolute', left: 425, top: 300, height: 254, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 22, opacity: date }}>
        <Logo file="novelas/nome" style={{ width: 575 }} />
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 46, color: TEXT }}>{s.lead}{!s.lead.includes('edição') && <Edition s={s} size={40} />}</div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 575, height: 285, borderRadius: 44, background: PINK, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${date})`,
        fontFamily: HEAD, fontWeight: 800, fontSize: 306, letterSpacing: -10, color: WHITE, fontVariantNumeric: 'tabular-nums' }}>{s.date.slice(0, 5)}</div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 885 }}>
        {s.cover.topics.map((t, i) => (
          <Card key={i} from={cues[1] + i * 6}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 28, height: 88 }}>
              <div style={{ width: 16, height: 56, borderRadius: 8, background: PINK, flexShrink: 0 }} />
              <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(66, 1500 / t.length), letterSpacing: -1, color: TEXT, whiteSpace: 'nowrap' }}>{t}</div>
            </div>
          </Card>
        ))}
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 1175, display: 'flex', gap: 22 }}>
        {s.cover.novelas.map((n, i) => (
          <div key={n.name} style={{ flex: '1 1 0', minWidth: 0 }}>
            <Card from={cues[2] - 2 + i * 5}>
              <div style={{ height: 375, borderRadius: 34, overflow: 'hidden', border: `6px solid ${FRAME}`, boxSizing: 'border-box', display: 'flex', flexDirection: 'column' }}>
                <div style={{ flex: 1, minHeight: 0 }}><Face c={{ ...n, credit: undefined }} tag={32} /></div>
                <div style={{ padding: '10px 0', background: WHITE, textAlign: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(34, 560 / n.name.length), color: NAVY, whiteSpace: 'nowrap' }}>{n.name}</div>
              </div>
            </Card>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  )
}

// The day's fact, then one character per beat, each entering with the words that tell it.
const Novela = ({ d, cues }: { d: Extract<Scene, { type: 'novela' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const s = useEnter(2, 14)
  const { fps } = useVideoConfig()
  const from = d.beats.map((_, i) => cues[i + 1] - 5)
  const now = from.filter(c => f >= c).length - 1
  return (
    <Body bottom={NOTICE}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', opacity: s }}>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 38, color: TEXT }}>{d.info}</div>
        {d.chapter && <Chapter n={d.chapter} size={42} />}
      </div>
      <Title text={d.title} size={98} />
      <div style={{ position: 'relative', height: 580, marginTop: 20, borderRadius: 44, overflow: 'hidden', border: `7px solid ${FRAME}`, boxSizing: 'border-box', transform: `scale(${0.75 + s * 0.25})`, opacity: s, background: `linear-gradient(140deg, ${PINK}, ${PLUM})` }}>
        <div style={{ position: 'absolute', inset: 0, padding: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: 150, lineHeight: 1, letterSpacing: -3, color: WHITE, textWrap: 'balance' }}>{d.name}</div>
        {d.beats.map((b, i) => {
          const enter = spring({ frame: f - from[i], fps, config: { damping: 20, mass: 0.6 } })
          return f >= from[i] && <div key={i} style={{ position: 'absolute', inset: 0, transform: `translateX(${(1 - enter) * 100}%)` }}><Face c={b} tag={56} whole /></div>
        })}
      </div>
      <div style={{ position: 'relative', height: 190, marginTop: 22 }}>
        {now >= 0 && (
          <div key={now} style={{ position: 'absolute', inset: 0 }}>
            <Card from={from[now]} side={now % 2 ? -1 : 1}>
              <div style={{ height: 190, boxSizing: 'border-box', display: 'flex', alignItems: 'center', background: WHITE, borderRadius: 38, padding: '0 40px', color: NAVY, borderLeft: `18px solid ${PINK}`, fontFamily: HEAD, fontWeight: 800, fontSize: 64, lineHeight: 1.08, letterSpacing: -1, textWrap: 'balance' }}>{d.beats[now].text}</div>
            </Card>
          </div>
        )}
      </div>
    </Body>
  )
}

const Spoiler = ({ d, cues }: { d: Extract<Scene, { type: 'spoiler' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const blink = 0.75 + 0.25 * Math.sin(f / 4)
  return (
    <Body bottom={NOTICE}>
      <div style={{ display: 'inline-block', borderRadius: 24, background: '#ffd21f', color: NAVY, padding: '16px 36px', marginBottom: 26, fontFamily: HEAD, fontWeight: 800, fontSize: 56, opacity: interpolate(f, [0, 6], [0, 1], clamp) * (f < 60 ? blink : 1) }}>Alerta de spoiler!</div>
      <Title text={d.title} />
      <div style={{ marginTop: 20 }}>
        {d.items.map((it, i) => (
          <Card key={it.name} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 32, background: WHITE, borderRadius: 40, padding: 20, marginTop: 20, color: NAVY }}>
              <div style={{ width: 330, height: 235, borderRadius: 26, overflow: 'hidden', flexShrink: 0 }}><Face c={it} tag={32} /></div>
              <div>
                <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, color: '#b80f62' }}>{it.name}</div>
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 50, lineHeight: 1.1, letterSpacing: -1, marginTop: 8, textWrap: 'balance' }}>{it.text}</div>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </Body>
  )
}

const End = ({ s, cues }: { s: NovelasScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const a = useEnter(0, 13)
  const b = useEnter(cues[1], 12)
  const pulse = 1 + Math.max(0, Math.sin((f - cues[1]) / 7)) * 0.03
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Logo file="novelas/simbolo" style={{ width: 600, transform: `translateX(${(1 - a) * -900}px)` }} />
      <Logo file="novelas/nome" style={{ width: 820, marginTop: 60, opacity: a }} />
      <div style={{ marginTop: 100, padding: '40px 90px', borderRadius: 999, background: PINK, color: WHITE, fontFamily: HEAD, fontWeight: 800, fontSize: 68, transform: `scale(${b * pulse})` }}>Siga a gente no Insta</div>
      <div style={{ marginTop: 40, fontFamily: BODY, fontWeight: 700, fontSize: 52, color: TEXT, opacity: b }}>{s.site}</div>
    </AbsoluteFill>
  )
}

export const Novelas = (p: NovelasProps) => {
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
              {d.type === 'novela' && <Novela d={d} cues={cues} />}
              {d.type === 'spoiler' && <Spoiler d={d} cues={cues} />}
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

export const novelasDuration = (p: NovelasProps) => p.script.seconds * FPS
