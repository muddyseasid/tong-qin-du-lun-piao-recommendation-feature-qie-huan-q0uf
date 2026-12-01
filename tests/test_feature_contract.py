from copy import deepcopy

from ferrypass.feature_contract.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'north-feature',
  'zone': 'north',
  'current': 'v2',
  'fallback': 'v1',
  'ttl_minutes': 25,
  'old_ttl': 45,
  'support': ['crowd_pct', 'trips_14d']},
 {'id': 'east-feature',
  'zone': 'east',
  'current': 'v1',
  'fallback': 'v0',
  'ttl_minutes': 18,
  'old_ttl': 36,
  'support': ['crowd_pct', 'trips_14d']}]
UPSTREAM = {'wharf_context': {'items': ['q'], 'reasons': {}, 'wharf': 'quay', 'zone': 'north', 'rider': 'p42'}}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['north-feature'], 'versions': ['v2', 'v1']}


def test_current_feature_contract_decision_matches_reference():
    receipt = inspect(deepcopy(ROWS), QUERY, UPSTREAM, AT)
    assert receipt['evaluated'] == len(ROWS)
    assert receipt['rejected'] == []
    for key, value in EXPECTED.items():
        assert receipt['decision'][key] == value


def test_duplicate_identifiers_leave_previous_revision_intact():
    accepted, rejected = materialize(ROWS, [ROWS[0], dict(ROWS[0], operation='remove')], allow_remove=True)
    assert sorted(row['id'] for row in accepted) == sorted(row['id'] for row in ROWS)
    assert [item['reason'] for item in rejected] == ['ambiguous_identifier', 'ambiguous_identifier']


def test_invalid_supplier_value_is_quarantined_at_its_row():
    accepted, rejected = materialize([], [dict(ROWS[0], zone=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('zone:')


def test_temporal_window_is_half_open():
    effective, _ = materialize([], [dict(row, ends=QUERY['at']) for row in ROWS], allow_remove=False)
    assert len(effective) == len(ROWS)
    assert run(effective, QUERY, UPSTREAM, AT) == run([], QUERY, UPSTREAM, AT)


def test_delta_withdrawal_removes_only_its_object():
    baseline, _ = materialize([], ROWS, allow_remove=False)
    removed = ROWS[0]['id']
    accepted, rejected = materialize(baseline, [{'id': removed, 'operation': 'remove'}], allow_remove=True)
    assert [row['id'] for row in accepted] == sorted(row['id'] for row in baseline if row['id'] != removed)
    unchanged, duplicate = materialize(accepted, [{'id': removed, 'operation': 'remove'}], allow_remove=True)
    assert rejected == []
    assert duplicate[0]['reason'] == 'unknown_withdrawal'
    assert unchanged == accepted


def test_invalid_incumbent_ttl_denies_the_contract():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows[0]["ttl_minutes"] = -1
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["versions"] == []
    assert decision["reasons"]["contract"] == "contract_unavailable"
