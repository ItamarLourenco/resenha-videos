import { AbsoluteFill, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { Day, FRAME, Logo, TEXT, isDay, shades } from './Day'
import { Air, BODY, Body, Card, FPS, HEAD, HEADER, LookContext, Title, WIPE, Wipe, clamp, lengths, useEnter } from './Time'
import type { Look, TeamVoice } from './Time'

// Resenha Fofocas: narrated summary of the day's celebrity news (9:16), 1:15 for the feeds and 60 s for the story,
// like Giro do Mundo (Mundo.tsx). online/write_gossip.py writes src/times/fofocas.json. A person without a free
// photo gets a card with the name.

export type Person = { name: string; photo?: string; credit?: string }
type Scene =
  | { type: 'intro' | 'end'; say: string }
  | { type: 'story'; extra?: boolean; say: string; title: string; people: Person[]; beats: { big: string; text: string }[]; sources: string }
  | { type: 'quick'; say: string; title: string; items: (Person & { text: string })[]; sources: string }
export type FofocasScript = { date: string; edition?: string; seconds: number; cover: { topics: string[]; faces: Person[] }; scenes: Scene[] }
export type FofocasProps = { script: FofocasScript; voice: TeamVoice }

const PURPLE = '#5a14a8'
const NIGHT = '#23094a'
const YELLOW = '#ffd21f'
const PINK = '#ff2f87'
const WHITE = '#ffffff'
const LOOK: Look = { accent: YELLOW, brand: '', wipe: [YELLOW, PINK] }

const Star = ({ size, color }: { size: number; color: string }) => (
  <svg width={size} height={size} viewBox="-50 -50 100 100"><path d="M0 -50 L12 -12 L50 0 L12 12 L0 50 L-12 12 L-50 0 L-12 -12 Z" fill={color} /></svg>
)

// Stars twinkle and drift up behind everything.
const DARK = { top: PURPLE, bottom: NIGHT, text: WHITE, frame: WHITE, line: WHITE }
const LIGHT = { top: '#ffffff', bottom: '#dcc3f8', text: NIGHT, frame: NIGHT, line: PINK }

const Background = () => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: `linear-gradient(165deg, var(--top), var(--bottom) 78%)`, overflow: 'hidden' }}>
      {Array.from({ length: 16 }, (_, i) => (
        <div key={i} style={{ position: 'absolute', left: (i * 227) % 1080 - 40, top: 2000 - ((f * (0.7 + (i % 4) * 0.35) + i * 331) % 2250), opacity: 0.1 + 0.09 * Math.sin(f / 14 + i * 2), transform: `rotate(${f * 0.4 + i * 30}deg)` }}>
          <Star size={50 + (i * 47) % 130} color={i % 3 ? YELLOW : PINK} />
        </div>
      ))}
    </AbsoluteFill>
  )
}

const Header = ({ s }: { s: FofocasScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, height: 104, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
      <Logo file="fofocas/simbolo" style={{ height: 104 }} />
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, lineHeight: 1.2, color: TEXT }}>Famosos do dia<br /><span style={{ fontWeight: 500, opacity: 0.8 }}>{s.date}{s.edition && ` · ${s.edition}`}</span></div>
    </div>
    <Logo file="fofocas/nome" style={{ width: 380 }} />
  </div>
)

// Faces are near the top of a portrait; in a wide photo the position changes nothing.
// `whole` shows all of the photo over a blurred copy of it: in a wide frame a portrait would lose the forehead.
export const Photo = ({ p, tag, whole, folder = 'fofocas', tint = YELLOW, ink = NIGHT }: { p: Person; tag: number; whole?: boolean; folder?: string; tint?: string; ink?: string }) => {
  const f = useCurrentFrame()
  const longest = Math.max(...p.name.split(' ').map(w => w.length))
  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden', background: `linear-gradient(140deg, ${PINK}, ${PURPLE})` }}>
      {p.photo
        ? <>
            {whole && <Img src={staticFile(`${folder}/${p.photo}.jpg`)} style={{ position: 'absolute', width: '100%', height: '100%', objectFit: 'cover', filter: 'blur(28px) brightness(.7)', transform: 'scale(1.15)' }} />}
            <Img src={staticFile(`${folder}/${p.photo}.jpg`)} style={{ position: 'absolute', width: '100%', height: '100%', objectFit: whole ? 'contain' : 'cover', objectPosition: whole ? '50% 50%' : '50% 18%', transform: `scale(${1.01 + f * 0.0003})`, transformOrigin: '50% 25%' }} />
          </>
        : <div style={{ position: 'absolute', inset: 0, bottom: tag * 1.4, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <div style={{ position: 'absolute', transform: `rotate(${f * 0.5}deg)`, opacity: 0.35 }}><Star size={tag * 6} color={tint} /></div>
            <div style={{ position: 'relative', padding: '0 20px', textAlign: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(tag * 2.2, (tag * 13) / longest), lineHeight: 1, color: WHITE }}>{p.name}</div>
          </div>}
      {p.credit && <div style={{ position: 'absolute', right: 12, top: 12, padding: '3px 12px', borderRadius: 10, background: 'rgba(0,0,0,.6)', fontFamily: BODY, fontWeight: 500, fontSize: Math.max(18, tag * 0.42), lineHeight: 1.15, maxWidth: 'calc(100% - 24px)', boxSizing: 'border-box', textAlign: 'right', color: WHITE }}>{p.credit}</div>}
      {p.photo && <div style={{ position: 'absolute', left: 0, bottom: 0, maxWidth: '100%', boxSizing: 'border-box', padding: `${tag * 0.12}px ${tag * 0.5}px`, borderTopRightRadius: tag * 0.5, background: tint, fontFamily: HEAD, fontWeight: 800, fontSize: tag, lineHeight: 1.15, color: ink, whiteSpace: 'nowrap' }}>{p.name}</div>}
    </div>
  )
}

const Sources = ({ text }: { text: string }) => <div style={{ marginTop: 20, fontFamily: BODY, fontWeight: 500, fontSize: 30, color: TEXT, opacity: 0.8 }}>Fontes: {text}</div>

// Ends as the cover (see Intro in Time.tsx).
const Intro = ({ s, cues }: { s: FofocasScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const hit = spring({ frame: f, fps, config: { damping: 13, mass: 0.9 } })
  const move = spring({ frame: f - 16, fps, config: { damping: 18, mass: 0.7 } })
  const date = useEnter(24, 13)
  const mix = (a: number, b: number) => a + (b - a) * move
  return (
    <AbsoluteFill>
      <Logo file="fofocas/simbolo" style={{ position: 'absolute', left: mix(140, 80), top: mix(620, 308), width: mix(800, 295), transform: `translateX(${(1 - hit) * -1000}px)` }} />
      <div style={{ position: 'absolute', left: 405, right: 80, top: 308, height: 228, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 20, opacity: date }}>
        <Logo file="fofocas/nome" style={{ width: 595 }} />
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 50, color: TEXT }}>{s.edition ? `Edição da ${s.edition}` : 'Os famosos de hoje'}</div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 565, height: 270, borderRadius: 44, background: YELLOW, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${date})`,
        fontFamily: HEAD, fontWeight: 800, fontSize: 300, letterSpacing: -10, color: NIGHT, fontVariantNumeric: 'tabular-nums' }}><span style={{ position: 'relative', top: -16 }}>{s.date.slice(0, 5)}</span></div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 855 }}>
        {s.cover.topics.map((t, i) => (
          <Card key={i} from={cues[1] + i * 6}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 28, height: 82 }}>
              <div style={{ width: 16, height: 54, borderRadius: 8, background: PINK, flexShrink: 0 }} />
              <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(66, 1750 / t.length), letterSpacing: -1, color: TEXT, whiteSpace: 'nowrap' }}>{t}</div>
            </div>
          </Card>
        ))}
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 1120, height: 470, display: 'flex', gap: 20 }}>
        {s.cover.faces.map((p, i) => (
          <div key={i} style={{ flex: '1 1 0', minWidth: 0 }}>
            <Card from={cues[1] + 10 + i * 6}>
              <div style={{ height: 470, borderRadius: 34, overflow: 'hidden', border: `6px solid ${FRAME}`, boxSizing: 'border-box' }}><Photo p={{ ...p, credit: undefined }} tag={Math.min(38, 480 / p.name.length)} /></div>
            </Card>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  )
}

const Story = ({ d, cues }: { d: Extract<Scene, { type: 'story' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const s = useEnter(3, 14)
  const from = d.beats.map((_, i) => cues[i + 1] - 5)
  const now = from.filter(c => f >= c).length - 1
  return (
    <Body>
      <Title text={d.title} size={96} />
      <div style={{ height: 700, marginTop: 20, borderRadius: 44, overflow: 'hidden', border: `7px solid ${FRAME}`, boxSizing: 'border-box', display: 'flex', gap: 7, background: WHITE, transform: `scale(${0.75 + s * 0.25})`, opacity: s }}>
        {d.people.map(p => <div key={p.name} style={{ flex: '1 1 0', minWidth: 0 }}><Photo p={p} tag={d.people.length > 1 ? 44 : 56} whole={d.people.length === 1} /></div>)}
      </div>
      <div style={{ position: 'relative', height: 230, marginTop: 22 }}>
        {now >= 0 && (
          <div key={now} style={{ position: 'absolute', inset: 0 }}>
            <Card from={from[now]} side={now % 2 ? -1 : 1}>
              <div style={{ height: 230, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'center', background: WHITE, borderRadius: 38, padding: '0 40px', color: NIGHT, borderLeft: `18px solid ${PINK}` }}>
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(76, 1850 / d.beats[now].big.length), lineHeight: 1.05, letterSpacing: -1 }}>{d.beats[now].big}</div>
                <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 46, lineHeight: 1.15, marginTop: 6, textWrap: 'balance' }}>{d.beats[now].text}</div>
              </div>
            </Card>
          </div>
        )}
      </div>
      <Sources text={d.sources} />
    </Body>
  )
}

const Quick = ({ d, cues }: { d: Extract<Scene, { type: 'quick' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} />
    {d.items.map((it, i) => (
      <Card key={i} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 34, background: WHITE, borderRadius: 40, padding: 22, marginTop: 26, color: NIGHT }}>
          <div style={{ width: 390, height: 370, flexShrink: 0, borderRadius: 26, overflow: 'hidden' }}><Photo p={it} tag={Math.min(38, 560 / it.name.length)} /></div>
          <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 64, lineHeight: 1.05, textWrap: 'balance' }}>{it.text}</div>
        </div>
      </Card>
    ))}
    <Sources text={d.sources} />
  </Body>
)

const End = ({ cues }: { cues: number[] }) => {
  const f = useCurrentFrame()
  const a = useEnter(0, 13)
  const b = useEnter(cues[1], 12)
  const pulse = 1 + Math.max(0, Math.sin((f - cues[1]) / 7)) * 0.03
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Logo file="fofocas/simbolo" style={{ width: 560, transform: `translateX(${(1 - a) * -1000}px)` }} />
      <Logo file="fofocas/nome" style={{ width: 820, marginTop: 50, opacity: a }} />
      <div style={{ marginTop: 80, padding: '36px 84px', borderRadius: 999, background: PINK, color: WHITE, fontFamily: HEAD, fontWeight: 800, fontSize: 76, transform: `scale(${b * pulse})` }}>Siga a gente no Insta</div>
      <div style={{ marginTop: 36, fontFamily: BODY, fontWeight: 700, fontSize: 48, color: TEXT, opacity: interpolate(b, [0, 1], [0, 1], clamp) }}>Qual te surpreendeu? Comenta!</div>
    </AbsoluteFill>
  )
}

export const Fofocas = (p: FofocasProps) => {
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
                {(d.type === 'story' || d.type === 'quick') && <Header s={s} />}
                {d.type === 'intro' && <Intro s={s} cues={cues} />}
                {d.type === 'story' && <Story d={d} cues={cues} />}
                {d.type === 'quick' && <Quick d={d} cues={cues} />}
                {d.type === 'end' && <End cues={cues} />}
              </Air>
              <Sequence from={5}><Html5Audio src={staticFile(voice[i].src)} /></Sequence>
            </Sequence>
          )
        })}
        {starts.slice(1).map(at => <Sequence key={at} from={at - WIPE / 2} durationInFrames={WIPE + 2}><Wipe /></Sequence>)}
      </AbsoluteFill>
    </Day.Provider></LookContext.Provider>
  )
}

export const fofocasDuration = (p: FofocasProps) => p.script.seconds * FPS
