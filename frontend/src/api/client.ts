import type * as T from './types'

// The first reply sets the cookie that keeps this visitor's scenarios apart, so later requests wait for it.
let ready: Promise<unknown> | null = null

async function send<R>(path: string, body?: unknown): Promise<R> {
  await (ready ??= fetch('api/meta').then((r) => r.arrayBuffer()).catch(() => { ready = null }))
  const r = await fetch(`api/${path}`, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) {
    const d = (await r.json().catch(() => null))?.detail
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => `${x.loc?.at(-1)}: ${x.msg}`).join('. ') : `Request failed (${r.status})`)
  }
  return r.json()
}

export const api = {
  meta: () => send<T.Meta>('meta'),
  run: <M,>(spec: T.Spec) => send<T.Run<M>>('runs', spec),
  repeat: (spec: T.Spec) => send<{ same: boolean; first: string; second: string }>('repeat', spec),
  runs: () => send<T.PastRun[]>('runs'),
  save: (b: { name: string; note: string; spec: T.Spec }) => send<T.Scenario>('scenarios', b),
  scenarios: () => send<T.Scenario[]>('scenarios'),
  swept: (q: { icd: number; island: number; turn: number; trailer: number }) => send<T.Swept>(`swept?${new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)]))}`),
  evidence: () => send<T.Evidence>('evidence'),
}
