import { Composition } from 'remotion'
import { Anuncio, DURATION, FPS } from './Anuncio'
import { Time, timeDuration } from './Time'
import type { TeamScript, TimeProps } from './Time'
import { Bolsa, bolsaDuration } from './Bolsa'
import type { BolsaProps, BolsaScript } from './Bolsa'
import palmeiras from './times/palmeiras.json'
import bolsa from './times/bolsa.json'
import { Curiosidade, curiosidadeDuration } from './Curiosidade'
import type { CuriosidadeProps, CuriosidadeScript } from './Curiosidade'
import curiosidade from './times/palmeiras-curiosidade-1.json'
import { Novelas, novelasDuration } from './Novelas'
import type { NovelasProps, NovelasScript } from './Novelas'
import novelas from './times/novelas.json'
import { Mundo, mundoDuration } from './Mundo'
import type { MundoProps, MundoScript } from './Mundo'
import mundo from './times/mundo.json'
import { Fofocas, fofocasDuration } from './Fofocas'
import type { FofocasProps, FofocasScript } from './Fofocas'
import fofocas from './times/fofocas.json'
import { Recap, recapDuration } from './Recap'
import type { RecapProps, RecapScript } from './Recap'
import recap from './times/palmeiras-recap.json'

export const RemotionRoot = () => (
  <>
    {/* stories / reels / TikTok */}
    <Composition id="AnuncioStories" component={Anuncio} durationInFrames={DURATION} fps={FPS} width={1080} height={1920} />
    {/* Instagram feed */}
    <Composition id="AnuncioFeed" component={Anuncio} durationInFrames={DURATION} fps={FPS} width={1080} height={1350} />
    {/* one-minute narrated recap of a team; the daily props come from online/daily_video.sh */}
    <Composition id="Time" component={Time} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: palmeiras as TeamScript, voice: [] } as TimeProps}
      calculateMetadata={({ props }) => ({ durationInFrames: timeDuration(props) })} />
    {/* one-minute narrated recap of a stock exchange session */}
    <Composition id="Bolsa" component={Bolsa} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: bolsa as BolsaScript, voice: [] } as BolsaProps}
      calculateMetadata={({ props }) => ({ durationInFrames: bolsaDuration(props) })} />
    {/* a team's curiosity, 1:15 (Curiosidade.tsx) */}
    <Composition id="Curiosidade" component={Curiosidade} durationInFrames={2250} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: curiosidade as CuriosidadeScript, voice: [] } as CuriosidadeProps}
      calculateMetadata={({ props }) => ({ durationInFrames: curiosidadeDuration(props) })} />
    {/* recap of last night's telenovelas and backstage news, 1:15 (Novelas.tsx) */}
    <Composition id="Novelas" component={Novelas} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: novelas as NovelasScript, voice: [] } as NovelasProps}
      calculateMetadata={({ props }) => ({ durationInFrames: novelasDuration(props) })} />
    {/* one-minute narrated summary of the world's news */}
    <Composition id="Mundo" component={Mundo} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: mundo as MundoScript, voice: [] } as MundoProps}
      calculateMetadata={({ props }) => ({ durationInFrames: mundoDuration(props) })} />
    <Composition id="Fofocas" component={Fofocas} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: fofocas as FofocasScript, voice: [] } as FofocasProps}
      calculateMetadata={({ props }) => ({ durationInFrames: fofocasDuration(props) })} />
    {/* one-minute golden recap of a team's year */}
    <Composition id="Recap" component={Recap} durationInFrames={1800} fps={FPS} width={1080} height={1920}
      defaultProps={{ script: recap as RecapScript, voice: [] } as RecapProps}
      calculateMetadata={({ props }) => ({ durationInFrames: recapDuration(props) })} />
  </>
)
