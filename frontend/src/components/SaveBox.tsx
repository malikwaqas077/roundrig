import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { Spec } from '../api/types'
import { ErrorBox, Good } from './ui'

/** Save the current settings as a named, versioned scenario, or prove that the run repeats exactly. */
export function SaveBox({ spec, suggested }: { spec: Spec; suggested: string }) {
  const [name, setName] = useState(suggested)
  const qc = useQueryClient()
  const save = useMutation({ mutationFn: () => api.save({ name, note: '', spec }), onSuccess: () => qc.invalidateQueries({ queryKey: ['scenarios'] }) })
  const again = useMutation({ mutationFn: () => api.repeat(spec) })
  return (
    <div className="space-y-2">
      <label className="block text-sm">Scenario name<input className="input mt-1" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
      <div className="flex flex-wrap gap-2">
        <button className="btn-ghost" disabled={save.isPending || name.trim().length < 2} onClick={() => save.mutate()}>Save scenario</button>
        <button className="btn-ghost" disabled={again.isPending} onClick={() => again.mutate()}>{again.isPending ? 'Running twice…' : 'Check it repeats'}</button>
      </div>
      {save.data && <Good>{save.data.new ? `Saved as version ${save.data.version}.` : `Nothing changed since version ${save.data.version}, so no new version was made.`}</Good>}
      {again.data && (again.data.same ? <Good>Two separate runs gave the same output, fingerprint {again.data.first}.</Good> : <ErrorBox error="The two runs differ. Please report this." />)}
      <ErrorBox error={save.error ?? again.error} />
    </div>
  )
}
