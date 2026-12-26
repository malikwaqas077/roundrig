import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import type { Spec } from '../api/types'

export const useMeta = () => useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity })
export const useEvidence = () => useQuery({ queryKey: ['evidence'], queryFn: api.evidence, staleTime: Infinity })

const DRIVER = { human: 'human model', learnt: 'learnt driver', mixed: 'half learnt, half human' } as const
export function describe(s: Spec, sites: { id: string; name: string }[] = []): string {
  if (s.kind === 'twin') return `Dock Gate 1, ${clock(s.hour)}, traffic ${s.growth}%, port trucks ${s.port}%, seed ${s.seed}`
  const name = sites.find((x) => x.id === s.site)?.name ?? s.site
  return `${name}, ${DRIVER[s.driver]}, ${s.flow} an hour per arm, ${s.trucks}% trucks${s.driver === 'human' ? '' : `, courtesy ${s.courtesy}°, safety rule ${s.guard ? 'on' : 'off'}`}, seed ${s.seed}`
}
export const clock = (h: number) => `${String(h).padStart(2, '0')}:00`
export const secs = (v: number | null | undefined, d = 1) => (v == null ? 'too few' : `${v.toFixed(d)} s`)

/** Which fields differ between two scenarios, in words. */
export function changes(a: Spec, b: Spec): string[] {
  const x = a as Record<string, unknown>, y = b as Record<string, unknown>
  return Object.keys(y).filter((k) => x[k] !== y[k]).map((k) => `${k} ${x[k] ?? 'none'} → ${y[k]}`)
}

/** Opening a saved scenario hands its settings to the page that can run it. */
let handed: Spec | null = null
export const hand = (s: Spec) => { handed = s }
export const take = <K extends Spec['kind']>(kind: K): Extract<Spec, { kind: K }> | null => {
  if (handed?.kind !== kind) return null
  const s = handed as Extract<Spec, { kind: K }>
  handed = null
  return s
}
