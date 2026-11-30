"""제출 보고서가 실제 평가표와 어긋나면 최종 검사를 실패시킨다."""
from pathlib import Path

import pytest

from scripts.check_release import verify_report
from web.data_store import DataStore

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/Project7_Final_Evaluation.md'


@pytest.fixture(scope='module')
def metrics():
    return DataStore(ROOT / 'data/sample/actual/four_fields_2015_2025_v2.zip').metrics


def test_report_matches_all_saved_experiments(metrics):
    assert verify_report(REPORT, metrics) == 84


@pytest.mark.parametrize('column', [4, 6])
def test_changed_count_or_ratio_in_report_is_rejected(tmp_path, metrics, column):
    lines = REPORT.read_text(encoding='utf-8').splitlines()
    for index, line in enumerate(lines):
        if line.startswith('| zscore |'):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            cells[column] = str(float(cells[column]) + 1)
            lines[index] = '| ' + ' | '.join(cells) + ' |'
            break
    changed = tmp_path / 'changed-report.md'
    changed.write_text('\n'.join(lines), encoding='utf-8')
    with pytest.raises(ValueError, match='보고서 수치 불일치'):
        verify_report(changed, metrics)
