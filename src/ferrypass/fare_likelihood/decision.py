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


def evaluate(rows, request, upstream, at):
    bridge = upstream['schema_bridge']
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
    return outcome(ordered, reasons=reasons, quotes=quotes, source=bridge['source'], zone=bridge['zone'])
