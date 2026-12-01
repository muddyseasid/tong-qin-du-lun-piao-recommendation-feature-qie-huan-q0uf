from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def commute_offer_distribution(records):
    snapshot = {}
    fare_samples = (item['fare'] for item in records)
    snapshot['fare'] = categories(fare_samples)
    wallet_samples = (item['wallet'] for item in records)
    snapshot['wallet'] = categories(wallet_samples)
    sale_samples = (item['sale'] for item in records)
    snapshot['sale'] = toggles(sale_samples)
    message_samples = (item['message'] for item in records)
    snapshot['message'] = categories(message_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=commute_offer_distribution)
    impact["prior_warnings"] = commute_offer_warnings(previous)
    impact["current_warnings"] = commute_offer_warnings(proposed)
    return impact


def commute_offer_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['sale'] and entry['wallet'] == 'ticket_office':
            signals.append('manual_office_as_vending_provider')
        if len(entry['message']) < 4:
            signals.append('handoff_instructions_too_short')
        if any(character.isspace() for character in entry['wallet']):
            signals.append('unsupported_channel_tokens')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def commute_offer_filters(record, query):
    if 'fare' in query and record.get('fare') != query['fare']:
        return False
    if 'wallet' in query and record.get('wallet') != query['wallet']:
        return False
    if 'sale' in query and record.get('sale') != query['sale']:
        return False
    if 'message' in query and record.get('message') != query['message']:
        return False
    if 'wharf' in query and record.get('wharf') != query['wharf']:
        return False
    return True


def normalize_commute_offer_filters(options):
    filters = {}
    if 'fare' in options:
        filters['fare'] = Field('fare', 'text', True).parse(options['fare'])
    if 'wallet' in options:
        filters['wallet'] = Field('wallet', 'text', True).parse(options['wallet'])
    if 'sale' in options:
        filters['sale'] = Field('sale', 'flag', True).parse(options['sale'])
    if 'message' in options:
        filters['message'] = Field('message', 'text', True).parse(options['message'])
    if 'wharf' in options:
        filters['wharf'] = Field('wharf', 'text', True).parse(options['wharf'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'fare',
        'wallet',
        'sale',
        'message',
        'wharf',
    })
    query = normalize_commute_offer_filters(options)
    matching = [record for record in rows if live(record, at) and commute_offer_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
