import { useMutation } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/client'
import type { Port, PortMetrics } from '../api/types'
import { KEY, Player } from '../components/Player'
import { SaveBox } from '../components/SaveBox'
import { ErrorBox, Key, PageHead, Section, Slider, Spinner, Stat, axis, tip } from '../components/ui'
import { clock, secs, take, useMeta } from '../lib/data'

const START: Port = { kind: 'twin', hour: 8, growth: 100, port: 100, dock: 100, seed: 1, seconds: 180 }

export function PortPage() {
  const meta = useMeta().data
  const [spec, setSpec] = useState<Port>(() => take('twin') ?? START)
  const set = (p: Partial<Port>) => setSpec((s) => ({ ...s, ...p }))
  const run = useMutation({ mutationFn: (s: Port) => api.run<PortMetrics>(s) })
  const { mutate } = run
  useEffect(() => { mutate(spec) }, []) // eslint-disable-line
  const scene = useMemo(() => (meta ? { twin: meta.twin } : null), [meta])
  const m = run.data?.metrics
  const hours = Object.entries(meta?.twin.trucks_by_hour ?? {}).map(([h, n]) => ({ hour: +h, name: clock(+h), n }))
  return (
    <>
      <PageHead title="Dock Gate 1 Roundabout, Felixstowe">The A14 ends here, at the port. The road layout is real, and so are the traffic counts on three of the four main arms. SUMO moves the traffic, and our field-tested trailer model bends the trucks.</PageHead>
      <div className="grid gap-4 items-start lg:grid-cols-[290px_1fr_300px]">
        <Section title="Traffic">
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); run.mutate(spec) }}>
            <Slider label="Hour of the day" value={spec.hour} min={7} max={18} unit=":00" onChange={(hour) => set({ hour })} />
            <Slider label="All traffic" value={spec.growth} min={50} max={180} step={10} unit="%" onChange={(growth) => set({ growth })} hint="100% is what was counted" />
            <Slider label="Articulated trucks" value={spec.port} min={50} max={300} step={25} unit="%" onChange={(port) => set({ port })} hint="On top of the setting above" />
            <Slider label="Dock Road, quieter direction" value={spec.dock} min={30} max={300} step={10} unit=" cars/h" onChange={(dock) => set({ dock })} hint="Our assumption. Nobody counted this arm." />
            <button className="btn-primary w-full" disabled={run.isPending}>{run.isPending ? 'Simulating…' : 'Run'}</button>
          </form>
        </Section>
        <Section title={run.data ? `${clock((run.data.spec as Port).hour)}, ${m?.vehicles} vehicles` : 'Simulation'}>
          <Key items={[KEY[0], { ...KEY[2], label: 'Car' }]} />
          {run.data && scene && meta ? <Player play={run.data.play} scene={scene} truck={meta.truck} label={`Animation of ${run.data.play.vehicles.length} vehicles at Dock Gate 1 Roundabout`} /> : run.isPending ? <Spinner label="Running SUMO" /> : null}
          <ErrorBox error={run.error} />
          <p className="text-xs text-ink-soft mt-2">North is up. A14 at the top left, Beach Station Road at the lower right, Walton Avenue at the left, Dock Road at the bottom.</p>
        </Section>
        <div className="space-y-4">
          <Section title="Result">
            {m && <dl className="grid grid-cols-2 gap-3" data-testid="port-result">
              <Stat label="Car delay, mean" value={secs(m.delay.car?.mean)} note={`95% under ${secs(m.delay.car?.p95, 0)}`} />
              <Stat label="Truck delay, mean" value={secs(m.delay.heavy?.mean)} note={`95% under ${secs(m.delay.heavy?.p95, 0)}`} />
              <Stat label="Trailer cuts in by" value={m.swept.cut_in == null ? 'no trucks' : `${m.swept.cut_in.toFixed(1)} m`} note={m.swept.cut_in_worst == null ? undefined : `${m.swept.cut_in_worst.toFixed(1)} m at worst`} />
              <Stat label="Trucks measured" value={m.swept.trucks} />
            </dl>}
            <p className="text-xs text-ink-soft mt-3">Compare settings with each other. The absolute delays are not validated: see Credibility.</p>
          </Section>
          <Section title="Keep it"><SaveBox spec={spec} suggested="Dock Gate 1" /></Section>
        </div>
      </div>
      <Section className="mt-4" title="Articulated trucks counted entering, by hour" note="A14, Walton Avenue and Beach Station Road. Each road was counted on one weekday: May 2018, July 2021 and October 2018.">
        <div className="h-52"><ResponsiveContainer><BarChart data={hours} margin={{ left: -18, top: 12 }}>
          <XAxis dataKey="name" {...axis} interval={0} /><YAxis {...axis} /><Tooltip {...tip} cursor={{ fill: '#e9eae5' }} formatter={(v) => [`${v} trucks`, 'Entering']} />
          <Bar dataKey="n" radius={[4, 4, 0, 0]} maxBarSize={34} isAnimationActive={false}>{hours.map((h) => <Cell key={h.hour} fill={h.hour === spec.hour ? '#d9730d' : '#c9b39b'} />)}</Bar>
        </BarChart></ResponsiveContainer></div>
      </Section>
    </>
  )
}
