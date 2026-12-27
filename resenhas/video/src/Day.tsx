import { createContext, useContext } from 'react'
import { Img, staticFile } from 'remotion'

// The morning edition of the news videos is light and the night one dark: the same video, in CSS variables set on its root.
// `text` goes over the background, `frame` around pictures, `line` is the faint drawing behind.
type Colors = { top: string; bottom: string; text: string; frame: string; line: string }
export const Day = createContext(false)
export const isDay = (s: { edition?: string }) => s.edition === 'manhã'
export const shades = (night: Colors, day: Colors, s: { edition?: string }) => Object.fromEntries(Object.entries(isDay(s) ? day : night).map(([k, v]) => [`--${k}`, v]))
export const TEXT = 'var(--text)'
export const FRAME = 'var(--frame)'

// file: "fofocas/nome". The light background has its own copy, with dark letters.
export const Logo = ({ file, style }: { file: string; style: React.CSSProperties }) => <Img src={staticFile(`${file}${useContext(Day) ? '-claro' : ''}.png`)} style={style} />
export const Edition = ({ s, size }: { s: { edition?: string }; size: number }) => s.edition ? <div style={{ fontSize: size, fontWeight: 500, lineHeight: 1.1 }}>Edição da {s.edition}</div> : null
