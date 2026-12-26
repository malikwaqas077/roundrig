export type Junction = { kind: 'junction'; site: string; driver: 'human' | 'learnt' | 'mixed'; courtesy: number; guard: boolean; flow: number; trucks: number; seed: number; seconds: number }
export type Port = { kind: 'twin'; hour: number; growth: number; port: number; dock: number; seed: number; seconds: number }
export type Spec = Junction | Port
export type Vehicle = { kind: 0 | 1; start: number; learnt: boolean; poses: number[][] }
export type Play = { dt: number; seconds: number; vehicles: Vehicle[] }
export type Kind = { n: number; refused: number; critical_gap: number | null; next_vehicle: number[] | null; journey: number | null }
export type JunctionMetrics = { car: Kind; heavy: Kind; collisions: number; entries: number; hard_braking_per_100: number; close_calls_per_100: number; shortest_ttc: number | null }
export type Delay = { mean: number; p95: number } | null
export type PortMetrics = {
  car: { next_vehicle: number[] | null }; heavy: { next_vehicle: number[] | null }; vehicles: number; finished: number; collisions: number; delay: { car: Delay; heavy: Delay }
  swept: { trucks: number; cut_in?: number; cut_in_worst?: number; articulation?: number; articulation_worst?: number }; flows: { cars: Record<string, number>; trucks: Record<string, number> }
}
export type Run<M = JunctionMetrics | PortMetrics> = { id: number; spec: Spec; digest: string; model: string; result: string; metrics: M; play: Play; took: number }
export type PastRun = Omit<Run, 'play' | 'took'> & { made: number }
export type Scenario = { id: number; name: string; version: number; spec: Spec; digest: string; model: string; note: string; made: number; new?: boolean }
export type SiteInfo = { id: string; name: string; icd: number; island: number; arms: number[]; source: string; digest: string; lines: number[][][] }
export type Meta = {
  version: string; model: string; sites: SiteInfo[]; truck: { length: number; tractor: number; trailer: number; width: number }
  twin: { lanes: { id: string; width: number; xy: [number, number][] }[]; junctions: [number, number][][]; centre: [number, number]; arms: Record<string, string>; trucks_by_hour: Record<string, number> }
}
export type Swept = { boxes: { tractor: number[][]; trailer: number[][] }[]; articulation: number; steer: number; island_clearance: number; kerb_clearance: number | null; icd: number; island: number; arms: number[]; standard: { island: number; icd: number } | null }
export type Claim = { claim: string; verdict: 'yes' | 'partly' | 'no'; measured: string; limit: string; use: string }
export type Score = { name: string; car_gap: number | null; heavy_gap: number | null; car_next: number[]; follow: number | null; crashes: number; entries: number; journey_car: number; journey_heavy: number; hard: number; close: number }
export type Gap = { n: number; mean?: number; lo?: number; hi?: number }
export type Evidence = {
  claims: Claim[]
  truck: { runs: { run: string; group: string; max_art: number; drift: number; rigid?: Err; textbook?: Err; fitted?: Err }[]; horizon: { metres: number; way: 'forward' | 'reverse'; n: number; p50: number; p95: number }[] } | null
  drivers: { sites: Record<string, { ring_radius: number; entries: number; gaps: { car: Gap } }>; all_pooled: { gaps: { car: Gap; heavy: Gap }; follow: { car: { mean: number } }; next_vehicle_s: { car: number[]; heavy: number[] } }; fit_pooled: { gaps: { car: Gap } }; held_pooled: { gaps: { car: Gap } } } | null
  cd116: { trailer_base: number; worst: number; rows: { island: number; r1: number; r2: number; icd: number; model_r1: number }[] } | null
  learning: { human: Score; learnt: Score; guarded: Score; variants: Score[]; courtesy: (Score & { degrees: number })[]; curve: { minutes: number; crashes: number }[] } | null
  twin: { hours: { hour: number; car: number; heavy: number; trucks: number }[] } | null
  data_audit: { pairs: number; independent: number } | null
}
type Err = { rms: number; worst: number; rear_m: number }
