from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def wharf_context_distribution(records):
    snapshot = {}
    wharf_samples = (item['wharf'] for item in records)
    snapshot['wharf'] = categories(wharf_samples)
    zone_samples = (item['zone'] for item in records)
    snapshot['zone'] = categories(zone_samples)
    minutes_samples = (item['minutes'] for item in records)
    snapshot['minutes'] = magnitudes(minutes_samples)
    available_samples = (item['available'] for item in records)
    snapshot['available'] = toggles(available_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=wharf_context_distribution)
    impact["prior_warnings"] = wharf_context_warnings(previous)
    impact["current_warnings"] = wharf_context_warnings(proposed)
    return impact


def wharf_context_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['minutes'] < 0:
            signals.append('negative_link_duration')
        if entry['minutes'] > 180:
            signals.append('wharf_requires_long_walk')
        if entry['zone'] == '*':
            signals.append('wharf_zone_unknown')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def wharf_context_filters(record, query):
    if 'wharf' in query and record.get('wharf') != query['wharf']:
        return False
    if 'zone' in query and record.get('zone') != query['zone']:
        return False
    if 'minutes_minimum' in query:
        threshold = query['minutes_minimum']
        if 'minutes' not in record or record['minutes'] < threshold:
            return False
    if 'minutes_maximum' in query:
        threshold = query['minutes_maximum']
        if 'minutes' not in record or record['minutes'] > threshold:
            return False
    if 'available' in query and record.get('available') != query['available']:
        return False
    return True


def normalize_wharf_context_filters(options):
    filters = {}
    if 'wharf' in options:
        filters['wharf'] = Field('wharf', 'text', True).parse(options['wharf'])
    if 'zone' in options:
        filters['zone'] = Field('zone', 'text', True).parse(options['zone'])
    if 'minutes_minimum' in options:
        filters['minutes_minimum'] = Field('minutes_minimum', 'integer', True).parse(options['minutes_minimum'])
    if 'minutes_maximum' in options:
        filters['minutes_maximum'] = Field('minutes_maximum', 'integer', True).parse(options['minutes_maximum'])
    if 'minutes_minimum' in filters and 'minutes_maximum' in filters:
        if filters['minutes_minimum'] > filters['minutes_maximum']:
            raise ValueError('minutes:invalid_range')
    if 'available' in options:
        filters['available'] = Field('available', 'flag', True).parse(options['available'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'wharf',
        'zone',
        'minutes_minimum',
        'minutes_maximum',
        'available',
    })
    query = normalize_wharf_context_filters(options)
    matching = [record for record in rows if live(record, at) and wharf_context_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
