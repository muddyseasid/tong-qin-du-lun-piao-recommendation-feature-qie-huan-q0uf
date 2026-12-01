from copy import deepcopy

from ferrypass.commute_offer.service import inspect, materialize, run
from ferrypass.runtime import instant


ROWS = [{'id': 'weekly-sell',
  'fare': 'week-pass',
  'wallet': 'gate-counter',
  'sale': True,
  'message': '于码头闸机领取票卡'},
 {'id': 'single-sell', 'fare': 'single', 'wallet': 'online', 'sale': True, 'message': '使用当次电子通行码'}]
UPSTREAM = {'fare_likelihood': {'items': ['weekly', 'single'],
                     'reasons': {'v2-future': 'future_or_untrusted_observation'},
                     'quotes': {'single': {'fare': 'single', 'cost': 28, 'uses': 1},
                                'weekly': {'fare': 'week-pass', 'cost': 23, 'uses': 10}},
                     'source': 'v2',
                     'zone': 'north'}}
QUERY = {'wharf': 'quay', 'rider': 'p42', 'walk_minutes': 8, 'trips_per_week': 7, 'at': '2026-12-01T08:00:00Z'}
AT = instant(QUERY['at'])
EXPECTED = {'items': ['weekly'], 'source': 'v2'}


def test_current_commute_offer_decision_matches_reference():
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
    accepted, rejected = materialize([], [dict(ROWS[0], fare=None), *ROWS[1:]], allow_remove=False)
    assert {row['id'] for row in accepted} == {row['id'] for row in ROWS[1:]}
    assert len(rejected) == 1
    assert rejected[0]['row'] == 1
    assert rejected[0]['reason'].startswith('fare:')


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


def test_sales_pause_falls_through_to_next_valid_fare():
    rows, request, upstream = deepcopy((ROWS, QUERY, UPSTREAM))
    rows[0]["sale"] = False
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision["items"] == ["single"]
    assert decision["reasons"]["weekly"] == "fare_not_on_sale"


ROUND_TRIP_ROWS = [
    {'id': 'round-trip-quay', 'fare': 'round-trip', 'wallet': 'gate-counter', 'wharf': 'quay',
     'sale': True, 'message': '于出发码头闸机领取往返票卡'},
    {'id': 'round-trip-pier', 'fare': 'round-trip', 'wallet': 'gate-counter', 'wharf': 'pier',
     'sale': True, 'message': '于返程码头闸机领取往返票卡'},
    {'id': 'single-sell', 'fare': 'single', 'wallet': 'online', 'sale': True,
     'message': '使用当次电子通行码'}]
ROUND_TRIP_QUERY = dict(QUERY, return_wharf='pier')
ROUND_TRIP_UPSTREAM = {'fare_likelihood': {
    'items': ['round-trip', 'single'],
    'reasons': {},
    'quotes': {},
    'source': 'v2',
    'zone': 'north',
    'return_wharf': 'pier',
    'return_zone': 'north',
    'round_trip': {
        'pass': {'id': 'round-trip', 'fare': 'round-trip', 'price': 7, 'zone': 'north'},
        'singles': {'outbound': {'id': 'single', 'fare': 'single', 'price': 4, 'zone': 'north'},
                    'return': {'id': 'single', 'fare': 'single', 'price': 4, 'zone': 'north'}}}}}


def test_round_trip_pass_covers_both_legs_in_one_purchase():
    rows, request, upstream = deepcopy((ROUND_TRIP_ROWS, ROUND_TRIP_QUERY, ROUND_TRIP_UPSTREAM))
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['plan'] == 'round_trip_pass'
    assert decision['items'] == ['round-trip']
    assert decision['total'] == 7
    assert decision['desk'] == 'gate-counter'
    assert [leg['leg'] for leg in decision['legs']] == ['outbound', 'return']
    assert [leg['wharf'] for leg in decision['legs']] == ['quay', 'pier']


def test_missing_return_window_falls_back_to_two_singles():
    rows, request, upstream = deepcopy((ROUND_TRIP_ROWS, ROUND_TRIP_QUERY, ROUND_TRIP_UPSTREAM))
    rows[1]['sale'] = False
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['plan'] == 'two_singles'
    assert decision['items'] == ['single', 'single']
    assert decision['total'] == 8
    assert decision['reasons']['round-trip'] == 'return_window_unavailable'
    assert [leg['price'] for leg in decision['legs']] == [4, 4]
    assert [leg['desk'] for leg in decision['legs']] == ['online', 'online']
    assert [leg['wharf'] for leg in decision['legs']] == ['quay', 'pier']


def test_unsellable_leg_never_returns_a_half_plan():
    rows, request, upstream = deepcopy((ROUND_TRIP_ROWS, ROUND_TRIP_QUERY, ROUND_TRIP_UPSTREAM))
    rows[1]['sale'] = False
    rows[2]['sale'] = False
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['plan'] == 'unavailable'
    assert decision['items'] == []
    assert 'legs' not in decision
    assert decision['reasons']['outbound_leg'] == 'fare_not_on_sale'
    assert decision['reasons']['return_leg'] == 'fare_not_on_sale'


def test_round_trip_segments_are_priced_per_zone():
    rows, request, upstream = deepcopy((ROUND_TRIP_ROWS, ROUND_TRIP_QUERY, ROUND_TRIP_UPSTREAM))
    request['return_wharf'] = 'park'
    upstream['fare_likelihood'].update(return_wharf='park', return_zone='east')
    upstream['fare_likelihood']['round_trip'] = {
        'pass': None,
        'singles': {'outbound': {'id': 'single', 'fare': 'single', 'price': 4, 'zone': 'north'},
                    'return': {'id': 'east-single', 'fare': 'single', 'price': 5, 'zone': 'east'}}}
    decision = inspect(rows, request, upstream, AT)['decision']
    assert decision['plan'] == 'two_singles'
    assert decision['items'] == ['single', 'east-single']
    assert decision['total'] == 9
    assert [(leg['zone'], leg['price']) for leg in decision['legs']] == [('north', 4), ('east', 5)]
