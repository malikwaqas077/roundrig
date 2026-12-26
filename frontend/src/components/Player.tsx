import { Pause, Play as PlayIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Meta, Play, SiteInfo } from '../api/types'

const C = { grass: '#dfe6d8', road: '#59636e', edge: '#ffffff', island: '#a9c19c', car: '#cfe3ee', human: '#cfe3ee', learnt: '#67c1e8', cab: '#ffb25c', trailer: '#e88019', wait: '#e23c30' }
type Scene = { site: SiteInfo } | { twin: Meta['twin'] }

function road(g: CanvasRenderingContext2D, scene: Scene) {
  g.lineCap = 'round'; g.lineJoin = 'round'
  if ('twin' in scene) {
    const { lanes, junctions, centre: [cx, cy] } = scene.twin
    g.fillStyle = C.road; g.strokeStyle = C.road
    for (const j of junctions) { g.beginPath(); j.forEach(([x, y], i) => (i ? g.lineTo(x - cx, y - cy) : g.moveTo(x - cx, y - cy))); g.fill() }
    for (const l of lanes) { g.lineWidth = l.width + 0.7; g.beginPath(); l.xy.forEach(([x, y], i) => (i ? g.lineTo(x - cx, y - cy) : g.moveTo(x - cx, y - cy))); g.stroke() }
    return
  }
  const { icd, island, lines, arms } = scene.site
  g.strokeStyle = C.road; g.lineWidth = 5
  for (const l of lines) { g.beginPath(); l.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke() }
  g.fillStyle = C.road; g.beginPath(); g.arc(0, 0, icd / 2, 0, 7); g.fill()
  g.fillStyle = C.island; g.beginPath(); g.arc(0, 0, island / 2, 0, 7); g.fill()
  g.strokeStyle = C.edge; g.lineWidth = 0.35; g.setLineDash([1.2, 1.2])
  for (const a of arms) { const r = (a * Math.PI) / 180; g.beginPath(); g.arc(0, 0, icd / 2 + 0.3, r - 0.42, r - 0.02); g.stroke() }
  g.setLineDash([])
}
function body(g: CanvasRenderingContext2D, x: number, y: number, h: number, l: number, w: number, fill: string) {
  g.save(); g.translate(x, y); g.rotate(h); g.fillStyle = fill; g.beginPath(); g.roundRect(-l / 2, -w / 2, l, w, 0.45); g.fill()
  g.lineWidth = 0.22; g.strokeStyle = '#1d2732'; g.stroke(); g.restore()
}

export function Player({ play, scene, truck, label }: { play: Play; scene: Scene; truck: Meta['truck']; label: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const at = useRef(0)
  const [going, setGoing] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)
  const [speed, setSpeed] = useState(2)
  const [shown, setShown] = useState(0)
  const twin = 'twin' in scene
  useEffect(() => { at.current = 0; setShown(0) }, [play])
  useEffect(() => {
    const el = ref.current
    const g = el?.getContext('2d')
    if (!el || !g) return
    let id = 0, last = performance.now(), told = 0
    const span = twin ? 86 : 46
    const paint = (now: number) => {
      const dt = Math.min(0.1, (now - last) / 1000); last = now
      if (going) { at.current += dt * speed; if (at.current >= play.seconds) at.current = 0 }
      const ratio = Math.min(window.devicePixelRatio || 1, 2), w = el.clientWidth, h = el.clientHeight
      if (el.width !== Math.round(w * ratio)) { el.width = Math.round(w * ratio); el.height = Math.round(h * ratio) }
      const k = (Math.min(w, h * 1.25) / 2 / span) * ratio
      g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = C.grass; g.fillRect(0, 0, el.width, el.height)
      g.setTransform(k, 0, 0, -k, el.width / 2, el.height / 2)
      road(g, scene)
      const f = at.current / play.dt, i = Math.floor(f), u = f - i
      for (const v of play.vehicles) {
        const a = v.poses[i - v.start]
        if (!a) continue
        const b = v.poses[i - v.start + 1] ?? a
        const mix = (n: number) => a[n] + (b[n] - a[n]) * u
        const turn = (n: number) => a[n] + Math.atan2(Math.sin(b[n] - a[n]), Math.cos(b[n] - a[n])) * u
        if (v.kind) { body(g, mix(3), mix(4), turn(5), truck.trailer, truck.width, C.trailer); body(g, mix(0), mix(1), turn(2), truck.tractor * 0.62, truck.width, C.cab) }
        else body(g, mix(0), mix(1), turn(2), 4.5, 1.85, v.learnt ? C.learnt : C.human)
        if (a.length === (v.kind ? 8 : 5)) { g.fillStyle = C.wait; g.beginPath(); g.arc(mix(0), mix(1), 0.75, 0, 7); g.fill() }
      }
      if (Math.abs(at.current - told) > 0.25 || at.current < told) { told = at.current; setShown(at.current) }
      id = requestAnimationFrame(paint)
    }
    id = requestAnimationFrame(paint)
    return () => cancelAnimationFrame(id)
  }, [play, going, speed, scene, truck, twin])
  return (
    <div>
      <canvas ref={ref} role="img" aria-label={label} className="w-full aspect-[5/4] sm:aspect-[8/5] rounded-md border border-line" />
      <div className="flex flex-wrap items-center gap-3 mt-2 text-sm">
        <button className="btn-ghost" onClick={() => setGoing(!going)}>{going ? <Pause size={15} aria-hidden /> : <PlayIcon size={15} aria-hidden />} {going ? 'Pause' : 'Play'}</button>
        <input type="range" aria-label="Time in the run" className="flex-1 min-w-32 accent-brand" min={0} max={play.seconds} step={0.5} value={shown} onChange={(e) => { at.current = +e.target.value; setShown(at.current) }} />
        <span className="w-20 text-right text-ink-soft">{Math.floor(shown)} of {play.seconds} s</span>
        <label className="flex items-center gap-1.5">Speed<select className="input w-auto" value={speed} onChange={(e) => setSpeed(+e.target.value)}>{[1, 2, 4].map((x) => <option key={x} value={x}>{x}×</option>)}</select></label>
      </div>
    </div>
  )
}
export const KEY = [{ colour: C.trailer, label: 'Articulated truck', kind: 'box' as const }, { colour: C.learnt, label: 'Car, learnt driver', kind: 'box' as const }, { colour: C.human, label: 'Car, human model', kind: 'box' as const }, { colour: C.wait, label: 'Waiting at the line', kind: 'box' as const }]
