from copy import deepcopy

from ferrypass.wharf_context.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'q', 'wharf': 'quay', 'zone': 'north', 'minutes': 16, 'available': True},
 {'id': 'park', 'wharf': 'park', 'zone': 'east', 'minutes': 35, 'available': True}]
UPSTREAM = {}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['q'], 'zone': 'north'}


def test_current_wharf_context_decision_matches_reference():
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
    accepted, rejected = materialize([], [dict(ROWS[0], wharf=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('wharf:')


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


def test_wrong_side_access_cannot_inherit_wharf_features():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    request["walk_minutes"] = 20
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["items"] == []
    assert decision["reasons"]["access"] == "walk_time_exceeds_limit"


def test_round_trip_resolves_the_return_wharf_ticket_group():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows.append({'id': 'pier', 'wharf': 'pier', 'zone': 'north', 'minutes': 10, 'available': True})
    request['return_wharf'] = 'pier'
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['zone'] == 'north'
    assert decision['return_wharf'] == 'pier'
    assert decision['return_zone'] == 'north'
    assert 'return_access' not in decision['reasons']


def test_unknown_return_wharf_blocks_the_return_leg():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    request['return_wharf'] = 'nowhere'
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['return_zone'] is None
    assert decision['reasons']['return_access'] == 'wharf_unknown'
    assert decision['zone'] == 'north'


def test_one_way_request_carries_no_return_fields():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    decision = inspect(rows, request, upstream, AT)['decision']
    assert 'return_wharf' not in decision
    assert 'return_zone' not in decision
