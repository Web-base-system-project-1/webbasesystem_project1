import assert from 'node:assert/strict'
import { test } from 'node:test'
import { buildAgreement } from '../src/utils/detectionAgreement.js'

const z = { domestic_id: 'D1', foreign_id: 'F1', field: 'bio', year: 2021, detector: 'zscore', threshold: 2.5 }
const g = { ...z, detector: 'growth', threshold: 1 }

test('compares detector identities before a method filter is applied', () => {
  const agreement = buildAgreement([z, g])
  assert.equal(agreement(z), 'both')
  assert.equal(agreement(g), 'both')
  assert.equal(agreement({ ...z, threshold: 3 }), 'both')
})

test('multiple thresholds from one detector are not detector agreement', () => {
  const agreement = buildAgreement([z, { ...z, threshold: 3 }])
  assert.equal(agreement(z), 'zscore')
})

test('does not mix different pairs, fields, years, scenarios or corrections', () => {
  for (const extra of [
    { domestic_id: 'D2' }, { foreign_id: 'F2' }, { field: 'ai' }, { year: 2022 },
    { scenario_id: 'step_x3' }, { correction_id: 'require_share_increase' },
  ]) {
    const other = { ...g, ...extra }
    const agreement = buildAgreement([z, other])
    assert.equal(agreement(z), 'zscore')
    assert.equal(agreement(other), 'growth')
  }
})
