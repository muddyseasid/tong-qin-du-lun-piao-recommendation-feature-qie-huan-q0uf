from collections import defaultdict

from ..semantics import outcome


def translate(entries, decoder):
    if not decoder['enabled'] or decoder['percent_scale'] <= 0 or decoder['trip_multiplier'] <= 0:
        return None
    newest = entries[0]['seen']
    values = {(row['crowd'], row['trips']) for row in entries if row['seen'] == newest}
    if len(values) != 1:
        return None
    crowd, trips = values.pop()
    crowd *= decoder['percent_scale']
    trips *= decoder['trip_multiplier']
    if not 0 <= crowd <= 100 or not 0 <= trips <= 70:
        return None
    return {'crowd_pct': crowd, 'trips_14d': trips}


def evaluate(rows, request, upstream, at):
    source = upstream['gate_watermarks']
    converters = defaultdict(list)
    for rule in rows:
        converters[rule['version']].append(rule)
    reasons = dict(source['reasons'])
    for version in source['versions']:
        entries = source['available'].get(version)
        if entries and len(converters[version]) == 1:
            features = translate(entries, converters[version][0])
            if features is not None:
                return outcome([entries[0]['id']], reasons=reasons, source=version,
                               features=features, zone=source['zone'])
        reasons[version] = 'schema_or_observation_unusable'
    return outcome(reasons=reasons, source='default', features=None, zone=source['zone'])
