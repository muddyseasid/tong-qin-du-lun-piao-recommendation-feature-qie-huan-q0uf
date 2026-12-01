from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def gate_watermarks_distribution(records):
    snapshot = {}
    rider_samples = (item['rider'] for item in records)
    snapshot['rider'] = categories(rider_samples)
    wharf_samples = (item['wharf'] for item in records)
    snapshot['wharf'] = categories(wharf_samples)
    version_samples = (item['version'] for item in records)
    snapshot['version'] = categories(version_samples)
    seen_samples = (item['seen'] for item in records)
    snapshot['seen'] = magnitudes(seen_samples)
    trust_samples = (item['trust'] for item in records)
    snapshot['trust'] = toggles(trust_samples)
    crowd_samples = (item['crowd'] for item in records)
    snapshot['crowd'] = magnitudes(crowd_samples)
    trips_samples = (item['trips'] for item in records)
    snapshot['trips'] = magnitudes(trips_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=gate_watermarks_distribution)
    impact["prior_warnings"] = gate_watermarks_warnings(previous)
    impact["current_warnings"] = gate_watermarks_warnings(proposed)
    return impact


def gate_watermarks_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['trips'] < 0:
            signals.append('negative_crossing_count')
        if entry['crowd'] < 0:
            signals.append('negative_crowd_measurement')
        if 'ends' in entry and entry['seen'] >= entry['ends']:
            signals.append('window_not_after_observation')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def gate_watermarks_filters(record, query):
    if 'rider' in query and record.get('rider') != query['rider']:
        return False
    if 'wharf' in query and record.get('wharf') != query['wharf']:
        return False
    if 'version' in query and record.get('version') != query['version']:
        return False
    if 'seen_minimum' in query:
        threshold = query['seen_minimum']
        if 'seen' not in record or record['seen'] < threshold:
            return False
    if 'seen_maximum' in query:
        threshold = query['seen_maximum']
        if 'seen' not in record or record['seen'] > threshold:
            return False
    if 'trust' in query and record.get('trust') != query['trust']:
        return False
    if 'crowd_minimum' in query:
        threshold = query['crowd_minimum']
        if 'crowd' not in record or record['crowd'] < threshold:
            return False
    if 'crowd_maximum' in query:
        threshold = query['crowd_maximum']
        if 'crowd' not in record or record['crowd'] > threshold:
            return False
    if 'trips_minimum' in query:
        threshold = query['trips_minimum']
        if 'trips' not in record or record['trips'] < threshold:
            return False
    if 'trips_maximum' in query:
        threshold = query['trips_maximum']
        if 'trips' not in record or record['trips'] > threshold:
            return False
    return True


def normalize_gate_watermarks_filters(options):
    filters = {}
    if 'rider' in options:
        filters['rider'] = Field('rider', 'text', True).parse(options['rider'])
    if 'wharf' in options:
        filters['wharf'] = Field('wharf', 'text', True).parse(options['wharf'])
    if 'version' in options:
        filters['version'] = Field('version', 'text', True).parse(options['version'])
    if 'seen_minimum' in options:
        filters['seen_minimum'] = Field('seen_minimum', 'instant', True).parse(options['seen_minimum'])
    if 'seen_maximum' in options:
        filters['seen_maximum'] = Field('seen_maximum', 'instant', True).parse(options['seen_maximum'])
    if 'seen_minimum' in filters and 'seen_maximum' in filters:
        if filters['seen_minimum'] > filters['seen_maximum']:
            raise ValueError('seen:invalid_range')
    if 'trust' in options:
        filters['trust'] = Field('trust', 'flag', True).parse(options['trust'])
    if 'crowd_minimum' in options:
        filters['crowd_minimum'] = Field('crowd_minimum', 'decimal', True).parse(options['crowd_minimum'])
    if 'crowd_maximum' in options:
        filters['crowd_maximum'] = Field('crowd_maximum', 'decimal', True).parse(options['crowd_maximum'])
    if 'crowd_minimum' in filters and 'crowd_maximum' in filters:
        if filters['crowd_minimum'] > filters['crowd_maximum']:
            raise ValueError('crowd:invalid_range')
    if 'trips_minimum' in options:
        filters['trips_minimum'] = Field('trips_minimum', 'integer', True).parse(options['trips_minimum'])
    if 'trips_maximum' in options:
        filters['trips_maximum'] = Field('trips_maximum', 'integer', True).parse(options['trips_maximum'])
    if 'trips_minimum' in filters and 'trips_maximum' in filters:
        if filters['trips_minimum'] > filters['trips_maximum']:
            raise ValueError('trips:invalid_range')
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'rider',
        'wharf',
        'version',
        'seen_minimum',
        'seen_maximum',
        'trust',
        'crowd_minimum',
        'crowd_maximum',
        'trips_minimum',
        'trips_maximum',
    })
    query = normalize_gate_watermarks_filters(options)
    matching = [record for record in rows if live(record, at) and gate_watermarks_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
