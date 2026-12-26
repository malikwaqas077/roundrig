import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/client'
import type { Swept } from '../api/types'
import { Chip, ErrorBox, Key, PageHead, Section, Slider, Spinner, Stat, axis, tip } from '../components/ui'
import { useEvidence } from '../lib/data'

const pts = (b: number[][]) => b.map(([x, y]) => `${x},${-y}`).join(' ')

export function TruckPage() {
  const [q, setQ] = useState({ icd: 36, island: 18, turn: 180, trailer: 7.5 })
  const set = (p: Partial<typeof q>) => setQ((o) => { const n = { ...o, ...p }; return { ...n, island: Math.min(n.island, n.icd - 10) } })
  const r = useQuery({ queryKey: ['swept', q], queryFn: () => api.swept(q), placeholderData: keepPreviousData })
  const e = useEvidence().data
  const held = e?.truck?.runs.filter((x) => x.group === 'held_out') ?? []
  const avg = (k: 'rigid' | 'textbook' | 'fitted', f: 'rms' | 'rear_m') => held.reduce((s, x) => s + (x[k]?.[f] ?? 0), 0) / Math.max(1, held.length)
  const horizon = [2, 5, 10, 15, 20].map((m) => ({ metres: m, ...Object.fromEntries((e?.truck?.horizon ?? []).filter((h) => h.metres === m).map((h) => [h.way, h.p95])) }))
  return (
    <>
      <PageHead title="Where does the trailer go?">The trailer cuts the corner. Change the roundabout and see how much room a 16.5 m truck needs.</PageHead>
      <div className="grid gap-4 items-start lg:grid-cols-[290px_1fr_300px]">
        <Section title="Roundabout">
          <div className="space-y-3">
            <Slider label="Outer diameter" value={q.icd} min={28} max={60} unit=" m" onChange={(icd) => set({ icd })} />
            <Slider label="Central island diameter" value={q.island} min={4} max={Math.min(40, q.icd - 10)} unit=" m" onChange={(island) => set({ island })} />
            <Slider label="Turn" value={q.turn} min={60} max={300} step={10} unit="°" onChange={(turn) => set({ turn })} hint="90° is a left turn, 180° straight on, 270° a right turn" />
            <Slider label="Trailer, kingpin to axles" value={q.trailer} min={5} max={10} step={0.1} unit=" m" onChange={(trailer) => set({ trailer })} hint="7.5 m is the truck used in the field test" />
          </div>
        </Section>
        <Section title="Ground covered"><ErrorBox error={r.error} />
          <Key items={[{ colour: '#e88019', label: 'Trailer', kind: 'box' }, { colour: '#0b5f86', label: 'Tractor', kind: 'box' }]} />
          {r.data ? <Drawing d={r.data} /> : <Spinner />}</Section>
        <Section title="Clearance">
          {r.data && <div className="space-y-4" data-testid="clearance"><dl className="grid grid-cols-2 gap-3">
            <Stat label="Trailer to island" value={`${r.data.island_clearance.toFixed(1)} m`} />
            <Stat label="Cab to outer kerb" value={r.data.kerb_clearance == null ? 'n/a' : `${r.data.kerb_clearance.toFixed(1)} m`} />
            <Stat label="Fold angle, most" value={`${r.data.articulation.toFixed(0)}°`} />
            <Stat label="Steering, most" value={`${r.data.steer.toFixed(0)}°`} /></dl>
            <Chip tone={verdict(r.data)[0]}>{verdict(r.data)[1]}</Chip>
            <p className="text-sm text-ink-soft">{r.data.standard ? `CD 116 asks for at least ${r.data.standard.icd} m outside for an island of up to ${r.data.standard.island} m, using a 15.5 m truck with a longer trailer base.` : 'Table 3.8 of CD 116 stops at an 18 m island.'}</p></div>}
        </Section>
      </div>
      <div className="grid gap-4 mt-4 lg:grid-cols-2">
        <Section title="Tested on a real truck" note={`Trailer heading error on ${held.length} field tests that were not used for fitting, driving forwards at a distribution centre. Data: Gosar and Besselink, TU Eindhoven, 2024.`}>
          <div className="overflow-x-auto"><table className="w-full" data-testid="field"><thead><tr className="border-b border-line"><th className="th">Model</th><th className="th text-right">Average error</th><th className="th text-right">Trailer axles off by</th></tr></thead><tbody>
            {([['No bending at all', 'rigid'], ['Our model, dimensions from the data sheet', 'textbook'], ['Our model, dimensions fitted', 'fitted']] as const).map(([n, k]) => <tr key={k} className="border-b border-line"><td className="td">{n}</td><td className="td text-right font-medium">{avg(k, 'rms').toFixed(1)}°</td><td className="td text-right">{avg(k, 'rear_m').toFixed(2)} m</td></tr>)}
          </tbody></table></div>
          <p className="text-sm text-ink-soft mt-3">Fitting did not help on new tests, so the simulator uses the data-sheet dimensions.</p>
        </Section>
        <Section title="How far ahead can it be trusted?" note="Heading error that 95% of predictions stay under. Reversing is unstable: small errors grow.">
          <Key items={[{ colour: '#0b6e99', label: 'Forwards' }, { colour: '#d9730d', label: 'Reversing', kind: 'dash' }]} />
          <div className="h-56"><ResponsiveContainer><LineChart data={horizon} margin={{ left: -14, right: 16, top: 8, bottom: 12 }}><CartesianGrid stroke="#e9eae5" vertical={false} />
            <XAxis dataKey="metres" type="number" domain={[0, 20]} ticks={[2, 5, 10, 15, 20]} {...axis} label={{ value: 'metres driven', position: 'insideBottom', offset: -8, fontSize: 11, fill: '#505a64' }} /><YAxis {...axis} unit="°" />
            <Tooltip {...tip} labelFormatter={(v) => `After ${v} m`} formatter={(v, n) => [`${Number(v).toFixed(1)}°`, n === 'forward' ? 'Forwards' : 'Reversing']} />
            <Line dataKey="forward" stroke="#0b6e99" strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} /><Line dataKey="reverse" stroke="#d9730d" strokeWidth={2} strokeDasharray="6 4" dot={{ r: 4 }} isAnimationActive={false} />
          </LineChart></ResponsiveContainer></div>
        </Section>
      </div>
    </>
  )
}

const verdict = (d: Swept): ['danger' | 'warn' | 'good', string] =>
  d.island_clearance < 0 ? ['danger', 'Trailer runs over the island'] : (d.kerb_clearance ?? 1) < 0 ? ['danger', 'Cab runs over the outer kerb']
    : d.island_clearance < 1 ? ['warn', 'Less than the 1 m margin in CD 116'] : ['good', 'Trailer clears the island by 1 m or more']

function Drawing({ d }: { d: Swept }) {
  const s = d.icd / 2 + 16
  return (
    <svg viewBox={`${-s} ${-s} ${2 * s} ${2 * s}`} className="w-full max-h-[560px]" role="img" aria-label={`Swept path. The trailer passes ${d.island_clearance.toFixed(1)} metres from the island.`}>
      <circle r={d.icd / 2} fill="#e3e5e2" stroke="#59636e" strokeWidth={0.25} />
      {d.boxes.map((b, i) => <polygon key={`t${i}`} points={pts(b.trailer)} fill="#e88019" fillOpacity={0.16} stroke="#b85f06" strokeWidth={0.08} />)}
      {d.boxes.map((b, i) => <polygon key={`c${i}`} points={pts(b.tractor)} fill="#0b5f86" fillOpacity={0.14} stroke="#0b5f86" strokeWidth={0.08} />)}
      <circle r={d.island / 2} fill="#a9c19c" fillOpacity={0.75} stroke="#4f6d42" strokeWidth={0.25} />
      <circle r={d.island / 2 + 1} fill="none" stroke="#4f6d42" strokeWidth={0.12} strokeDasharray="0.8 0.6" />
    </svg>
  )
}
