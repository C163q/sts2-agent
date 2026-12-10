from sts2_mcp.output.filtering import optional_filter, linked_help, filter_indices
from sts2_mcp.output.contracts.ui import RELIC
"""Project validated relic details while keeping original and result indices distinct."""

RELIC_SCHEMA = {
    'type': 'object',
    'properties': {
        'preset': {'type': 'string', 'enum': ['full', 'summary'], 'default': 'full',
                   'description': 'summary keeps icon state and counters, omitting hover text.'},
        'relic_indices': {'type': ['array', 'null'], 'items': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
                          'description': 'Zero-based positions in unfiltered inspect_relics, not top_bar. Results map back via relic_indices.'},
    },
    'additionalProperties': False,
}


def relic_arguments(arguments):
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict) or set(arguments) - {'preset', 'relic_indices'}:
        raise ValueError('Invalid relic inspection arguments.')
    preset = arguments.get('preset', 'full')
    if not isinstance(preset, str) or preset not in ('full', 'summary'):
        raise ValueError('Invalid relic inspection preset.')
    indices = arguments.get('relic_indices')
    indices = optional_filter(indices, 'relic_indices', integers=True)
    result = {'preset': preset, 'relic_indices': None if indices is None else list(dict.fromkeys(indices))}
    if preset == 'summary': result['level'] = 'summary'
    return result


def relic_preset(payload, preset, relic_indices):
    if 'error' in payload or preset == 'full' and relic_indices is None:
        return payload
    retained, missing = filter_indices(payload['relics'], relic_indices)
    result = {**payload, 'relics': [payload['relics'][index] for index in retained]}
    if relic_indices is not None:
        result['relic_indices'] = retained
    if preset == 'summary':
        result['relics'] = [{key: value for key, value in relic.items() if key in RELIC}
                            for relic in result['relics']]
        result.pop('hover_tips', None)
    elif relic_indices is not None:
        result['hover_tips'] = linked_help(payload['hover_tips'], 'relic_indices', set(retained).__contains__)
    notes = dict(result.get('notes', {}))
    unavailable = notes.pop('hover_tips_unavailable', None)
    if preset == 'full' and unavailable:
        selected = {f'relics.{index}' for index in retained}
        sources = [source for source in unavailable['sources'] if source in selected]
        if sources: notes['hover_tips_unavailable'] = {**unavailable, 'sources': sources}
    if notes: result['notes'] = notes
    else: result.pop('notes', None)
    if missing:
        result['errors'] = [{'code': 'relic_indices_out_of_range', 'relic_indices': missing}]
    return result
