from sts2_mcp.output.observation_presets import observation_preset


def action_result(payload):
    """Project a validated action result after its permission has been handled."""
    if 'error' in payload:
        return payload
    result = observation_preset(payload, 'actions_only')
    result['transition'] = payload['transition']
    for key in ('main_menu', 'compendium', 'statistics'):
        if key in payload:
            result[key] = payload[key]
    from sts2_mcp.output.compendium import collection_summary
    collection_summary(payload, result)
    if (page := payload.get('character_select')) is not None:
        result['character_select'] = {key: page[key] for key in ('status', 'selected_id', 'ascension', 'options')}
    for key in ('purchase_result', 'reward_result', 'card_plays', 'potion_discard'):
        if key in payload:
            result[key] = payload[key]
    notes = {key: value for key, value in payload.get('notes', {}).items()
             if key in {'selection', 'interaction', 'presentation'}}
    if notes:
        result['notes'] = notes
    return result
