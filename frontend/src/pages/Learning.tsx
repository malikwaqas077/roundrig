import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Score } from '../api/types'
import { ErrorBox, PageHead, Section, Spinner, axis, tip } from '../components/ui'
import { secs, useEvidence } from '../lib/data'

const per = (s: Score) => { const r = (1000 * s.crashes) / s.entries; return r.toFixed(r < 1 ? 2 : 1) }

export function LearningPage() {
  const q = useEvidence(), l = q.data?.learning, d = q.data?.drivers
  if (q.isPending) return <Spinner />
  if (!l || !d) return <ErrorBox error={q.error ?? 'No learning results are saved.'} />
  const real = d.all_pooled
  const rows: [string, Score][] = [['Human model', l.human], ['Learnt driver', l.learnt], ['Learnt driver with the safety rule', l.guarded], ...l.variants.map((v): [string, Score] => [v.name, v])]
  return (
    <>
      <PageHead title="Learning to share the road">One small network drives every vehicle and practises against copies of itself. It is scored on progress, comfort and crashes, on what it does to others, and on whether a real driver would have taken the same gap.</PageHead>
      <Section title="On roundabouts it never saw" note="All drivers face the same arrivals on twelve layouts that were not used in training, at two traffic levels, with 20% trucks.">
        <div className="overflow-x-auto"><table className="w-full" data-testid="scores"><thead><tr className="border-b border-line">{['Drivers', 'Crashes per 1,000 entries', 'Next vehicle arrives after: 5%, median', 'Gap needed, cars', 'Car journey', 'Truck journey', 'Hard braking per 100', 'Close calls per 100'].map((h, i) => <th key={h} className={`th ${i ? 'text-right' : ''}`}>{h}</th>)}</tr></thead>
          <tbody>
            <tr className="border-b border-line bg-brand-soft/60"><td className="td font-medium">Real drivers (openDD)</td><td className="td text-right">not recorded</td><td className="td text-right">{real.next_vehicle_s.car[0].toFixed(1)} s, {real.next_vehicle_s.car[2].toFixed(1)} s</td><td className="td text-right">{secs(real.gaps.car.mean)}</td><td className="td text-right" colSpan={4}>other traffic, not comparable</td></tr>
            {rows.map(([n, s]) => <tr key={n} className="border-b border-line"><td className="td font-medium">{n}</td><td className="td text-right">{per(s)}</td><td className="td text-right">{s.car_next[0].toFixed(1)} s, {s.car_next[2].toFixed(1)} s</td><td className="td text-right">{secs(s.car_gap)}</td><td className="td text-right">{secs(s.journey_car)}</td><td className="td text-right">{secs(s.journey_heavy)}</td><td className="td text-right">{s.hard.toFixed(1)}</td><td className="td text-right">{s.close.toFixed(1)}</td></tr>)}
          </tbody></table></div>
        <p className="text-sm mt-3">Two parts of my design did not pay off as I expected. The driver trained only for itself crashed less than the main one, and the real-gap term made braking gentler without cutting crashes. Each was trained once, so small differences may be chance.</p>
        <p className="text-xs text-ink-soft mt-2">{l.learnt.entries.toLocaleString('en-GB')} entries each. "Gap needed" is the critical gap, estimated in the same way for real and simulated drivers. It uses only drivers who turned a gap down, so it reads a little high for both. A close call is under 1.5 seconds from a collision if nobody reacts. The safety rule is a fixed check, separate from the network, that refuses entries with too little time.</p>
      </Section>
      <div className="grid gap-4 mt-4 lg:grid-cols-2">
        <Section title="What courtesy changes" note="The same trained network, told to weigh others more or less. No safety rule here.">
          <div className="overflow-x-auto"><table className="w-full" data-testid="courtesy"><thead><tr className="border-b border-line">{['Courtesy', 'Crashes per 1,000', 'Car journey', 'Truck journey', 'Close calls per 100'].map((h, i) => <th key={h} className={`th ${i ? 'text-right' : ''}`}>{h}</th>)}</tr></thead>
            <tbody>{l.courtesy.map((s) => <tr key={s.degrees} className="border-b border-line"><td className="td font-medium">{s.degrees}°</td><td className="td text-right">{per(s)}</td><td className="td text-right">{secs(s.journey_car)}</td><td className="td text-right">{secs(s.journey_heavy)}</td><td className="td text-right">{s.close.toFixed(1)}</td></tr>)}</tbody></table></div>
        </Section>
        <Section title="Crashes per 1,000 entries while training" note="Higher than in the test above, because in training it still tries things out at random.">
          <div className="h-56"><ResponsiveContainer><LineChart data={l.curve} margin={{ left: -14, right: 16, top: 8, bottom: 12 }}><CartesianGrid stroke="#e9eae5" vertical={false} />
            <XAxis dataKey="minutes" type="number" {...axis} domain={[0, 'dataMax']} tickFormatter={(v) => String(Math.round(v))} label={{ value: 'minutes of training on a 4-core desktop', position: 'insideBottom', offset: -8, fontSize: 11, fill: '#505a64' }} /><YAxis {...axis} />
            <Tooltip {...tip} labelFormatter={(v) => `${Number(v).toFixed(0)} minutes`} formatter={(v) => [Number(v).toFixed(1), 'Crashes per 1,000']} /><Line dataKey="crashes" stroke="#0b6e99" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart></ResponsiveContainer></div>
        </Section>
      </div>
      <Section className="mt-4" title="What real drivers do" note="Measured from the openDD drone recordings: 62 hours at seven German roundabouts. Breuer et al., 2020, CC BY-ND 4.0. Only summary figures are shown here.">
        <div className="overflow-x-auto"><table className="w-full"><thead><tr className="border-b border-line">{['Roundabout', 'Radius driven', 'Entries', 'Gap cars need', '95% range'].map((h, i) => <th key={h} className={`th ${i ? 'text-right' : ''}`}>{h}</th>)}</tr></thead><tbody>
          {Object.entries(d.sites).map(([k, s]) => <tr key={k} className="border-b border-line"><td className="td">{k}</td><td className="td text-right">{s.ring_radius.toFixed(1)} m</td><td className="td text-right">{s.entries.toLocaleString('en-GB')}</td><td className="td text-right font-medium">{secs(s.gaps.car.mean, 2)}</td><td className="td text-right">{s.gaps.car.lo?.toFixed(1)} to {s.gaps.car.hi?.toFixed(1)} s</td></tr>)}
        </tbody></table></div>
        <p className="text-sm mt-3">Five roundabouts together give {secs(d.fit_pooled.gaps.car.mean, 2)}. The two held back give {secs(d.held_pooled.gaps.car.mean, 2)}. Heavy vehicles need {secs(real.gaps.heavy.mean, 2)}, from {real.gaps.heavy.n} drivers.</p>
      </Section>
    </>
  )
}
