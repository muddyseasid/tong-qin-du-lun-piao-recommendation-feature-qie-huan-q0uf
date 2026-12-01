from ..semantics import outcome

EXPECTED_FIELDS = {'crowd_pct', 'trips_14d'}


def compatible(contract, zone):
    return (contract['zone'] == zone and 0 < contract['ttl_minutes'] <= contract['old_ttl'] <= 1440
            and contract['current'] != contract['fallback'] and set(contract['support']) == EXPECTED_FIELDS)


def evaluate(rows, request, upstream, at):
    context = upstream['wharf_context']
    options = [item for item in rows if compatible(item, context['zone'])]
    reasons = dict(context['reasons'])
    if len(options) != 1:
        reasons['contract'] = 'contract_unavailable'
        return outcome(reasons=reasons, rider=context['rider'], wharf=context['wharf'], versions=[], ttl={})
    contract = options[0]
    versions = [contract['current'], contract['fallback']]
    ttl = dict(zip(versions, [contract['ttl_minutes'], contract['old_ttl']]))
    return outcome([contract['id']], reasons=reasons, rider=context['rider'], wharf=context['wharf'],
                   versions=versions, ttl=ttl, zone=context['zone'])
