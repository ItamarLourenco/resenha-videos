import type { CSSProperties, ReactNode } from 'react'
import { AbsoluteFill, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { BODY, Body, Card, FPS, HEAD, LookContext, WIPE, Wipe, clamp, lengths, useEnter, HEADER, Air } from './Time'
import type { Look, TeamVoice } from './Time'

// One-minute golden recap of a team's year (9:16). Same voice files and cues as the team videos (Time.tsx);
// the script is src/times/<team>-recap.json.

type Scene =
  | { type: 'intro' | 'end'; say: string }
  | { type: 'title'; say: string; cup: string; kicker?: string; tag: string; when: string; rival: string; score: string; line: string }
  | { type: 'wins'; say: string; title: string; games: { rival: string; name: string; score: string }[] }
  | { type: 'numbers'; say: string; title: string; items: { n: number; suffix?: string; label: string }[] }
  | { type: 'facts'; say: string; title: string; items: { big: string; text: string }[] }
  | { type: 'scorers'; say: string; title: string; total: number; items: { place: string; name: string; n: number }[] }
export type RecapScript = { team: string; crest: string; color: string; dark: string; year: string; profile: string; seconds: number; cover: { question: string; titles: string[]; line: string }; scenes: Scene[] }
export type RecapProps = { script: RecapScript; voice: TeamVoice }

const GOLD = '#f2c14e'
const DARK = '#1c1200'
const LOOK: Look = { accent: GOLD, brand: '-pb', wipe: ['#b57a12', '#ffe9a3'] }

// Letters in gold leaf, with a light that keeps crossing them.
const Gold = ({ children, style }: { children: ReactNode; style: CSSProperties }) => {
  const f = useCurrentFrame()
  return (
    <div style={{ fontFamily: HEAD, fontWeight: 800, lineHeight: 1, whiteSpace: 'nowrap', padding: '0 0.06em', backgroundImage: 'linear-gradient(105deg, #c98a1b 0%, #f7d774 22%, #fffbe3 34%, #f2c14e 46%, #c98a1b 64%, #f7d774 82%, #c98a1b 100%)',
      backgroundSize: '260% 100%', backgroundPosition: `${200 - ((f * 1.6) % 200)}% 0`, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent', ...style }}>{children}</div>
  )
}

const Disc = ({ name, size }: { name: string; size: number }) => (
  <div style={{ width: size, height: size, flexShrink: 0, borderRadius: '50%', background: '#fff', border: `${size * 0.035}px solid ${GOLD}`, boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
    {name.startsWith('txt:')
      ? <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: size * Math.min(0.25, 1.7 / (name.length - 4)), color: DARK }}>{name.slice(4)}</span>
      : <Img src={staticFile(`escudos/${name}.png`)} style={{ width: size * 0.8, height: size * 0.8, objectFit: 'contain' }} />}
  </div>
)

const Background = ({ s }: { s: RecapScript }) => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 32%, ${s.color}, ${s.dark} 72%)`, overflow: 'hidden' }}>
      {Array.from({ length: 12 }, (_, i) => (
        <div key={i} style={{ position: 'absolute', left: 540, top: 620, width: 1700, height: 120, transformOrigin: '0 50%', transform: `rotate(${i * 30 + f * 0.12}deg)`, background: `linear-gradient(90deg, ${GOLD}, transparent)`, clipPath: 'polygon(0 50%, 100% 0, 100% 100%)', opacity: 0.1 }} />
      ))}
      {Array.from({ length: 46 }, (_, i) => {
        const y = ((i * 173 + f * (3 + (i % 5) * 0.9)) % 2100) - 90
        return <div key={i} style={{ position: 'absolute', left: (i * 257) % 1080 + Math.sin(f / 18 + i) * 26, top: y, width: 10 + (i % 3) * 6, height: 18 + (i % 4) * 5, background: i % 4 ? GOLD : '#fff3bf', opacity: 0.55, transform: `rotate(${f * (2 + (i % 4)) + i * 40}deg) scaleX(${Math.cos(f / 9 + i)})` }} />
      })}
    </AbsoluteFill>
  )
}

const Header = ({ s }: { s: RecapScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
      <Disc name={s.crest} size={108} />
      <Gold style={{ fontSize: 66 }}>RECAP {s.year}</Gold>
    </div>
    <Img src={staticFile('nome-claro-pb.png')} style={{ width: 300 }} />
  </div>
)

// Ends as the cover: everything between y 305 and 1615.
const Intro = ({ s, cues }: { s: RecapScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const pop = (from: number, damping = 12) => spring({ frame: f - from, fps, config: { damping, mass: 0.8 } })
  return (
    <AbsoluteFill style={{ alignItems: 'center' }}>
      <div style={{ position: 'absolute', top: 305, transform: `scale(${pop(0)})` }}><Disc name={s.crest} size={200} /></div>
      <div style={{ position: 'absolute', top: 500, transform: `scale(${2.2 - 1.2 * pop(12, 15)})`, opacity: interpolate(f, [12, 18], [0, 1], clamp) }}><Gold style={{ fontSize: 395 }}>RECAP</Gold></div>
      <div style={{ position: 'absolute', top: 880, opacity: pop(22), transform: `translateY(${(1 - pop(22)) * 70}px)`, fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(110, 2230 / s.cover.question.length), lineHeight: 1.1, color: '#fff', whiteSpace: 'nowrap' }}>{s.cover.question}</div>
      <div style={{ position: 'absolute', top: 1050, padding: '12px 48px', borderRadius: 999, background: GOLD, fontFamily: HEAD, fontWeight: 800, fontSize: 70, color: DARK, whiteSpace: 'nowrap', transform: `scale(${pop(cues[1] - 2)})` }}>{s.cover.line}</div>
      <div style={{ position: 'absolute', top: 1190, left: 80, right: 80 }}>
        {s.cover.titles.map((n, i) => (
          <Card key={n} from={cues[1] + 8 + i * 7} side={i % 2 ? -1 : 1}>
            <div style={{ height: 106, display: 'flex', alignItems: 'center', justifyContent: 'center', borderTop: i ? `3px solid ${GOLD}66` : undefined, fontFamily: HEAD, fontWeight: 800, fontSize: 88, lineHeight: 1, color: '#fff', whiteSpace: 'nowrap' }}>{n}</div>
          </Card>
        ))}
      </div>
    </AbsoluteFill>
  )
}

const TitleWon = ({ s, d, cues }: { s: RecapScript; d: Extract<Scene, { type: 'title' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const cup = useEnter(2, 11)
  const tag = spring({ frame: f - cues[2] + 3, fps, config: { damping: 11, mass: 0.7 } })
  return (
    <Body>
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
        <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 104, lineHeight: 1, letterSpacing: 10, color: '#fff', opacity: cup }}>{d.kicker ?? 'CAMPEÃO'}</div>
        <div style={{ transform: `scale(${1.7 - 0.7 * cup})`, opacity: cup, display: 'flex', flexDirection: 'column', alignItems: 'center', marginTop: 12 }}>
          {d.cup.split('|').map(l => <Gold key={l} style={{ fontSize: Math.min(260, 2000 / l.length) }}>{l}</Gold>)}
        </div>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 50, color: '#fff', marginTop: 12, opacity: cup }}>{d.when}</div>
        <div style={{ width: '100%', marginTop: 40 }}>
          <Card from={cues[1] - 4}>
            <div style={{ background: '#fff', borderRadius: 48, border: `8px solid ${GOLD}`, padding: '34px 44px', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              <div style={{ width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Disc name={s.crest} size={220} />
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 190, lineHeight: 1, color: DARK, whiteSpace: 'nowrap' }}>{d.score.split('x')[0]}<span style={{ fontSize: 90, opacity: 0.45, margin: '0 22px' }}>x</span>{d.score.split('x')[1]}</div>
                <Disc name={d.rival} size={220} />
              </div>
              <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 46, color: DARK, marginTop: 20, textAlign: 'center' }}>{d.line}</div>
            </div>
          </Card>
        </div>
        <div style={{ marginTop: 40, padding: '16px 56px', borderRadius: 999, background: GOLD, fontFamily: HEAD, fontWeight: 800, fontSize: 78, color: DARK, transform: `scale(${tag}) rotate(-3deg)` }}>{d.tag}</div>
      </div>
    </Body>
  )
}

const Heading = ({ children }: { children: string }) => <Gold style={{ fontSize: Math.min(150, 2050 / children.length), opacity: useEnter(2), marginBottom: 34 }}>{children}</Gold>

const Wins = ({ s, d, cues }: { s: RecapScript; d: Extract<Scene, { type: 'wins' }>; cues: number[] }) => (
  <Body>
    <Heading>{d.title}</Heading>
    {d.games.map((g, i) => (
      <Card key={g.name} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: '#fff', borderRadius: 44, border: `6px solid ${GOLD}`, padding: '24px 40px', marginBottom: 28 }}>
          <Disc name={s.crest} size={180} />
          <div style={{ textAlign: 'center', color: DARK }}>
            <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 150, lineHeight: 1, whiteSpace: 'nowrap' }}>{g.score.split('x')[0]}<span style={{ fontSize: 74, opacity: 0.45, margin: '0 18px' }}>x</span>{g.score.split('x')[1]}</div>
            <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 40 }}>{g.name}</div>
          </div>
          <Disc name={g.rival} size={180} />
        </div>
      </Card>
    ))}
  </Body>
)

const Count = ({ n, from }: { n: number; from: number }) => <>{Math.round(interpolate(useCurrentFrame(), [from, from + 20], [0, n], clamp))}</>

const Numbers = ({ d, cues }: { d: Extract<Scene, { type: 'numbers' }>; cues: number[] }) => (
  <Body>
    <Heading>{d.title}</Heading>
    {d.items.map((it, i) => (
      <Card key={it.label} from={cues[i] - 2 + (i ? 0 : 4)} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 40, borderTop: `4px solid ${GOLD}`, padding: '18px 0' }}>
          <Gold style={{ fontSize: 210, width: 360, textAlign: 'right' }}><Count n={it.n} from={cues[i] - 2} />{it.suffix}</Gold>
          <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: 82, lineHeight: 1.05, color: '#fff' }}>{it.label}</div>
        </div>
      </Card>
    ))}
  </Body>
)

const Scorers = ({ d, cues }: { d: Extract<Scene, { type: 'scorers' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const most = d.items[0].n
  // two players may share the last cue
  const from = (i: number) => cues[Math.min(i + 1, cues.length - 1)] - 4 + Math.max(0, i + 1 - (cues.length - 1)) * 12
  return (
    <Body>
      <div style={{ display: 'flex', alignItems: 'center', gap: 36, opacity: useEnter(2), marginBottom: 30 }}>
        <Gold style={{ fontSize: 330 }}><Count n={d.total} from={4} /></Gold>
        <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 96, lineHeight: 1.05, color: '#fff' }}>{d.title}</div>
      </div>
      {d.items.map((it, i) => (
        <Card key={it.name} from={from(i)} side={i % 2 ? -1 : 1}>
          <div style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: 28, height: 168, borderRadius: 40, overflow: 'hidden', background: 'rgba(0,0,0,.35)', border: `5px solid ${GOLD}`, padding: '0 38px', marginBottom: 24 }}>
            <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${interpolate(f, [from(i) + 4, from(i) + 24], [0, (it.n / most) * 100], clamp)}%`, background: 'linear-gradient(90deg, #b57a12, #f2c14e)', opacity: 0.55 }} />
            <div style={{ position: 'relative', fontFamily: HEAD, fontWeight: 800, fontSize: 76, color: '#fff3bf', width: 84 }}>{it.place}</div>
            <div style={{ position: 'relative', flex: 1, fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(92, 1200 / it.name.length), color: '#fff', whiteSpace: 'nowrap' }}>{it.name}</div>
            <div style={{ position: 'relative', fontFamily: HEAD, fontWeight: 800, fontSize: 136, lineHeight: 1, color: '#fff' }}><Count n={it.n} from={from(i) + 4} /></div>
          </div>
        </Card>
      ))}
    </Body>
  )
}

const Facts = ({ d, cues }: { d: Extract<Scene, { type: 'facts' }>; cues: number[] }) => (
  <Body>
    <Heading>{d.title}</Heading>
    {d.items.map((it, i) => (
      <Card key={it.big} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 36, height: 270, borderRadius: 44, background: 'rgba(0,0,0,.35)', border: `5px solid ${GOLD}`, padding: '0 40px', marginBottom: 28 }}>
          <Gold style={{ fontSize: 230, width: 250, flexShrink: 0, textAlign: 'center' }}>{it.big}</Gold>
          <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 72, lineHeight: 1.1, color: '#fff' }}>{it.text}</div>
        </div>
      </Card>
    ))}
  </Body>
)

const End = ({ s, cues }: { s: RecapScript; cues: number[] }) => {
  const a = useEnter(0, 13)
  const comment = useEnter(cues[1] - 3, 12)
  const follow = useEnter(cues[2] - 3, 12)
  return (
    <AbsoluteFill style={{ alignItems: 'center' }}>
      <div style={{ position: 'absolute', top: 305, transform: `scale(${a})` }}><Disc name={s.crest} size={280} /></div>
      <div style={{ position: 'absolute', top: 625, opacity: a, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
        <Gold style={{ fontSize: 148 }}>Qual foi o</Gold>
        <Gold style={{ fontSize: 148 }}>melhor momento?</Gold>
      </div>
      <div style={{ position: 'absolute', top: 985, padding: '26px 80px', borderRadius: 999, background: GOLD, color: DARK, fontFamily: HEAD, fontWeight: 800, fontSize: 92, lineHeight: 1.1, transform: `scale(${comment})` }}>Comente aqui!</div>
      <div style={{ position: 'absolute', top: 1185, opacity: follow, transform: `translateY(${(1 - follow) * 60}px)`, textAlign: 'center', color: '#fff' }}>
        <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 84, lineHeight: 1.1 }}>Siga para ver jogos,<br />placares e tudo mais</div>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 52, marginTop: 18, color: GOLD }}>{s.profile}</div>
      </div>
      <Img src={staticFile('nome-claro-pb.png')} style={{ position: 'absolute', top: 1505, width: 380, opacity: a }} />
    </AbsoluteFill>
  )
}

export const Recap = (p: RecapProps) => {
  const { script: s, voice } = p
  const len = lengths(p)
  const starts = len.map((_, i) => len.slice(0, i).reduce((a, b) => a + b, 0))
  return (
    <LookContext.Provider value={LOOK}>
      <AbsoluteFill style={{ fontSynthesis: 'none' }}>
        <Background s={s} />
        {s.scenes.slice(0, voice.length).map((d, i) => {
          const cues = voice[i].cues.map(c => c + 5)
          return (
            <Sequence key={i} from={starts[i]} durationInFrames={len[i]}>
              <Air>
              {d.type !== 'intro' && d.type !== 'end' && <Header s={s} />}
              {d.type === 'intro' && <Intro s={s} cues={cues} />}
              {d.type === 'title' && <TitleWon s={s} d={d} cues={cues} />}
              {d.type === 'wins' && <Wins s={s} d={d} cues={cues} />}
              {d.type === 'numbers' && <Numbers d={d} cues={cues} />}
              {d.type === 'facts' && <Facts d={d} cues={cues} />}
              {d.type === 'scorers' && <Scorers d={d} cues={cues} />}
              {d.type === 'end' && <End s={s} cues={cues} />}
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

export const recapDuration = (p: RecapProps) => p.script.seconds * FPS
