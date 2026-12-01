from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def feature_contract_distribution(records):
    snapshot = {}
    zone_samples = (item['zone'] for item in records)
    snapshot['zone'] = categories(zone_samples)
    current_samples = (item['current'] for item in records)
    snapshot['current'] = categories(current_samples)
    fallback_samples = (item['fallback'] for item in records)
    snapshot['fallback'] = categories(fallback_samples)
    ttl_minutes_samples = (item['ttl_minutes'] for item in records)
    snapshot['ttl_minutes'] = magnitudes(ttl_minutes_samples)
    old_ttl_samples = (item['old_ttl'] for item in records)
    snapshot['old_ttl'] = magnitudes(old_ttl_samples)
    support_samples = (item['support'] for item in records)
    snapshot['support'] = categories(term for terms in support_samples for term in terms)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=feature_contract_distribution)
    impact["prior_warnings"] = feature_contract_warnings(previous)
    impact["current_warnings"] = feature_contract_warnings(proposed)
    return impact


def feature_contract_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['current'] == entry['fallback']:
            signals.append('fallback_and_current_same_schema')
        if not 0 < entry['ttl_minutes'] <= entry['old_ttl'] <= 1440:
            signals.append('main_and_legacy_ttl_reverse')
        if set(entry['support']) != {'crowd_pct','trips_14d'}:
            signals.append('required_pass_features_missing')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def feature_contract_filters(record, query):
    if 'zone' in query and record.get('zone') != query['zone']:
        return False
    if 'current' in query and record.get('current') != query['current']:
        return False
    if 'fallback' in query and record.get('fallback') != query['fallback']:
        return False
    if 'ttl_minutes_minimum' in query:
        threshold = query['ttl_minutes_minimum']
        if 'ttl_minutes' not in record or record['ttl_minutes'] < threshold:
            return False
    if 'ttl_minutes_maximum' in query:
        threshold = query['ttl_minutes_maximum']
        if 'ttl_minutes' not in record or record['ttl_minutes'] > threshold:
            return False
    if 'old_ttl_minimum' in query:
        threshold = query['old_ttl_minimum']
        if 'old_ttl' not in record or record['old_ttl'] < threshold:
            return False
    if 'old_ttl_maximum' in query:
        threshold = query['old_ttl_maximum']
        if 'old_ttl' not in record or record['old_ttl'] > threshold:
            return False
    if 'support_has' in query and query['support_has'] not in record.get('support', ()):
        return False
    return True


def normalize_feature_contract_filters(options):
    filters = {}
    if 'zone' in options:
        filters['zone'] = Field('zone', 'text', True).parse(options['zone'])
    if 'current' in options:
        filters['current'] = Field('current', 'text', True).parse(options['current'])
    if 'fallback' in options:
        filters['fallback'] = Field('fallback', 'text', True).parse(options['fallback'])
    if 'ttl_minutes_minimum' in options:
        filters['ttl_minutes_minimum'] = Field('ttl_minutes_minimum', 'integer', True).parse(options['ttl_minutes_minimum'])
    if 'ttl_minutes_maximum' in options:
        filters['ttl_minutes_maximum'] = Field('ttl_minutes_maximum', 'integer', True).parse(options['ttl_minutes_maximum'])
    if 'ttl_minutes_minimum' in filters and 'ttl_minutes_maximum' in filters:
        if filters['ttl_minutes_minimum'] > filters['ttl_minutes_maximum']:
            raise ValueError('ttl_minutes:invalid_range')
    if 'old_ttl_minimum' in options:
        filters['old_ttl_minimum'] = Field('old_ttl_minimum', 'integer', True).parse(options['old_ttl_minimum'])
    if 'old_ttl_maximum' in options:
        filters['old_ttl_maximum'] = Field('old_ttl_maximum', 'integer', True).parse(options['old_ttl_maximum'])
    if 'old_ttl_minimum' in filters and 'old_ttl_maximum' in filters:
        if filters['old_ttl_minimum'] > filters['old_ttl_maximum']:
            raise ValueError('old_ttl:invalid_range')
    if 'support_has' in options:
        filters['support_has'] = Field('support_has', 'text', True).parse(options['support_has'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'zone',
        'current',
        'fallback',
        'ttl_minutes_minimum',
        'ttl_minutes_maximum',
        'old_ttl_minimum',
        'old_ttl_maximum',
        'support_has',
    })
    query = normalize_feature_contract_filters(options)
    matching = [record for record in rows if live(record, at) and feature_contract_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
