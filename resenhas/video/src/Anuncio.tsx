import { AbsoluteFill, Easing, Html5Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { loadFont as bricolage } from '@remotion/google-fonts/BricolageGrotesque'
import { loadFont as dmSans } from '@remotion/google-fonts/DMSans'

// Resenha FC ad for Instagram/TikTok: logo, tagline, the app on a phone, call to download.
// Narration (public/locucao.mp3, ElevenLabs): each scene starts with its line, timings below in frames.
// Same timeline for both formats (9:16 and 4:5); only the layout changes with the height.

export const FPS = 30
export const DURATION = 420 // 14 s: the 12.5 s narration plus the end card

const TITULO = bricolage('normal', { weights: ['700', '800'], subsets: ['latin', 'latin-ext'] }).fontFamily
const TEXTO = dmSans('normal', { weights: ['500', '700'], subsets: ['latin', 'latin-ext'] }).fontFamily

const COR = { fundo1: '#1d2a4d', fundo2: '#0b1020', destaque: '#c2fb0c', claro: '#f3f5fa', suave: '#9aa6c4' }

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const

// The app scenes: which print, the caption, and when it is on screen (frames).
const TELAS = [
  { print: 'time', topo: 'O que', destaque: 'rolou', de: 160, ate: 190 },
  { print: 'tabela', topo: 'A', destaque: 'tabela', de: 190, ate: 217 },
  { print: 'proximo', topo: 'O próximo', destaque: 'jogo', de: 217, ate: 253 },
  { print: 'oferta', topo: 'Tudo em', destaque: 'um minuto', de: 253, ate: 307 },
]
const FIM = 302 // "Baixa grátis" starts at 10.2 s
const VOZ_FIM = 378

const Fundo = () => {
  const f = useCurrentFrame()
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% ${20 + Math.sin(f / 40) * 6}%, ${COR.fundo1} 0%, ${COR.fundo2} 70%)` }}>
      {/* lime speed streaks, like the ones behind the ball in the logo */}
      {[0, 1, 2, 3].map(i => {
        const x = ((f * (14 + i * 5) + i * 420) % 2200) - 600
        return <div key={i} style={{ position: 'absolute', left: x, top: 260 + i * 420, width: 520 - i * 70, height: 10, borderRadius: 10,
          background: COR.destaque, opacity: 0.08 + (i % 2) * 0.05, transform: 'rotate(-12deg)' }} />
      })}
    </AbsoluteFill>
  )
}

const Abertura = () => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const bola = spring({ frame: f, fps, config: { damping: 11, mass: 0.7 } })
  const nome = spring({ frame: f - 10, fps, config: { damping: 14 } })
  const sai = interpolate(f, [64, 74], [1, 0], clamp)
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center', opacity: sai }}>
      <Img src={staticFile('simbolo.png')} style={{ width: 620, transform: `translateX(${(1 - bola) * -500}px) scale(${0.4 + bola * 0.6}) rotate(${(1 - bola) * -90}deg)` }} />
      <Img src={staticFile('nome-claro.png')} style={{ width: 860, marginTop: 60, opacity: nome, transform: `translateY(${(1 - nome) * 60}px)` }} />
    </AbsoluteFill>
  )
}

const Chamada = ({ alto }: { alto: boolean }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const linhas = ['O resumo', 'do seu time,', 'todo dia.']
  const sai = interpolate(f, [78, 88], [1, 0], clamp)
  return (
    <AbsoluteFill style={{ justifyContent: 'center', padding: '0 90px', opacity: sai }}>
      {linhas.map((l, i) => {
        const s = spring({ frame: f - i * 7, fps, config: { damping: 15 } })
        return <div key={l} style={{ fontFamily: TITULO, fontWeight: 800, fontSize: alto ? 150 : 128, lineHeight: 1.02, letterSpacing: -3,
          color: i === 2 ? COR.destaque : COR.claro, opacity: s, transform: `translateY(${(1 - s) * 80}px)` }}>{l}</div>
      })}
      <div style={{ fontFamily: TEXTO, fontWeight: 500, fontSize: 46, color: COR.suave, marginTop: 40, opacity: interpolate(f, [22, 34], [0, 1], clamp) }}>
        Notícias, tabela e jogos em poucos tópicos.
      </div>
    </AbsoluteFill>
  )
}

// Phone frame with the print inside; the print can zoom/scroll a little.
const Celular = ({ print, largura, zoom = 1, desce = 0 }: { print: string; largura: number; zoom?: number; desce?: number }) => {
  const altura = largura * (2868 / 1320)
  const borda = largura * 0.035
  return (
    <div style={{ width: largura + borda * 2, height: altura + borda * 2, borderRadius: largura * 0.15, background: '#05070d', padding: borda,
      boxShadow: `0 40px 120px rgba(0,0,0,.6), 0 0 0 3px #2a3555, 0 0 80px ${COR.destaque}22` }}>
      <div style={{ width: largura, height: altura, borderRadius: largura * 0.125, overflow: 'hidden', position: 'relative', background: '#f2f4f9' }}>
        <Img src={staticFile(`prints/${print}.png`)} style={{ width: '100%', transform: `scale(${zoom}) translateY(${-desce}px)`, transformOrigin: '50% 0%' }} />
        <div style={{ position: 'absolute', top: largura * 0.027, left: '50%', width: largura * 0.3, height: largura * 0.085, marginLeft: -largura * 0.15, borderRadius: 99, background: '#000' }} />
      </div>
    </div>
  )
}

const Telas = ({ alto }: { alto: boolean }) => {
  const f = useCurrentFrame() + TELAS[0].de
  const { fps } = useVideoConfig()
  const largura = alto ? 600 : 560
  const entra = spring({ frame: f - TELAS[0].de, fps, config: { damping: 16 } })
  const sai = interpolate(f, [FIM - 6, FIM + 6], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) })
  const topoCelular = alto ? 480 : 400
  return (
    <AbsoluteFill>
      {TELAS.map((t, i) => {
        const local = f - t.de
        if (f < t.de - 1 || f > t.ate + 8) return null
        const troca = i === 0 ? 1 : interpolate(local, [0, 10], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) })
        const sumir = i === TELAS.length - 1 ? 1 : interpolate(f, [t.ate, t.ate + 8], [1, 0], clamp)
        const legenda = spring({ frame: local - 2, fps, config: { damping: 14 } })
        return (
          <AbsoluteFill key={t.print} style={{ opacity: Math.min(troca, sumir) }}>
            <div style={{ position: 'absolute', top: alto ? 150 : 70, left: 0, right: 0, textAlign: 'center', opacity: legenda * (1 - sai),
              transform: `translateY(${(1 - legenda) * 40}px)` }}>
              <div style={{ fontFamily: TITULO, fontWeight: 800, fontSize: alto ? 104 : 92, lineHeight: 1.05, letterSpacing: -2, color: COR.claro }}>{t.topo}</div>
              <div style={{ fontFamily: TITULO, fontWeight: 800, fontSize: alto ? 104 : 92, lineHeight: 1.05, letterSpacing: -2, color: COR.destaque }}>{t.destaque}</div>
            </div>
            <div style={{ position: 'absolute', top: topoCelular, left: '50%',
              transform: `translateX(-50%) translateY(${(1 - entra) * 900 + sai * 1200 + (1 - troca) * 60}px) rotate(${(1 - entra) * 8}deg)` }}>
              <Celular print={t.print} largura={largura}
                zoom={t.print === 'time' ? interpolate(local, [0, 34], [1, 1.06], clamp) : 1}
                desce={t.print === 'time' ? interpolate(local, [6, 34], [0, 200], { ...clamp, easing: Easing.inOut(Easing.cubic) }) : 0} />
            </div>
          </AbsoluteFill>
        )
      })}
    </AbsoluteFill>
  )
}

const Final = ({ alto }: { alto: boolean }) => {
  const f = useCurrentFrame()
  const { fps } = useVideoConfig()
  const s = spring({ frame: f, fps, config: { damping: 12 } })
  const botao = spring({ frame: f - 12, fps, config: { damping: 10 } })
  const pulso = 1 + Math.max(0, Math.sin((f - 30) / 5)) * 0.03 * (f > 30 ? 1 : 0)
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <Img src={staticFile('simbolo.png')} style={{ width: alto ? 440 : 340, transform: `scale(${s})` }} />
      <Img src={staticFile('nome-claro.png')} style={{ width: alto ? 780 : 680, marginTop: alto ? 50 : 34, opacity: s }} />
      <div style={{ marginTop: alto ? 110 : 60, padding: alto ? '34px 80px' : '28px 70px', borderRadius: 999, background: COR.destaque, color: COR.fundo2,
        fontFamily: TITULO, fontWeight: 800, fontSize: alto ? 66 : 58, transform: `scale(${botao * pulso})` }}>
        Baixe grátis
      </div>
      <div style={{ marginTop: 34, fontFamily: TEXTO, fontWeight: 500, fontSize: 42, color: COR.suave, opacity: interpolate(f, [18, 30], [0, 1], clamp) }}>
        iPhone e Android · fc.resenhas.app
      </div>
    </AbsoluteFill>
  )
}

export const Anuncio = () => {
  const { height } = useVideoConfig()
  const alto = height > 1500
  return (
    <AbsoluteFill style={{ background: COR.fundo2 }}>
      <Fundo />
      {/* music low under the voice, back up on the end card */}
      <Html5Audio src={staticFile('musica.mp3')} volume={f => interpolate(f, [0, 6, VOZ_FIM, VOZ_FIM + 10, DURATION - 20, DURATION - 2], [0, 0.22, 0.22, 0.7, 0.7, 0], clamp)} />
      <Html5Audio src={staticFile('locucao.mp3')} />
      <Sequence durationInFrames={76}><Abertura /></Sequence>
      <Sequence from={72} durationInFrames={90}><Chamada alto={alto} /></Sequence>
      <Sequence from={TELAS[0].de} durationInFrames={FIM + 10 - TELAS[0].de}><Telas alto={alto} /></Sequence>
      <Sequence from={FIM + 2}><Final alto={alto} /></Sequence>
    </AbsoluteFill>
  )
}
