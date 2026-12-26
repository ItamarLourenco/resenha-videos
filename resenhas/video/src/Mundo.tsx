import { AbsoluteFill, Easing, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { Air, BODY, Body, Card, FPS, HEAD, HEADER, LookContext, Title, WIPE, Wipe, clamp, lengths, useEnter } from './Time'
import type { Look, TeamVoice } from './Time'
import world from './world.json'

// Giro do Mundo: narrated summary of the world's news (9:16), with Resenha Notícias' brand. 1:15 for the feeds
// (TikTok only pays above one minute); the 60 s story leaves out the scene marked "extra" (online/story_cut.py).
// Same voice files and cues as the team videos (Time.tsx); online/write_world.py writes src/times/mundo.json. Each story opens with the map
// flying to the country. src/world.json has one SVG path per country (Natural Earth, Miller projection).

type Place = { iso: string; lon: number; lat: number }
type Photo = { photo?: string; at?: number; credit?: string } // no photo found: the map takes its place
type Scene =
  | { type: 'intro' | 'end'; say: string }
  | { type: 'story'; extra?: boolean; say: string; title: string; where: string; map: Place & { width: number }; beats: (Photo & { big: string; text: string })[]; sources: string }
  | { type: 'numbers'; say: string; title: string; map: { lon: number; lat: number; width: number }; rows: (Place & { number: string; country: string; text: string })[]; sources: string }
  | { type: 'quick'; say: string; title: string; items: (Photo & Place & { country: string; text: string })[]; sources: string }
export type MundoScript = { date: string; edition?: string; site: string; seconds: number; cover: { topics: string[]; pins: Place[] }; scenes: Scene[] }
export type MundoProps = { script: MundoScript; voice: TeamVoice }

const NAVY = '#071233'
const BLUE = '#12307a'
const LAND = '#3d5fb0'
const RED = '#ff3340'
const WHITE = '#ffffff'
const LOOK: Look = { accent: RED, brand: '', wipe: [RED, WHITE] }
const y = (lat: number) => 132 - (1.25 * Math.log(Math.tan(Math.PI / 4 + (0.4 * lat * Math.PI) / 180)) * 180) / Math.PI
const countries = Object.entries(world as Record<string, string>)

// width = degrees of longitude seen across the panel; pins keep their size whatever the zoom.
const Map = ({ w, h, lon, lat, width, pins, labels }: { w: number; h: number; lon: number; lat: number; width: number; pins: (Place & { from: number })[]; labels?: string[] }) => {
  const f = useCurrentFrame()
  const k = w / width
  const spots = pins.map(p => ({ x: w / 2 + (p.lon - lon) * k, y: h / 2 + (y(p.lat) - y(lat)) * k }))
  // the label goes to the side with room; one that would cover another (the rows below name it anyway) is left out
  const texts = (labels ?? []).reduce<{ x0: number; x1: number; y: number; end: boolean; text: string }[]>((all, text, i) => {
    const long = text.length * 24
    const end = spots[i].x + 28 + long > w - 16
    const x0 = end ? spots[i].x - 28 - long : spots[i].x + 28
    const covers = all.some(o => o.text && Math.abs(o.y - spots[i].y) < 50 && x0 < o.x1 && x0 + long > o.x0) || spots.some((o, j) => j !== i && Math.abs(o.y - spots[i].y) < 40 && o.x > x0 - 20 && o.x < x0 + long + 20)
    return [...all, { x0, x1: x0 + long, y: spots[i].y, end, text: covers || x0 < 8 ? '' : text }]
  }, [])
  const hot = pins.filter(p => f >= p.from).map(p => p.iso)
  return (
    <svg width={w} height={h} style={{ display: 'block' }}>
      <g transform={`translate(${w / 2 - (lon + 180) * k} ${h / 2 - y(lat) * k}) scale(${k})`}>
        {countries.map(([iso, d]) => <path key={iso} d={d} fill={hot.includes(iso) ? RED : LAND} stroke={NAVY} strokeWidth={1.6} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />)}
      </g>
      {pins.map((p, i) => {
        if (f < p.from) return null
        const { x: cx, y: cy } = spots[i]
        const pulse = ((f - p.from) % 40) / 40
        return (
          <g key={i}>
            <circle cx={cx} cy={cy} r={14 + pulse * 60} fill="none" stroke={WHITE} strokeWidth={5} opacity={1 - pulse} />
            <circle cx={cx} cy={cy} r={15} fill={WHITE} stroke={NAVY} strokeWidth={5} />
            {texts[i]?.text && <text x={cx + (texts[i].end ? -28 : 28)} y={cy + 13} textAnchor={texts[i].end ? 'end' : 'start'} fontFamily={HEAD} fontWeight={800} fontSize={46} fill={WHITE} stroke={NAVY} strokeWidth={8} paintOrder="stroke">{texts[i].text}</text>}
          </g>
        )
      })}
    </svg>
  )
}

const Background = () => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: `linear-gradient(170deg, ${BLUE}, ${NAVY} 70%)`, overflow: 'hidden' }}>
      <svg width={1080} height={1920} style={{ opacity: 0.16 }}>
        <g transform={`translate(${-300 - f * 0.55} 420) scale(8)`}>{countries.map(([iso, d]) => <path key={iso} d={d} fill={WHITE} />)}</g>
      </svg>
    </AbsoluteFill>
  )
}

const Header = ({ s }: { s: MundoScript }) => (
  <div style={{ position: 'absolute', top: HEADER, left: 80, right: 80, height: 104, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
      <Img src={staticFile('mundo/simbolo.png')} style={{ height: 100 }} />
      <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, lineHeight: 1.2, color: WHITE }}>Giro do Mundo<br /><span style={{ fontWeight: 500, opacity: 0.8 }}>{s.date}{s.edition && ` · ${s.edition}`}</span></div>
    </div>
    <Img src={staticFile('mundo/nome.png')} style={{ width: 360 }} />
  </div>
)

const Sources = ({ text }: { text: string }) => <div style={{ marginTop: 22, fontFamily: BODY, fontWeight: 500, fontSize: 30, color: WHITE, opacity: 0.8 }}>Fontes: {text}</div>
const Credit = ({ text }: { text: string }) => <div style={{ position: 'absolute', right: 18, bottom: 14, padding: '4px 14px', borderRadius: 10, background: 'rgba(0,0,0,.62)', fontFamily: BODY, fontWeight: 500, fontSize: 24, color: WHITE }}>{text}</div>

// Ends as the cover (see Intro in Time.tsx): the date huge, the topics and where they happened.
const Intro = ({ s, cues }: { s: MundoScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const hit = spring({ frame: f, fps, config: { damping: 13, mass: 0.9 } })
  const move = spring({ frame: f - 16, fps, config: { damping: 18, mass: 0.7 } })
  const date = useEnter(24, 13)
  const mix = (a: number, b: number) => a + (b - a) * move
  return (
    <AbsoluteFill>
      <Img src={staticFile('mundo/simbolo.png')} style={{ position: 'absolute', left: mix(140, 80), top: mix(620, 312), width: mix(800, 290), transform: `translateX(${(1 - hit) * -1000}px)` }} />
      <div style={{ position: 'absolute', left: 405, right: 80, top: 312, height: 223, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 24, opacity: date }}>
        <Img src={staticFile('mundo/nome.png')} style={{ width: 595 }} />
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: s.edition ? 40 : 50, color: WHITE }}>Giro do Mundo{s.edition && `, edição da ${s.edition}`}</div>
      </div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 570, height: 280, borderRadius: 44, background: RED, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${date})`,
        fontFamily: HEAD, fontWeight: 800, fontSize: 310, letterSpacing: -10, color: WHITE, fontVariantNumeric: 'tabular-nums' }}><span style={{ position: 'relative', top: -16 }}>{s.date.slice(0, 5)}</span></div>
      <div style={{ position: 'absolute', left: 80, right: 80, top: 875 }}>
        {s.cover.topics.map((t, i) => (
          <Card key={i} from={cues[1] + i * 6}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 28, height: 86 }}>
              <div style={{ width: 16, height: 56, borderRadius: 8, background: RED, flexShrink: 0 }} />
              <div style={{ fontFamily: HEAD, fontWeight: 700, fontSize: Math.min(66, 1750 / t.length), letterSpacing: -1, color: WHITE, whiteSpace: 'nowrap' }}>{t}</div>
            </div>
          </Card>
        ))}
      </div>
      <div style={{ position: 'absolute', left: 80, top: 1155, width: 920, height: 445, borderRadius: 40, overflow: 'hidden', border: `6px solid ${WHITE}`, boxSizing: 'border-box', background: NAVY, opacity: date }}>
        <Map w={908} h={433} lon={8} lat={16} width={325} pins={s.cover.pins.map((p, i) => ({ ...p, from: cues[1] + i * 8 }))} />
      </div>
    </AbsoluteFill>
  )
}

const Story = ({ d, cues }: { d: Extract<Scene, { type: 'story' }>; cues: number[] }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const s = useEnter(2, 14)
  const from = d.beats.map((_, i) => cues[i + 1] - 5)
  const now = from.filter(c => f >= c).length - 1
  const zoom = interpolate(f, [4, 44], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) })
  return (
    <Body>
      <div style={{ display: 'inline-block', background: RED, borderRadius: 18, padding: '8px 26px', marginBottom: 14, fontFamily: BODY, fontWeight: 700, fontSize: 36, color: WHITE, opacity: s }}>{d.where}</div>
      <Title text={d.title} size={88} />
      <div style={{ position: 'relative', height: 540, marginTop: 24, borderRadius: 44, overflow: 'hidden', border: `7px solid ${WHITE}`, boxSizing: 'border-box', background: NAVY, opacity: s }}>
        <Map w={906} h={526} lon={d.map.lon * zoom} lat={20 + (d.map.lat - 20) * zoom} width={300 * Math.pow(d.map.width / 300, zoom)} pins={[{ ...d.map, from: 18 }]} />
        {d.beats.map((b, i) => {
          const enter = spring({ frame: f - from[i], fps, config: { damping: 20, mass: 0.6 } })
          return f >= from[i] && (
            <div key={i} style={{ position: 'absolute', inset: 0, overflow: 'hidden', ...(b.photo ? { transform: `translateX(${(1 - enter) * 100}%)` } : { opacity: Math.min(1, enter) }) }}>
              {b.photo ? <Img src={staticFile(`mundo/${b.photo}.jpg`)} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: `50% ${b.at ?? 50}%`, transform: `scale(${1.02 + (f - from[i]) * 0.0007})` }} />
                : <div style={{ background: NAVY }}><Map w={906} h={526} {...d.map} pins={[{ ...d.map, from: 0 }]} /></div>}
              {b.credit && <Credit text={b.credit} />}
            </div>
          )
        })}
      </div>
      <div style={{ position: 'relative', height: 250, marginTop: 24 }}>
        {now >= 0 && (
          <div key={now} style={{ position: 'absolute', inset: 0 }}>
            <Card from={from[now]} side={now % 2 ? -1 : 1}>
              <div style={{ height: 250, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'center', background: WHITE, borderRadius: 38, padding: '0 40px', color: NAVY, borderLeft: `18px solid ${RED}` }}>
                <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(80, 1900 / d.beats[now].big.length), lineHeight: 1.05, letterSpacing: -1 }}>{d.beats[now].big}</div>
                <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 48, lineHeight: 1.15, marginTop: 8, textWrap: 'balance' }}>{d.beats[now].text}</div>
              </div>
            </Card>
          </div>
        )}
      </div>
      <Sources text={d.sources} />
    </Body>
  )
}

const Numbers = ({ d, cues }: { d: Extract<Scene, { type: 'numbers' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} size={96} />
    <div style={{ height: 400, marginTop: 22, borderRadius: 44, overflow: 'hidden', border: `7px solid ${WHITE}`, boxSizing: 'border-box', background: NAVY }}>
      <Map w={906} h={386} lon={d.map.lon} lat={d.map.lat} width={d.map.width} pins={d.rows.map((r, i) => ({ ...r, from: cues[i + 1] - 4 }))} labels={d.rows.map(r => r.country)} />
    </div>
    {d.rows.map((r, i) => (
      <Card key={r.iso} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 34, height: 160, background: WHITE, borderRadius: 34, padding: '0 38px', marginTop: 20, color: NAVY }}>
          <div style={{ width: 210, flexShrink: 0, textAlign: 'center', fontFamily: HEAD, fontWeight: 800, fontSize: Math.min(138, 420 / r.number.length), lineHeight: 1, color: '#d4111f' }}>{r.number}</div>
          <div>
            <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 62, lineHeight: 1.05 }}>{r.country}</div>
            <div style={{ fontFamily: BODY, fontWeight: 500, fontSize: 38, lineHeight: 1.2 }}>{r.text}</div>
          </div>
        </div>
      </Card>
    ))}
    <Sources text={d.sources} />
  </Body>
)

const Quick = ({ d, cues }: { d: Extract<Scene, { type: 'quick' }>; cues: number[] }) => (
  <Body>
    <Title text={d.title} />
    {d.items.map((it, i) => (
      <Card key={i} from={cues[i + 1] - 4} side={i % 2 ? -1 : 1}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 32, background: WHITE, borderRadius: 40, padding: 22, marginTop: 24, color: NAVY }}>
          <div style={{ position: 'relative', width: 380, height: 236, flexShrink: 0, borderRadius: 26, overflow: 'hidden' }}>
            {it.photo ? <Img src={staticFile(`mundo/${it.photo}.jpg`)} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: `50% ${it.at ?? 50}%` }} />
              : <div style={{ background: NAVY }}><Map w={380} h={236} lon={it.lon} lat={it.lat} width={60} pins={[{ ...it, from: 0 }]} /></div>}
            {it.credit && <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, padding: '3px 12px', background: 'rgba(0,0,0,.62)', fontFamily: BODY, fontWeight: 500, fontSize: 19, color: WHITE, whiteSpace: 'nowrap' }}>{it.credit}</div>}
          </div>
          <div>
            <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, color: '#d4111f' }}>{it.country}</div>
            <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 56, lineHeight: 1.05, marginTop: 6, textWrap: 'balance' }}>{it.text}</div>
          </div>
        </div>
      </Card>
    ))}
    <Sources text={d.sources} />
  </Body>
)

const End = ({ s, cues }: { s: MundoScript; cues: number[] }) => {
  const f = useCurrentFrame()
  const a = useEnter(0, 13)
  const b = useEnter(cues[1], 12)
  const pulse = 1 + Math.max(0, Math.sin((f - cues[1]) / 7)) * 0.03
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Img src={staticFile('mundo/simbolo.png')} style={{ width: 560, transform: `translateX(${(1 - a) * -1000}px)` }} />
      <Img src={staticFile('mundo/nome.png')} style={{ width: 820, marginTop: 60, opacity: a }} />
      <div style={{ marginTop: 90, padding: '36px 84px', borderRadius: 999, background: RED, color: WHITE, fontFamily: HEAD, fontWeight: 800, fontSize: 76, transform: `scale(${b * pulse})` }}>Siga a gente no Insta</div>
      <div style={{ marginTop: 40, fontFamily: BODY, fontWeight: 700, fontSize: 50, color: WHITE, opacity: b }}>{s.site}</div>
    </AbsoluteFill>
  )
}

export const Mundo = (p: MundoProps) => {
  const { script: s, voice } = p
  const len = lengths(p)
  const starts = len.map((_, i) => len.slice(0, i).reduce((a, b) => a + b, 0))
  return (
    <LookContext.Provider value={LOOK}>
      <AbsoluteFill>
        <Background />
        {s.scenes.slice(0, voice.length).map((d, i) => {
          const cues = voice[i].cues.map(c => c + 5)
          return (
            <Sequence key={i} from={starts[i]} durationInFrames={len[i]}>
              <Air>
                {d.type !== 'intro' && d.type !== 'end' && <Header s={s} />}
                {d.type === 'intro' && <Intro s={s} cues={cues} />}
                {d.type === 'story' && <Story d={d} cues={cues} />}
                {d.type === 'numbers' && <Numbers d={d} cues={cues} />}
                {d.type === 'quick' && <Quick d={d} cues={cues} />}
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

export const mundoDuration = (p: MundoProps) => p.script.seconds * FPS
