from copy import deepcopy

from ferrypass.fare_likelihood.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'single',
  'zone': 'north',
  'fare': 'single',
  'price': 4,
  'uses': 1,
  'max_crowd': 100,
  'min_weekly': 0},
 {'id': 'weekly',
  'zone': 'north',
  'fare': 'week-pass',
  'price': 23,
  'uses': 10,
  'max_crowd': 70,
  'min_weekly': 5}]
UPSTREAM = {'schema_bridge': {'items': ['v2-live'],
                   'reasons': {'v2-future': 'future_or_untrusted_observation'},
                   'source': 'v2',
                   'features': {'crowd_pct': 45, 'trips_14d': 14},
                   'zone': 'north'},
            'wharf_context': {'items': ['q'],
                   'reasons': {},
                   'wharf': 'quay',
                   'zone': 'north',
                   'rider': 'p42'}}
ROUND_TRIP_PLAN = {'id': 'round-trip', 'zone': 'north', 'fare': 'round-trip',
                   'price': 7, 'uses': 2, 'max_crowd': 70, 'min_weekly': 0}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['weekly', 'single']}


def test_current_fare_likelihood_decision_matches_reference():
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


def test_empty_features_do_not_create_a_pass_recommendation():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    upstream["schema_bridge"].update(features=None, source="default")
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["items"] == ["single"]
    assert decision["reasons"]["weekly"] == "needs_verified_features"


def test_round_trip_quotes_pass_and_per_leg_singles():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows.append(ROUND_TRIP_PLAN)
    upstream['wharf_context'].update(return_wharf='pier', return_zone='north')
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['return_wharf'] == 'pier'
    assert decision['return_zone'] == 'north'
    assert decision['round_trip']['pass'] == {'id': 'round-trip', 'fare': 'round-trip',
                                              'price': 7, 'zone': 'north'}
    assert decision['round_trip']['singles']['outbound']['id'] == 'single'
    assert decision['round_trip']['singles']['return']['id'] == 'single'


def test_round_trip_pass_requires_a_shared_ticket_group():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows.append(ROUND_TRIP_PLAN)
    rows.append({'id': 'east-single', 'zone': 'east', 'fare': 'single', 'price': 5,
                 'uses': 1, 'max_crowd': 100, 'min_weekly': 0})
    upstream['wharf_context'].update(return_wharf='park', return_zone='east')
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['round_trip']['pass'] is None
    assert decision['round_trip']['singles']['outbound']['price'] == 4
    assert decision['round_trip']['singles']['return'] == {'id': 'east-single', 'fare': 'single',
                                                           'price': 5, 'zone': 'east'}


def test_round_trip_pass_needs_verified_features():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows.append(ROUND_TRIP_PLAN)
    upstream['wharf_context'].update(return_wharf='pier', return_zone='north')
    upstream['schema_bridge'].update(features=None, source='default')
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['round_trip']['pass'] is None
    assert decision['reasons']['round-trip'] == 'needs_verified_features'
    assert decision['round_trip']['singles']['outbound']['id'] == 'single'
    assert decision['round_trip']['singles']['return']['id'] == 'single'
