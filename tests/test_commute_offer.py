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
