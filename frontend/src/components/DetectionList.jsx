import { useState } from 'react'
import { buildAgreement } from '../utils/detectionAgreement'

const labels = { zscore: 'Z-score', growth: '증가율' }
const format = (value, detector) =>
  value == null
    ? '—'
    : detector === 'growth'
      ? `${(value * 100).toFixed(1)}%`
      : value.toFixed(2)

export default function DetectionList({ detections, onSelect }) {
  const [detector, setDetector] = useState('all')
  const [order, setOrder] = useState('year')
  const [agreement, setAgreement] = useState('all')
  const [page, setPage] = useState(0)
  const agreementFor = buildAgreement(detections)
  const rows = detections
    .filter((row) => agreement === 'all' || (agreement === 'both'
      ? agreementFor(row) === 'both' : ['zscore', 'growth'].includes(agreementFor(row))))
    .filter((row) => detector === 'all' || row.detector === detector)
    .toSorted((a, b) =>
      order === 'score'
        ? a.detector.localeCompare(b.detector) ||
          b.score - a.score ||
          b.year - a.year
        : b.year - a.year ||
          a.detector.localeCompare(b.detector) ||
          a.threshold - b.threshold,
    )

  const pageCount = Math.max(1, Math.ceil(rows.length / 20))
  const currentPage = Math.min(page, pageCount - 1)

  return (
    <section className="detections" aria-label="탐지 결과">
      <div className="chart-heading">
        <div>
          <h2>
            탐지 결과 <span className="unit">{rows.length}건</span>
          </h2>
          <p>기관 쌍을 선택하면 해당 타임라인과 탐지 연도로 이동합니다.</p>
        </div>
      </div>
      <div className="detection-filters">
        <label>
          탐지 방법
          <select
            value={detector}
            onChange={(event) => {
              setDetector(event.target.value)
              setPage(0)
            }}
          >
            <option value="all">전체</option>
            <option value="zscore">Z-score</option>
            <option value="growth">증가율</option>
          </select>
        </label>
        <label>
          방법 일치
          <select value={agreement} onChange={(event) => {
            setAgreement(event.target.value)
            setPage(0)
          }}>
            <option value="all">전체</option>
            <option value="both">두 방법 모두 탐지</option>
            <option value="single">한 방법만 탐지</option>
          </select>
        </label>
        <label>
          정렬
          <select
            value={order}
            onChange={(event) => {
              setOrder(event.target.value)
              setPage(0)
            }}
          >
            <option value="year">최근 연도순</option>
            <option value="score">방법별 점수 높은 순</option>
          </select>
        </label>
      </div>
      <p className="detection-note">
        같은 연도라도 탐지 방법·임계값이 다르면 별도 결과입니다. 점수는 탐지
        방법별로 비교합니다. 방법 일치는 같은 기관 쌍·분야·연도·시나리오·보정에서
        Z-score와 증가율이 모두 탐지했는지 구분합니다. 표시 건수는 탐지 행 수입니다.
      </p>
      {pageCount > 1 && (
        <div className="pagination">
          <button
            disabled={currentPage === 0}
            onClick={() => setPage(currentPage - 1)}
          >
            이전 결과
          </button>
          <span>
            {currentPage + 1} / {pageCount} 페이지
          </span>
          <button
            disabled={currentPage + 1 === pageCount}
            onClick={() => setPage(currentPage + 1)}
          >
            다음 결과
          </button>
        </div>
      )}
      {rows.length === 0 ? (
        <p role="status" className="detection-note">
          선택한 조건의 탐지 결과가 없습니다.
        </p>
      ) : (
        <div className="table-scroll">
          <table>
            <caption className="sr-only">전체 기관 쌍의 탐지 결과</caption>
            <thead>
              <tr>
                <th scope="col">연도</th>
                <th scope="col">기관 쌍 · 분야</th>
                <th scope="col">탐지 방법</th>
                <th scope="col">방법 일치</th>
                <th scope="col">점수</th>
                <th scope="col">임계값</th>
                <th scope="col">공동논문 수</th>
                <th scope="col">시나리오</th>
              </tr>
            </thead>
            <tbody>
              {rows
                .slice(currentPage * 20, (currentPage + 1) * 20)
                .map((row, index) => (
                  <tr
                    key={`${row.run_id}-${row.scenario_id || '원본 실시간 계산'}-${row.year}-${row.detector}-${row.threshold}-${row.correction_id}-${index}`}
                  >
                    <th scope="row">{row.year}</th>
                    <td>
                      <button
                        className="pair-link"
                        onClick={() => onSelect(row)}
                      >
                        {row.domestic_name || row.domestic_id} /{' '}
                        {row.foreign_name || row.foreign_id} · {row.field}
                      </button>
                    </td>
                    <td>{labels[row.detector] || row.detector}</td>
                    <td>{{ both: '두 방법', zscore: 'Z-score만', growth: '증가율만' }[agreementFor(row)] || '—'}</td>
                    <td>{format(row.score, row.detector)}</td>
                    <td>{format(row.threshold, row.detector)}</td>
                    <td>{row.collab_count ?? '—'}</td>
                    <td>{row.scenario_id || '원본 실시간 계산'}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
