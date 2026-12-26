import { AbsoluteFill, Html5Audio, Img, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { Air, BODY, Body, Card, FPS, HEAD, HEADER, LookContext, WIPE, Wipe, lengths, useEnter } from './Time'
import type { Look, TeamVoice } from './Time'

// A team's curiosity: one story told in 1:15 (src/times/<team>-curiosidade-<n>.json, written and checked by hand).
// It must not look like the daily recap in the profile's grid: the color of the team's second shirt behind it ("back"), a question
// instead of the date, and the "Curiosidade" tag with its number.

// photos are free ones, in public/curiosidades, with the credit on the screen
type Photo = { src: string; credit: string; at?: number; dy?: number }
type Shirt = { body: string; trim: string; label: string }
type Side = { flag?: string; crest?: string; label: string; goals?: number } // goals: already scored when the scene opens
type Scene =
  | { type: 'intro' | 'end'; say: string; question?: string }
  | { type: 'fact'; extra?: boolean; say: string; title: string; big: string; label: string; photo?: Photo; flag?: string; items: string[] } // one item for each part after the first two
  | { type: 'shirt'; extra?: boolean; say: string; title: string; photo: Photo; to: Shirt; items: string[] } // changes with the second part
  | { type: 'goals'; extra?: boolean; roar?: number; say: string; title: string; home: Side; away: Side; tag?: string; scorers: { name: string; tag?: string; side?: 'away' }[] } // one goal with each part after the first
export type CuriosidadeScript = { team: string; crest: string; color: string; back: string; number: number; question: string; kicker: string; shirt?: Shirt; photo?: Photo; // the picture on the cover
  seconds: number; scenes: Scene[] }
export type CuriosidadeProps = { script: CuriosidadeScript; voice: TeamVoice }

const LIME = '#c6ff0a'
// a dark back (Flamengo's black shirt) turns the letters white
const dark = (s: CuriosidadeScript) => parseInt(s.back.slice(1, 3), 16) < 128
const ink = (s: CuriosidadeScript) => (dark(s) ? WHITE : INK)
const main = (s: CuriosidadeScript) => (dark(s) ? WHITE : s.color)
const card = (s: CuriosidadeScript) => `color-mix(in srgb, ${s.color} ${dark(s) ? 30 : 12}%, ${s.back})`
const INK = '#10150f'
const WHITE = '#ffffff'

const Background = ({ color, back }: { color: string; back: string }) => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: back, overflow: 'hidden' }}>
      {Array.from({ length: 7 }, (_, i) => (
        <div key={i} style={{ position: 'absolute', left: (i % 2 ? 620 : -40) + Math.sin(f / 50 + i) * 20, top: -160 + i * 300, fontFamily: HEAD, fontWeight: 800, fontSize: 560, lineHeight: 1, color, opacity: parseInt(back.slice(1, 3), 16) < 128 ? 0.22 : 0.07, transform: `rotate(${(i % 2 ? 14 : -12) + Math.sin(f / 60 + i * 2) * 4}deg)` }}>?</div>
      ))}
    </AbsoluteFill>
  )
}

const file = (name: string) => staticFile(`curiosidades/${name}`)
const Credit = ({ text }: { text: string }) => <div style={{ position: 'absolute', right: 0, bottom: 0, background: 'rgba(0,0,0,.62)', color: WHITE, fontFamily: BODY, fontWeight: 500, fontSize: 24, padding: '6px 16px', borderTopLeftRadius: 16 }}>{text}</div>
const Picture = ({ p, height }: { p: Photo; height: number }) => {
  const f = useCurrentFrame()
  return (
    <div style={{ position: 'relative', height, overflow: 'hidden' }}>
      <Img src={file(p.src)} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: `${p.at ?? 50}% ${p.dy ?? 50}%`, transform: `scale(${1.02 + f * 0.00035})` }} />
      <Credit text={p.credit} />
    </div>
  )
}

const ShirtArt = ({ s, width }: { s: Shirt; width: number }) => (
  <svg viewBox="0 0 200 190" style={{ width, display: 'block', overflow: 'visible' }}>
    <path d="M68 10 L22 30 L2 78 L36 94 L48 70 L48 182 L152 182 L152 70 L164 94 L198 78 L178 30 L132 10 Q100 40 68 10 Z" fill={s.body} stroke={INK} strokeWidth={5} strokeLinejoin="round" />
    <path d="M68 10 Q100 40 132 10 L122 7 Q100 25 78 7 Z M5.500 70 L39.500 86 L36 94 L2 78 Z M194.500 70 L160.500 86 L164 94 L198 78 Z" fill={s.trim} stroke={INK} strokeWidth={4} strokeLinejoin="round" />
  </svg>
)

const Tag = ({ s, size }: { s: CuriosidadeScript; size: number }) => (
  <div style={{ display: 'inline-flex', alignItems: 'center', gap: size * 0.4, background: s.color, borderRadius: size * 0.4, padding: `${size * 0.16}px ${size * 0.45}px`, fontFamily: HEAD, fontWeight: 800, fontSize: size, lineHeight: 1.15, whiteSpace: 'nowrap', color: WHITE }}>
    CURIOSIDADE<span style={{ color: LIME }}>#{s.number}</span>
  </div>
)
const Crest = ({ s, size }: { s: CuriosidadeScript; size: number }) => (
  <div style={{ width: size, height: size, borderRadius: '50%', background: WHITE, boxShadow: `0 0 0 ${size * 0.03}px ${s.color}`, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
    <Img src={staticFile(`escudos/${s.crest}.png`)} style={{ width: size * 0.84, height: size * 0.84, objectFit: 'contain' }} />
  </div>
)
// the brand has white letters: on yellow it needs a plate
const Brand = ({ s, width }: { s: CuriosidadeScript; width: number }) => (
  <div style={{ background: s.color, borderRadius: width * 0.08, padding: `${width * 0.05}px ${width * 0.08}px`, display: 'flex' }}><Img src={staticFile('nome-claro.png')} style={{ width }} /></div>
)

const Header = ({ s }: { s: CuriosidadeScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, display: 'flex', alignItems: 'center', gap: 24 }}>
    <Crest s={s} size={104} />
    <div style={{ flex: 1 }}><Tag s={s} size={44} /></div>
    <Brand s={s} width={240} />
  </div>
)

const Heading = ({ text, size: wanted, color, from = 2 }: { text: string; size: number; color: string; from?: number }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const size = Math.min(wanted, 920 / (0.6 * Math.max(...text.split(' ').map(w => w.length))))
  return (
    <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: size, lineHeight: 1.02, letterSpacing: -size * 0.025, color, display: 'flex', flexWrap: 'wrap', columnGap: size * 0.22 }}>
      {text.split(' ').map((w, i) => {
        const e = spring({ frame: f - from - i * 3, fps, config: { damping: 18, mass: 0.6 } })
        return <span key={i} style={{ overflow: 'hidden', paddingBottom: size * 0.14, marginBottom: -size * 0.14 }}><span style={{ display: 'inline-block', transform: `translateY(${(1 - e) * 120}%)` }}>{w}</span></span>
      })}
    </div>
  )
}

// Ends as the cover, still: the question, and the shirt that answers it.
const Intro = ({ s, cues }: { s: CuriosidadeScript; cues: number[] }) => {
  const tag = useEnter(0, 13)
  const shirt = useEnter(cues[1] - 4, 12)
  const crest = useEnter(8, 13)
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 305, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ transform: `scale(${tag})`, transformOrigin: 'left center' }}><Tag s={s} size={92} /></div>
        <div style={{ transform: `scale(${crest})` }}><Crest s={s} size={170} /></div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 505 }}><Heading text={s.question} size={186} color={main(s)} from={4} /></div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: s.photo ? 1090 : 1120, height: s.photo ? 470 : 440, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ transform: `scale(${shirt}) rotate(${(1 - shirt) * -40 - (s.shirt ? 6 : 3)}deg)`, filter: 'drop-shadow(0 16px 0 rgba(16,21,15,.18))' }}>
          {s.shirt && <ShirtArt s={s.shirt} width={440} />}
          {s.photo && <div style={{ width: 560, border: `10px solid ${s.color}`, borderRadius: 36, overflow: 'hidden' }}><Picture p={s.photo} height={410} /></div>}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 34, opacity: shirt }}>
          <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: s.photo ? 72 : 88, lineHeight: 1, textAlign: 'right', color: ink(s), whiteSpace: 'pre-line' }}>{s.kicker}</div>
          <Brand s={s} width={s.photo ? 260 : 310} />
        </div>
      </div>
    </AbsoluteFill>
  )
}

const Items = ({ items, cues, s }: { items: string[]; cues: number[]; s: CuriosidadeScript }) => <>{items.map((t, i) => (
  <Card key={i} from={cues[i] - 5} side={i % 2 ? -1 : 1}>
    <div style={{ marginTop: 24, background: card(s), borderRadius: 34, borderLeft: `18px solid ${s.color}`, padding: '26px 36px', fontFamily: HEAD, fontWeight: 700, fontSize: 62, lineHeight: 1.1, color: ink(s) }}>{t}</div>
  </Card>
))}</>

const Fact = ({ s, d, cues }: { s: CuriosidadeScript; d: Extract<Scene, { type: 'fact' }>; cues: number[] }) => {
  const e = useEnter(cues[1] - 5, 11)
  return (
    <Body>
      <Heading text={d.title} size={118} color={ink(s)} />
      <div style={{ marginTop: 30, borderRadius: 48, background: s.color, color: WHITE, textAlign: 'center', overflow: 'hidden', transform: `scale(${0.6 + e * 0.4})`, opacity: Math.min(1, e * 1.5) }}>
        {d.photo && <Picture p={d.photo} height={430} />}
        <div style={{ padding: d.photo ? '4px 40px 26px' : '30px 40px 40px' }}>
        {d.flag && <Img src={file(d.flag)} style={{ height: 210, borderRadius: 18, marginTop: 14 }} />}
        <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(d.photo ? 210 : 330, 1500 / d.big.length), lineHeight: 1.08, paddingBottom: /[gjpqy]/.test(d.big) ? 44 : 0, letterSpacing: -2, color: LIME, whiteSpace: 'nowrap' }}>{d.big}</div>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 52, lineHeight: 1.2 }}>{d.label}</div>
        </div>
      </div>
      <Items items={d.items} cues={cues.slice(2)} s={s} />
    </Body>
  )
}

const ShirtScene = ({ s, d, cues }: { s: CuriosidadeScript; d: Extract<Scene, { type: 'shirt' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const e = useEnter(0, 13)
  const change = Math.min(1, Math.max(0, (f - cues[1] + 4) / 14))
  return (
    <Body>
      <Heading text={d.title} size={118} color={ink(s)} />
      <div style={{ position: 'relative', marginTop: 26, height: 620, borderRadius: 48, overflow: 'hidden', background: s.color, transform: `scale(${e})` }}>
        <Picture p={d.photo} height={620} />
        <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(160deg, color-mix(in srgb, ${s.color} 80%, white), ${s.color})`, clipPath: `circle(${change * 75}% at 50% 50%)`, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
          <div style={{ transform: `scale(${0.6 + change * 0.4})` }}><ShirtArt s={d.to} width={450} /></div>
          <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 50, color: WHITE, marginTop: 18 }}>{d.to.label}</div>
        </div>
      </div>
      <Items items={d.items} cues={cues.slice(2)} s={s} />
    </Body>
  )
}

const Goals = ({ s, d, cues }: { s: CuriosidadeScript; d: Extract<Scene, { type: 'goals' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const e = useEnter(0, 13)
  const at = cues.slice(1, 1 + d.scorers.length)
  const goals = at.filter(c => f >= c).length
  const score = (side: 'home' | 'away') => (d[side].goals ?? 0) + d.scorers.slice(0, goals).filter(g => (g.side ?? 'home') === side).length
  const hit = goals ? spring({ frame: f - at[goals - 1], fps, config: { damping: 9, mass: 0.6 } }) : 1
  const side = (t: Side) => <div style={{ width: 250, textAlign: 'center' }}>{t.flag ? <Img src={file(t.flag)} style={{ width: 250, height: 170, objectFit: 'cover', borderRadius: 18, display: 'block' }} />
      : <div style={{ width: 200, height: 200, margin: '0 auto', borderRadius: '50%', background: WHITE, display: 'flex', alignItems: 'center', justifyContent: 'center' }}><Img src={staticFile(`escudos/${t.crest}.png`)} style={{ width: 160, height: 160, objectFit: 'contain' }} /></div>}<div style={{ marginTop: 16, fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(54, 430 / t.label.length), color: WHITE, whiteSpace: 'nowrap' }}>{t.label}</div></div>
  return (
    <Body>
      <Heading text={d.title} size={118} color={ink(s)} />
      <div style={{ marginTop: 28, borderRadius: 48, background: s.color, padding: '46px 34px 34px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', transform: `scale(${e})` }}>
        {side(d.home)}
        <div style={{ display: 'flex', alignItems: 'center', gap: 22, fontFamily: HEAD, fontWeight: 800, fontSize: 210, lineHeight: 1, color: WHITE, fontVariantNumeric: 'tabular-nums' }}>
          <span style={{ color: LIME, transform: `scale(${1.5 - hit * 0.5})` }}>{score('home')}</span><span style={{ fontSize: 90, opacity: 0.7 }}>x</span><span>{score('away')}</span>
        </div>
        {side(d.away)}
      </div>
      {d.scorers.map((n, i) => (
        <Card key={i} from={at[i] - 3} side={i % 2 ? -1 : 1}>
          <div style={{ marginTop: 22, background: card(s), borderRadius: 34, padding: '20px 36px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(70, 1500 / n.name.length), color: ink(s) }}>{n.name}<span style={{ background: s.color, color: WHITE, borderRadius: 20, padding: '4px 26px', fontSize: 52 }}>{n.tag ?? 'GOL'}</span></div>
        </Card>
      ))}
    </Body>
  )
}

const End = ({ s, d, cues }: { s: CuriosidadeScript; d: { question?: string }; cues: number[] }) => {
  const a = useEnter(0, 13)
  const b = useEnter(cues[1] - 4, 12)
  const c = useEnter(cues[2] - 4, 12)
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center', gap: 60, textAlign: 'center' }}>
      <div style={{ transform: `scale(${a})` }}><Crest s={s} size={330} /></div>
      <div style={{ width: 920, fontFamily: HEAD, fontWeight: 800, fontSize: 150, lineHeight: 1.02, letterSpacing: -4, color: main(s), opacity: b, transform: `scale(${0.8 + b * 0.2})` }}>{d.question}</div>
      <div style={{ padding: '34px 80px', borderRadius: 999, background: s.color, color: WHITE, fontFamily: HEAD, fontWeight: 800, fontSize: 68, transform: `scale(${c})` }}>Siga a gente no Insta</div>
      <div style={{ opacity: a }}><Brand s={s} width={420} /></div>
    </AbsoluteFill>
  )
}

export const Curiosidade = (p: CuriosidadeProps) => {
  const { script: s, voice } = p
  const len = lengths(p)
  const starts = len.map((_, i) => len.slice(0, i).reduce((a, b) => a + b, 0))
  const look: Look = { accent: LIME, brand: '', wipe: [s.color, LIME] }
  return (
    <LookContext.Provider value={look}>
      <AbsoluteFill>
        <Background color={s.color} back={s.back} />
        {s.scenes.slice(0, voice.length).map((d, i) => {
          const cues = voice[i].cues.map(c => c + 5)
          return (
            <Sequence key={i} from={starts[i]} durationInFrames={len[i]}>
              <Air>
                {d.type !== 'intro' && d.type !== 'end' && <Header s={s} />}
                {d.type === 'intro' && <Intro s={s} cues={cues} />}
                {d.type === 'fact' && <Fact s={s} d={d} cues={cues} />}
                {d.type === 'shirt' && <ShirtScene s={s} d={d} cues={cues} />}
                {d.type === 'goals' && <Goals s={s} d={d} cues={cues} />}
                {d.type === 'end' && <End s={s} d={d} cues={cues} />}
              </Air>
              <Sequence from={5}><Html5Audio src={staticFile(voice[i].src)} /></Sequence>
            </Sequence>
          )
        })}
        {starts.slice(1).map(at => <Sequence key={at} from={at - WIPE / 2} durationInFrames={WIPE + 2}><Wipe /></Sequence>)}
      </AbsoluteFill>
    </LookContext.Provider>
  )
}

export const curiosidadeDuration = (p: CuriosidadeProps) => p.script.seconds * FPS
