import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { JunctionMetrics, PastRun, PortMetrics, Scenario } from '../api/types'
import { Chip, ErrorBox, PageHead, Section, Spinner } from '../components/ui'
import { changes, describe, hand, secs, useMeta } from '../lib/data'

const line = (r: PastRun) => {
  if (r.spec.kind === 'twin') { const m = r.metrics as PortMetrics; return `car delay ${secs(m.delay.car?.mean)}, truck delay ${secs(m.delay.heavy?.mean)}` }
  const m = r.metrics as JunctionMetrics
  return `${m.collisions} crashes in ${m.entries} entries, truck journey ${secs(m.heavy.journey)}`
}

export function ScenariosPage() {
  const meta = useMeta().data
  const s = useQuery({ queryKey: ['scenarios'], queryFn: api.scenarios }), r = useQuery({ queryKey: ['runs'], queryFn: api.runs, staleTime: 0 })
  const go = useNavigate()
  const open = (x: Scenario | PastRun) => { hand(x.spec); go(x.spec.kind === 'twin' ? '/port' : '/junction') }
  const names = [...new Set((s.data ?? []).map((x) => x.name))]
  return (
    <>
      <PageHead title="Scenarios and runs">A scenario holds everything needed to repeat a run. Changing one makes a new version, and old versions stay as they were.</PageHead>
      <ErrorBox error={s.error ?? r.error} />
      <Section title="Saved scenarios" note={<>Model version <code>{meta?.model}</code>. It changes with the learnt network, the road map or the traffic counts.</>}>
        {s.isPending ? <Spinner /> : !names.length ? <p className="text-sm">Nothing saved yet. Set one up on the <Link className="underline text-brand" to="/junction">Roundabout</Link> or <Link className="underline text-brand" to="/port">Felixstowe</Link> page.</p> :
          <ul className="space-y-4" data-testid="scenarios">{names.map((n) => { const v = s.data!.filter((x) => x.name === n); return (
            <li key={n}><h3 className="font-semibold">{n}</h3><ul className="divide-y divide-line border border-line rounded-md mt-1">{v.map((x, i) => (
              <li key={x.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2 text-sm"><Chip tone={i ? 'plain' : 'brand'}>Version {x.version}</Chip><span className="flex-1 min-w-60">{v[i + 1] && v[i + 1].spec.kind === x.spec.kind ? changes(v[i + 1].spec, x.spec).join(', ') : describe(x.spec, meta?.sites)}</span>
                {x.model !== meta?.model && <Chip tone="warn">Made with an older model</Chip>}<code className="text-xs text-ink-soft">{x.digest}</code><button className="btn-ghost !py-1" onClick={() => open(x)}>Open version {x.version}</button></li>))}</ul></li>) })}</ul>}
      </Section>
      <Section className="mt-4" title="Your last runs" note="The result fingerprint covers every position of every vehicle. Same scenario, same fingerprint.">
        {r.isPending ? <Spinner /> : !r.data?.length ? <p className="text-sm">No runs yet.</p> :
          <div className="overflow-x-auto"><table className="w-full"><thead><tr className="border-b border-line"><th className="th">Scenario</th><th className="th">Result</th><th className="th">Fingerprint</th><th className="th"><span className="sr-only">Open</span></th></tr></thead><tbody>
            {r.data.map((x) => <tr key={x.id} className="border-b border-line"><td className="td min-w-64">{describe(x.spec, meta?.sites)}</td><td className="td min-w-56">{line(x)}</td><td className="td"><code className="text-xs">{x.result}</code></td><td className="td"><button className="btn-ghost !py-1" aria-label={`Open run ${x.id}`} onClick={() => open(x)}>Open</button></td></tr>)}
          </tbody></table></div>}
      </Section>
    </>
  )
}
