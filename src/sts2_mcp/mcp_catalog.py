from mcp.types import Tool, ToolAnnotations
from sts2_mcp.tool_registry import SPECS, NO_ARGUMENTS


SERVER_INSTRUCTIONS = (
    "Play Slay the Spire 2 using the visible game state. Start with get_observation. "
    "Call tools sequentially or use run_sequence for planned steps. Use available_actions, enabled options and IDs from the current screen. "
    "Wait and reobserve on not_ready pages. Close covering views to act underneath. "
    "Action receipts give context and transition.events. Observe or inspect for current values as needed. "
    "Enemy intents preview upcoming actions. A complete transition can stop for input; handle the offered choice. "
    "Follow error.recovery. After stale state, an incomplete transition or an unknown outcome, read the current screen before acting again. "
    "default omits ordinary null fields and some false flags. full keeps them. "
    "List filters use omitted/null for all and [] for none. Results keep native order and report missing matches in errors. "
    "Orb arrays run left to right. Orb slot_index counts from the right, starting at 0."
)


def tool_definitions(*, screenshots_enabled=False):
    return [Tool(name=spec.name, description=spec.description, inputSchema=spec.input_schema,
                 annotations=ToolAnnotations(**spec.annotations)) for spec in SPECS
            if screenshots_enabled or spec.category != 'screenshot']
