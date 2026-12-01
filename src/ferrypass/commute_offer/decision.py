from collections import defaultdict

from ..semantics import outcome


def sales_desks(rows):
    by_fare = defaultdict(list)
    for record in rows:
        by_fare[record['fare']].append(record)
    return {fare: min(entries, key=lambda item: (item['wallet'], item['id']))
            for fare, entries in by_fare.items() if all(item['sale'] for item in entries)}


def windows(rows, fare, wharf):
    entries = [row for row in rows if row['fare'] == fare and row.get('wharf') in (None, wharf)]
    if entries and all(row['sale'] for row in entries):
        return min(entries, key=lambda row: (row['wallet'], row['id']))
    return None


def leg_purchase(rows, leg, wharf, single, reasons):
    if single is None:
        reasons[f'{leg}_leg'] = 'fare_not_quotable'
        return None
    window = windows(rows, single['fare'], wharf)
    if window is None:
        reasons[f'{leg}_leg'] = 'fare_not_on_sale'
        return None
    return {'leg': leg, 'wharf': wharf, 'zone': single['zone'], 'fare': single['fare'],
            'price': single['price'], 'desk': window['wallet'], 'instruction': window['message']}


def round_trip_outcome(rows, request, recommendations):
    reasons = dict(recommendations['reasons'])
    source = recommendations['source']
    wharf = request['wharf']
    return_wharf = recommendations['return_wharf']
    zone = recommendations.get('zone')
    options = recommendations['round_trip']
    pass_plan = options['pass']
    if pass_plan is not None:
        outbound_window = windows(rows, pass_plan['fare'], wharf)
        return_window = windows(rows, pass_plan['fare'], return_wharf)
        if outbound_window is not None and return_window is not None:
            legs = [{'leg': 'outbound', 'wharf': wharf, 'zone': zone, 'fare': pass_plan['fare']},
                    {'leg': 'return', 'wharf': return_wharf, 'zone': zone, 'fare': pass_plan['fare']}]
            return outcome([pass_plan['id']], reasons=reasons, source=source,
                           plan='round_trip_pass', fare=pass_plan['fare'], zone=zone,
                           total=pass_plan['price'], desk=outbound_window['wallet'],
                           instruction=outbound_window['message'], legs=legs)
        missing = 'outbound' if outbound_window is None else 'return'
        reasons[pass_plan['id']] = f'{missing}_window_unavailable'
    legs = [leg_purchase(rows, 'outbound', wharf, options['singles']['outbound'], reasons),
            leg_purchase(rows, 'return', return_wharf, options['singles']['return'], reasons)]
    if any(leg is None for leg in legs):
        return outcome(reasons=reasons, source=source, plan='unavailable', desk='ticket_office')
    total = round(sum(leg['price'] for leg in legs), 2)
    items = [options['singles']['outbound']['id'], options['singles']['return']['id']]
    return outcome(items, reasons=reasons, source=source, plan='two_singles', total=total, legs=legs)


def evaluate(rows, request, upstream, at):
    recommendations = upstream['fare_likelihood']
    if recommendations.get('return_wharf') is not None:
        return round_trip_outcome(rows, request, recommendations)
    vendors = sales_desks(rows)
    reasons = dict(recommendations['reasons'])
    for key in recommendations['items']:
        quote = recommendations['quotes'][key]
        desk = vendors.get(quote['fare'])
        if not desk:
            reasons[key] = 'fare_not_on_sale'
            continue
        return outcome([key], reasons=reasons, source=recommendations['source'], desk=desk['wallet'],
                       instruction=desk['message'], quote=quote)
    return outcome(reasons=reasons, source=recommendations['source'], desk='ticket_office')
