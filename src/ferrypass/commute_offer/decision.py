from collections import defaultdict

from ..semantics import outcome


def sales_desks(rows):
    by_fare = defaultdict(list)
    for record in rows:
        by_fare[record['fare']].append(record)
    return {fare: min(entries, key=lambda item: (item['wallet'], item['id']))
            for fare, entries in by_fare.items() if all(item['sale'] for item in entries)}


def evaluate(rows, request, upstream, at):
    recommendations = upstream['fare_likelihood']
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
