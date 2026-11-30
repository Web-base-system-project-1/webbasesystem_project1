// 임계값이 다른 같은 탐지기 행을 두 방법의 일치로 세지 않는다.
const keyOf = (row) => JSON.stringify([
  row.domestic_id, row.foreign_id, row.field, row.year,
  row.scenario_id || 'original', row.correction_id || 'none',
])

export function buildAgreement(rows) {
  const groups = new Map()
  for (const row of rows) {
    const key = keyOf(row)
    if (!groups.has(key)) groups.set(key, new Set())
    groups.get(key).add(row.detector)
  }
  return (row) => {
    const methods = groups.get(keyOf(row))
    if (methods?.has('zscore') && methods.has('growth')) return 'both'
    return methods?.has('zscore') ? 'zscore' : methods?.has('growth') ? 'growth' : 'unknown'
  }
}
