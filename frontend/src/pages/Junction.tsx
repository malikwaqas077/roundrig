import { useMutation } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { api } from '../api/client'
import type { Junction, JunctionMetrics, Run } from '../api/types'
import { KEY, Player } from '../components/Player'
import { SaveBox } from '../components/SaveBox'
import { Chip, ErrorBox, Key, PageHead, Section, Slider, Spinner } from '../components/ui'
import { secs, take, useMeta } from '../lib/data'

const START: Junction = { kind: 'junction', site: 'uk40', driver: 'learnt', courtesy: 20, guard: true, flow: 350, trucks: 25, seed: 1, seconds: 120 }
type R = Run<JunctionMetrics>

export function JunctionPage() {
  const meta = useMeta().data
  const [spec, setSpec] = useState<Junction>(() => take('junction') ?? START)
  const set = (p: Partial<Junction>) => setSpec((s) => ({ ...s, ...p }))
  const run = useMutation({ mutationFn: async (s: Junction) => {
    const [a, b] = await Promise.all([api.run<JunctionMetrics>(s), s.driver === 'human' ? null : api.run<JunctionMetrics>({ ...s, driver: 'human' })])
    return { a, b }
  } })
  const { mutate } = run
  useEffect(() => { mutate(spec) }, []) // eslint-disable-line
  const [side, setSide] = useState<'a' | 'b'>('a')
  const shown: R | undefined = run.data ? (side === 'b' && run.data.b ? run.data.b : run.data.a) : undefined
  const site = meta?.sites.find((s) => s.id === (shown?.spec as Junction | undefined)?.site)
  const scene = useMemo(() => (site ? { site } : null), [site])
  return (
    <>
      <PageHead title="Trucks and cars at a roundabout">Every vehicle decides for itself when to go and when to give way. Swap the human driver model for one that learnt by practising against copies of itself.</PageHead>
      <div className="grid gap-4 items-start lg:grid-cols-[290px_1fr_300px]">
        <Section title="Scenario">
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); setSide('a'); run.mutate(spec) }}>
            <label className="block text-sm">Roundabout<select className="input mt-1" value={spec.site} onChange={(e) => set({ site: e.target.value })}>{meta?.sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
            <label className="block text-sm">Drivers<select className="input mt-1" value={spec.driver} onChange={(e) => set({ driver: e.target.value as Junction['driver'] })}>
              <option value="learnt">Learnt</option><option value="mixed">Half learnt, half human model</option><option value="human">Human model</option></select></label>
            {spec.driver !== 'human' && <Slider label="Courtesy" value={spec.courtesy} min={0} max={60} step={5} unit="°" onChange={(courtesy) => set({ courtesy })} hint="0° looks after itself. 45° weighs others equally." />}
            {spec.driver !== 'human' && <label className="flex gap-2 text-sm"><input type="checkbox" className="accent-brand mt-0.5 size-4" checked={spec.guard} onChange={(e) => set({ guard: e.target.checked })} /><span>Safety rule<span className="block text-xs text-ink-soft">A fixed check that can refuse a tight entry</span></span></label>}
            <Slider label="Vehicles an hour on each arm" value={spec.flow} min={100} max={600} step={25} onChange={(flow) => set({ flow })} />
            <Slider label="Articulated trucks" value={spec.trucks} min={0} max={60} step={5} unit="%" onChange={(trucks) => set({ trucks })} />
            <label className="block text-sm">Random seed<input type="number" className="input mt-1" min={0} max={9999} value={spec.seed} onChange={(e) => set({ seed: Math.min(9999, Math.max(0, Math.trunc(+e.target.value) || 0)) })} /></label>
            <button className="btn-primary w-full" disabled={run.isPending}>{run.isPending ? 'Simulating…' : 'Run'}</button>
          </form>
        </Section>
        <Section title={shown ? site?.name ?? '' : 'Simulation'} action={run.data?.b && (
          <div className="flex rounded-md border border-line overflow-hidden text-sm" role="group" aria-label="Which drivers to show">
            {(['a', 'b'] as const).map((x) => <button key={x} aria-pressed={side === x} onClick={() => setSide(x)} className={`px-3 py-1.5 cursor-pointer ${side === x ? 'bg-brand text-white' : 'bg-white'}`}>{x === 'a' ? 'Your drivers' : 'Human model'}</button>)}
          </div>)}>
          <Key items={KEY} />
          {shown && scene && meta ? <Player play={shown.play} scene={scene} truck={meta.truck} label={`Animation of ${shown.play.vehicles.length} vehicles at ${site?.name}. ${shown.metrics.collisions} crashes.`} /> : run.isPending ? <Spinner label="Simulating" /> : null}
          <ErrorBox error={run.error} />
        </Section>
        <div className="space-y-4">
          <Section title="Result" note={run.data?.b ? 'Same arrivals, same seed, different drivers.' : undefined}>{run.data && <Compare a={run.data.a} b={run.data.b} />}</Section>
          <Section title="Keep it"><SaveBox spec={spec} suggested="Compact roundabout" /></Section>
        </div>
      </div>
    </>
  )
}

function Compare({ a, b }: { a: R; b: R | null }) {
  const rows: [string, (m: JunctionMetrics) => string][] = [
    ['Entered', (m) => String(m.entries)], ['Crashes', (m) => String(m.collisions)], ['Car journey', (m) => secs(m.car.journey)], ['Truck journey', (m) => secs(m.heavy.journey)],
    ['Next vehicle arrives after (median)', (m) => secs(m.car.next_vehicle?.[2])], ['Hard braking per 100 entries', (m) => m.hard_braking_per_100.toFixed(1)], ['Close calls per 100 entries (under 1.5 s to a collision)', (m) => m.close_calls_per_100.toFixed(1)],
  ]
  return (
    <div data-testid="result">
      <table className="w-full text-sm">
        <thead><tr><th className="th !px-0">Measure</th><th className="th !px-1 text-right">Yours</th>{b && <th className="th !px-0 text-right">Human</th>}</tr></thead>
        <tbody>{rows.map(([n, f]) => <tr key={n} className="border-t border-line"><th scope="row" className="py-1.5 font-normal text-left">{n}</th><td className="py-1.5 px-1 text-right font-medium whitespace-nowrap">{f(a.metrics)}</td>{b && <td className="py-1.5 text-right whitespace-nowrap">{f(b.metrics)}</td>}</tr>)}</tbody>
      </table>
      <p className="mt-2"><Chip tone={a.metrics.collisions ? 'danger' : 'good'}>{a.metrics.collisions ? 'Crashes: not safe as it is' : 'No crashes in this run'}</Chip></p>
      <p className="text-xs text-ink-soft mt-2">One short run says little. The Learning page has thousands of entries.</p>
    </div>
  )
}
