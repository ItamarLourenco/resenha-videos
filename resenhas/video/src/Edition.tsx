import { AbsoluteFill, useCurrentFrame } from 'remotion'

// The two editions of the day tell themselves apart by the background, over each account's own: the light of dawn in the morning,
// a dark sky with stars at night. No icons (the user's choice).
const Star = ({ x, y, r, o }: { x: number; y: number; r: number; o: number }) => (
  <path d={`M${x} ${y - r}L${x + r * 0.25} ${y - r * 0.25}L${x + r} ${y}L${x + r * 0.25} ${y + r * 0.25}L${x} ${y + r}L${x - r * 0.25} ${y + r * 0.25}L${x - r} ${y}L${x - r * 0.25} ${y - r * 0.25}Z`} fill="#ffffff" opacity={o} />
)

export const Sky = ({ edition }: { edition?: string }) => {
  const f = useCurrentFrame()
  if (!edition) return null
  if (edition === 'noite') return (
    <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(3,5,24,.72), rgba(3,5,24,.4) 55%, rgba(3,5,24,.2))' }}>
      <svg width={1080} height={1920}>{Array.from({ length: 46 }, (_, i) => <Star key={i} x={(i * 397 + 60) % 1080} y={(i * 283 + 40) % 1900} r={6 + (i * 7) % 15} o={0.3 + 0.2 * Math.sin(f / 13 + i * 1.9)} />)}</svg>
    </AbsoluteFill>
  )
  const up = Math.min(f / 90, 1)
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 90% ${12 - up * 10}%, rgba(255,205,70,.75), rgba(255,140,50,.4) 28%, rgba(255,110,90,.14) 52%, transparent 74%)` }}>
      <svg width={1080} height={1920}><g transform={`translate(972 ${230 - up * 190}) rotate(${f * 0.05})`} fill="#ffe08a" opacity={0.13}>{Array.from({ length: 14 }, (_, i) => <path key={i} d="M0 0L-120 2400L120 2400Z" transform={`rotate(${i * 360 / 14})`} />)}</g></svg>
    </AbsoluteFill>
  )
}
