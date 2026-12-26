import { describe as group, expect, it } from 'vitest'
import type { Junction } from '../api/types'
import { changes, clock, describe, hand, secs, take } from './data'

const a: Junction = { kind: 'junction', site: 'uk40', driver: 'learnt', courtesy: 20, guard: true, flow: 350, trucks: 25, seed: 1, seconds: 120 }

group('scenario words', () => {
  it('describes a run and leaves courtesy out for the human model', () => {
    expect(describe(a, [{ id: 'uk40', name: 'UK compact' }])).toBe('UK compact, learnt driver, 350 an hour per arm, 25% trucks, courtesy 20°, safety rule on, seed 1')
    expect(describe({ ...a, driver: 'human' })).not.toContain('courtesy')
  })
  it('lists only what changed', () => expect(changes(a, { ...a, trucks: 40 })).toEqual(['trucks 25 → 40']))
  it('hands a scenario over once, to the right page', () => {
    hand(a)
    expect(take('twin')).toBeNull()
    expect(take('junction')).toEqual(a)
    expect(take('junction')).toBeNull()
  })
  it('says when there was too little to measure', () => { expect(secs(null)).toBe('too few'); expect(clock(8)).toBe('08:00') })
})
