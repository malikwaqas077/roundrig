import { CheckCircle2, CircleSlash, MinusCircle } from 'lucide-react'
import { Chip, ErrorBox, PageHead, Section, Spinner } from '../components/ui'
import { useEvidence } from '../lib/data'

const V = { yes: { tone: 'good', text: 'Credible', icon: CheckCircle2 }, partly: { tone: 'warn', text: 'Partly', icon: MinusCircle }, no: { tone: 'danger', text: 'Not credible yet', icon: CircleSlash } } as const

export function CredibilityPage() {
  const q = useEvidence()
  if (q.isPending) return <Spinner />
  const c = q.data?.claims ?? []
  const n = (v: string) => c.filter((x) => x.verdict === v).length
  return (
    <>
      <PageHead title="Where can this be believed?">Each line compares the model with real measurements or a published standard. The limits are written in the code, so a worse result changes the verdict.</PageHead>
      <ErrorBox error={q.error} />
      <p className="flex flex-wrap gap-2 mb-4" data-testid="tally"><Chip tone="good">{n('yes')} credible</Chip><Chip tone="warn">{n('partly')} partly</Chip><Chip tone="danger">{n('no')} not credible yet</Chip></p>
      <ul className="space-y-3" data-testid="claims">
        {c.map((x) => { const v = V[x.verdict], Icon = v.icon; return (
          <li key={x.claim} className="card p-4 grid gap-x-6 gap-y-2 md:grid-cols-[1.1fr_1.6fr_1.3fr]">
            <div><h2 className="font-semibold">{x.claim}</h2><p className="mt-1.5"><Chip tone={v.tone}><Icon size={13} aria-hidden /> {v.text}</Chip></p></div>
            <div className="text-sm"><p className="text-xs text-ink-soft">Measured</p><p>{x.measured}</p><p className="text-xs text-ink-soft mt-1">Limit: {x.limit}</p></div>
            <div className="text-sm"><p className="text-xs text-ink-soft">What it can be used for</p><p>{x.use}</p></div>
          </li>) })}
      </ul>
      <Section className="mt-4" title="What would be needed next">
        <ul className="list-disc pl-5 text-sm space-y-1.5 max-w-prose">
          <li>Drone or roadside recordings at a Felixstowe junction, to measure UK drivers, two-lane rings and trucks among them.</li>
          <li>Tests of a loaded truck above 14 km/h, where tyre slip starts to matter.</li>
          <li>Many more heavy vehicles that turned a gap down. Seven roundabouts gave only 132.</li>
          <li>A safety case and an operating domain agreed with the vehicle operator. Nothing here replaces either.</li>
        </ul>
      </Section>
    </>
  )
}
