"""저장 평가·What-if·보정 비교를 대조한다. 서버·API 키 없이 실행한다."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
METRICS = ('tp', 'fp', 'fn', 'precision', 'recall', 'f1',
           'recall_effective', 'delay_mean', 'missed_pairs', 'decoy_fp')
KEYS = ('domestic_id', 'foreign_id', 'field', 'year')


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def same_value(expected, actual):
    if expected is None or (isinstance(expected, float) and math.isnan(expected)):
        return actual is None
    return actual is not None and math.isclose(float(expected), float(actual), rel_tol=1e-10, abs_tol=1e-10)


def verify_report(path, metrics):
    """마크다운 평가표의 84행을 CSV에 대조한다. 표의 4자리 반올림만 허용한다."""
    titles = {'원본': 'original', '지속 증가 2배': 'step_x2',
              '지속 증가 3배': 'step_x3', '지속 증가 5배': 'step_x5',
              '점진 증가': 'gradual_x3', '한 해 급증': 'spike_x5', '미끼 3배': 'decoy_x3'}
    section = path.read_text(encoding='utf-8').split('## 2. 전체 평가표', 1)[1].split('## 3.', 1)[0]
    seen = set()
    scenario = None
    columns = ('tp', 'fp', 'fn', 'precision', 'recall', 'f1',
               'recall_effective', 'delay_mean', 'missed_pairs', 'decoy_fp')
    for line in section.splitlines():
        if line.startswith('### '):
            scenario = titles.get(line[4:].strip())
        if not line.startswith('|'):
            continue
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        if len(cells) != 13 or cells[0] not in ('zscore', 'growth'):
            continue
        detector = cells[0]
        threshold = float(cells[1].rstrip('%')) / (100 if cells[1].endswith('%') else 1)
        correction = 'none' if cells[2] == '전' else (
            'min_international_total_3' if detector == 'zscore' else 'require_share_increase')
        require(cells[2] in ('전', '후') and scenario is not None, '보고서 실행 조건 오류')
        key = (scenario, detector, threshold, correction)
        require(key not in seen, f'보고서 중복 실행: {key}')
        seen.add(key)
        rows = metrics[(metrics.scenario_id == scenario) & (metrics.detector == detector)
                       & (metrics.threshold == threshold) & (metrics.correction_id == correction)]
        require(len(rows) == 1, f'보고서와 CSV 실행 조건 불일치: {key}')
        for name, cell in zip(columns, cells[3:]):
            expected = rows.iloc[0][name]
            if cell == '—':
                valid = math.isnan(expected) or (name == 'decoy_fp' and scenario != 'decoy_x3')
            else:
                tolerance = 0 if name in ('tp', 'fp', 'fn', 'missed_pairs', 'decoy_fp') else 0.00005000001
                valid = math.isclose(float(cell), float(expected), rel_tol=0, abs_tol=tolerance)
            require(valid, f'보고서 수치 불일치: {key}/{name}')
    require(len(seen) == len(metrics), '보고서 실행 행 누락')
    return len(seen)


def verify(dataset):
    # .env의 개인 DATA_DIR과 별도로 지정한 제출 데이터만 검사한다.
    os.environ['DATA_DIR'] = str(dataset)
    from web.app import app
    from web.data_store import get_store, reload_store
    reload_store()
    store = get_store()
    require(len(store.metrics) > 0, '저장된 평가표가 없습니다.')
    app.config['TESTING'] = True

    def request(client, method, path, **kwargs):
        response = getattr(client, method)(path, **kwargs)
        require(response.status_code == 200, f'{method} {path}: HTTP {response.status_code}')
        body = response.get_json()
        require(body['data_version'] == store.data_version, f'{path}: 데이터 버전 불일치')
        return body

    with app.test_client() as client:
        # 독립 CSV 값과 실제 공개 API의 재계산 결과를 모든 저장 실행에서 대조한다.
        for index, run in enumerate(store.metrics.to_dict('records'), 1):
            params = {key: run[key] for key in ('scenario_id', 'detector', 'threshold', 'correction_id')}
            for key in ('k', 'min_count'):
                value = run.get(key)
                params[key] = 3 if value is None or math.isnan(value) else int(value)
            result = request(client, 'post', '/api/whatif', json=params)
            require(result['metrics'] is not None, f'{run["run_id"]}: 지표 누락')
            for name in METRICS:
                require(same_value(run[name], result['metrics'][name]),
                        f'{run["scenario_id"]}/{run["run_id"]}/{name}: 저장값과 재계산 불일치')
            if index % 12 == 0:
                print(f'What-if {index}/{len(store.metrics)} 일치', flush=True)

        comparisons = request(client, 'get', '/api/comparison?limit=1000')
        require(comparisons['count'] == comparisons['total'] > 0, '보정 비교 누락')
        for run in comparisons['items']:
            params = {key: run[key] for key in ('scenario_id', 'detector', 'threshold', 'correction_id')}
            for name in ('k', 'min_count'):
                if run.get(name) is not None:
                    params[name] = run[name]
            result = request(client, 'get', '/api/comparison/changes', query_string=params)
            before = store.detections[(store.detections.scenario_id == run['scenario_id'])
                                      & (store.detections.run_id == run['run_id']['before'])]
            after = store.detections[(store.detections.scenario_id == run['scenario_id'])
                                     & (store.detections.run_id == run['run_id']['after'])]
            keyset = lambda frame: set(frame[list(KEYS)].itertuples(index=False, name=None))
            old, new = keyset(before), keyset(after)
            truth = keyset(store.injections_for(scenario_id=run['scenario_id']))
            removed, added = old - new, new - old
            expected = {'resolved_false_positive': len(removed - truth),
                        'lost_true_positive': len(removed & truth),
                        'introduced_false_positive': len(added - truth),
                        'introduced_true_positive': len(added & truth)}
            require(result['counts'] == expected, f'{params}: 판정 변화 분류 불일치')
            require(result['total'] == len(removed) + len(added), f'{params}: 변화 건수 불일치')
        print(f'보정 비교 {comparisons["total"]}개 일치', flush=True)

        overview = request(client, 'get', '/api/overview?field=bio&year=2021&country=US&source=live')
        us = [row for row in overview['items'] if row['country_code'] == 'US']
        require(len(us) == 1 and us[0]['collab_count'] == 94
                and same_value(94 / 110, us[0]['share']), '시연 국가 집계 94/110 불일치')
        summary = comparisons['summary']
    report_rows = verify_report(PROJECT_ROOT / 'docs/Project7_Final_Evaluation.md', store.metrics)
    print(f'보고서 평가표 {report_rows}행 일치', flush=True)
    return {'data_version': store.data_version, 'report_rows_checked': report_rows,
            'whatif_runs_checked': len(store.metrics),
            'correction_pairs_checked': comparisons['total'], 'correction_summary': summary,
            'country_example': us[0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=PROJECT_ROOT / 'data/sample/actual/four_fields_2015_2025_v2.zip')
    parser.add_argument('--report', type=Path, default=PROJECT_ROOT / 'results/release-check.json')
    args = parser.parse_args()
    report = {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'dataset': args.dataset.name, 'status': 'failed'}
    try:
        require(args.dataset.is_file(), '검사할 데이터 ZIP 파일이 없습니다.')
        report['dataset_sha256'] = hashlib.sha256(args.dataset.read_bytes()).hexdigest()
        report.update(verify(args.dataset.resolve()))
        report['status'] = 'passed'
    except Exception as error:
        report['error'] = str(error)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
