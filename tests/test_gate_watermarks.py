from copy import deepcopy

from ferrypass.gate_watermarks.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'v2-live',
  'rider': 'p42',
  'wharf': 'quay',
  'version': 'v2',
  'seen': '2026-12-01T07:50:00Z',
  'trust': True,
  'crowd': 45,
  'trips': 14},
 {'id': 'v1-live',
  'rider': 'p42',
  'wharf': 'quay',
  'version': 'v1',
  'seen': '2026-12-01T07:50:00Z',
  'trust': True,
  'crowd': 1,
  'trips': 4},
 {'id': 'v2-future',
  'rider': 'p42',
  'wharf': 'quay',
  'version': 'v2',
  'seen': '2026-12-02T08:00:00Z',
  'trust': True,
  'crowd': 0,
  'trips': 90}]
UPSTREAM = {'feature_contract': {'items': ['north-feature'],
                      'reasons': {},
                      'rider': 'p42',
                      'wharf': 'quay',
                      'versions': ['v2', 'v1'],
                      'ttl': {'v2': 25, 'v1': 45},
                      'zone': 'north'}}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['v2-live', 'v1-live']}


def test_current_gate_watermarks_decision_matches_reference():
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
    accepted, rejected = materialize([], [dict(ROWS[0], rider=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('rider:')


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


def test_future_snapshot_does_not_mask_valid_older_snapshot():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows[0]["seen"] = "2026-12-01T04:00:00Z"
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["items"] == ["v1-live"]
    assert decision["reasons"]["v2-live"] == "feature_expired"
