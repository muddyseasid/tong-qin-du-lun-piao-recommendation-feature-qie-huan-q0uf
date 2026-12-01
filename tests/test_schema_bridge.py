from copy import deepcopy

from ferrypass.schema_bridge.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'v2-decode', 'version': 'v2', 'percent_scale': 1, 'trip_multiplier': 1, 'enabled': True},
 {'id': 'v1-decode', 'version': 'v1', 'percent_scale': 100, 'trip_multiplier': 2, 'enabled': True}]
UPSTREAM = {'gate_watermarks': {'items': ['v2-live', 'v1-live'],
                     'reasons': {'v2-future': 'future_or_untrusted_observation'},
                     'available': {'v1': [{'id': 'v1-live',
                                           'rider': 'p42',
                                           'wharf': 'quay',
                                           'version': 'v1',
                                           'seen': '2026-12-01T07:50:00.000000+00:00',
                                           'trust': True,
                                           'crowd': 1,
                                           'trips': 4}],
                                   'v2': [{'id': 'v2-live',
                                           'rider': 'p42',
                                           'wharf': 'quay',
                                           'version': 'v2',
                                           'seen': '2026-12-01T07:50:00.000000+00:00',
                                           'trust': True,
                                           'crowd': 45,
                                           'trips': 14}]},
                     'versions': ['v2', 'v1'],
                     'zone': 'north'}}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['v2-live'], 'features': {'crowd_pct': 45, 'trips_14d': 14}, 'source': 'v2'}


def test_current_schema_bridge_decision_matches_reference():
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
    accepted, rejected = materialize([], [dict(ROWS[0], version=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('version:')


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


def test_bad_preferred_scale_falls_back_to_compatible_revision():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows[0]["percent_scale"] = 100
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["source"] == "v1"
    assert decision["features"] == {"crowd_pct": 100, "trips_14d": 8}
