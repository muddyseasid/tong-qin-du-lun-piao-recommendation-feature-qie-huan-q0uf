from ..semantics import count, outcome


def weekly_quote(plan, visits, measured):
    if plan['uses'] <= 0 or plan['price'] <= 0:
        return None, 'invalid_fare'
    if plan['uses'] > 1:
        if not measured:
            return None, 'needs_verified_features'
        if visits < plan['min_weekly'] or measured['crowd_pct'] > plan['max_crowd']:
            return None, 'pass_incompatible_with_observed_usage'
    bands = (max(1, visits) + plan['uses'] - 1) // plan['uses']
    return round(bands * plan['price'], 2), None


def cheapest_per_trip(plans, visits, measured, reasons):
    best = None
    for plan in plans:
        _, issue = weekly_quote(plan, visits, measured)
        if issue:
            reasons[plan['id']] = issue
            continue
        candidate = {'id': plan['id'], 'fare': plan['fare'], 'price': plan['price'], 'zone': plan['zone']}
        if best is None or (candidate['price'], candidate['id']) < (best['price'], best['id']):
            best = candidate
    return best


def round_trip(rows, zone, return_zone, visits, measured, reasons):
    singles = {}
    for leg, leg_zone in (('outbound', zone), ('return', return_zone)):
        candidates = [plan for plan in rows if leg_zone is not None and plan['zone'] == leg_zone
                      and plan['uses'] == 1]
        singles[leg] = cheapest_per_trip(candidates, visits, measured, reasons)
    shared = zone is not None and zone == return_zone
    passes = [plan for plan in rows if shared and plan['zone'] == zone and plan['uses'] == 2]
    return {'pass': cheapest_per_trip(passes, visits, measured, reasons), 'singles': singles}


def evaluate(rows, request, upstream, at):
    bridge = upstream['schema_bridge']
    context = upstream['wharf_context']
    declared = count(request, 'trips_per_week', lower=0, upper=35)
    signal = bridge['features']
    visits = min(declared, (signal['trips_14d'] + 1) // 2) if signal else declared
    quotes, reasons = {}, dict(bridge['reasons'])
    for plan in rows:
        if plan['zone'] != bridge['zone']:
            continue
        cost, issue = weekly_quote(plan, visits, signal)
        if issue:
            reasons[plan['id']] = issue
        else:
            quotes[plan['id']] = {'fare': plan['fare'], 'cost': cost, 'uses': plan['uses']}
    ordered = sorted(quotes, key=lambda key: (quotes[key]['cost'], quotes[key]['uses'], key))
    result = outcome(ordered, reasons=reasons, quotes=quotes, source=bridge['source'], zone=bridge['zone'])
    if context.get('return_wharf') is not None:
        result['return_wharf'] = context['return_wharf']
        result['return_zone'] = context.get('return_zone')
        result['round_trip'] = round_trip(rows, bridge['zone'], context.get('return_zone'),
                                          visits, signal, reasons)
    return result
