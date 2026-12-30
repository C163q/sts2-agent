"""Single tool registry; explicit lazy bindings keep metadata independent of assembly."""
from dataclasses import dataclass
from copy import deepcopy
from importlib import import_module
from sts2_mcp.output.card_detail import INPUTS as CARD_DETAIL_INPUTS, SCHEMA as CARD_DETAIL_SCHEMA

from sts2_mcp.output.ui_presets import UI_SCHEMA
from sts2_mcp.output.observation_presets import OBSERVATION_SCHEMA
from sts2_mcp.output.hand_presets import HAND_SCHEMA
from sts2_mcp.output.selection_presets import SELECTION_SCHEMA
from sts2_mcp.output.relic_presets import RELIC_SCHEMA
from sts2_mcp.output.potion_presets import POTION_SCHEMA as POTION_INSPECTION_SCHEMA
from sts2_mcp.output.combatant_presets import COMBATANT_SCHEMA
from sts2_mcp.output.run_ending_details import OPTION_SCHEMA as RESULT_OPTION_SCHEMA, INSPECTION_SCHEMA as RESULT_INSPECTION_SCHEMA
from sts2_mcp.output.map_details import MAP_SCHEMA, TRAVEL_SCHEMA
from sts2_mcp.output.deck_presets import DECK_SCHEMA
from sts2_mcp.output.pile_presets import PILE_SCHEMA
from sts2_mcp.output.selection_details import CARD_SCHEMA, OPTION_SCHEMA, VIEW_SCHEMA
from sts2_mcp.output.card_play_details import PLAY_SCHEMA, TARGET_SCHEMA
from sts2_mcp.output.card_batch_details import BATCH_SCHEMA
from sts2_mcp.output.potion_action_details import POTION_SCHEMA, USE_SCHEMA
from sts2_mcp.screenshot_tool import SCREENSHOT_SCHEMA
from sts2_mcp.output.reward_details import CLAIM_SCHEMA
from sts2_mcp.output.reward_presets import REWARD_SCHEMA
from sts2_mcp.output.rest_site_details import REST_OPTION_SCHEMA
from sts2_mcp.output.rest_site_presets import REST_SCHEMA
from sts2_mcp.output.treasure_details import LOOT_SCHEMA
from sts2_mcp.output.treasure_presets import TREASURE_SCHEMA
from sts2_mcp.output.shop_details import BUY_SCHEMA
from sts2_mcp.output.shop_presets import SHOP_SCHEMA
from sts2_mcp.output.ancient_details import ANCIENT_OPTION_SCHEMA
from sts2_mcp.output.ancient_presets import ANCIENT_SCHEMA
from sts2_mcp.output.event_details import EVENT_OPTION_SCHEMA
from sts2_mcp.output.event_presets import EVENT_SCHEMA
from sts2_mcp.output.confirmation_details import CONFIRMATION_SCHEMA
from sts2_mcp.output.divination_details import TOOL_SCHEMA, DIVINE_SCHEMA

from sts2_mcp.output.compendium import OPTION_SCHEMA as COMPENDIUM_SCHEMA
from sts2_mcp.output.main_menu import OPTION_SCHEMA as MAIN_MENU_SCHEMA
from sts2_mcp.output.character_select import CHARACTER_SCHEMA, ASCENSION_SCHEMA, OPTION_SCHEMA as CHARACTER_SELECT_OPTION_SCHEMA
from sts2_mcp.output.pause_menu import OPTION_SCHEMA as PAUSE_MENU_OPTION_SCHEMA

NO_ARGUMENTS = {"type": "object", "properties": {}, "additionalProperties": False}
read_only = {'readOnlyHint': True, 'openWorldHint': False}
view = {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False}
action = {'readOnlyHint': False, 'destructiveHint': True, 'idempotentHint': False, 'openWorldHint': False}


def binding(path):
    module, member = path.split(':')
    package = 'sts2_mcp.' if module == 'screenshot_tool' else 'sts2_mcp.output.'
    return getattr(import_module(package + module), member)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    schema: dict
    description: str
    annotations: dict
    category: str
    effect: str
    requires_permission: bool
    returns_transition: bool
    records_events: bool
    operation: str = ''
    reader: str | None = None
    parser: str | None = None
    parser_operation: bool = False
    projector: str | None = None
    native_keys: tuple | None = None
    native_renames: tuple = ()
    reader_argument: str | None = None
    changes_view_with_arguments: bool = False
    permission_with_arguments: bool = False
    refreshes_permission: bool = True
    media: bool = False
    unsubmitted_rejection_unchanged: bool = False
    unchanged_view_rejections: bool = False

    def effect_for(self, native_arguments):
        return 'view' if self.changes_view_with_arguments and native_arguments else self.effect

    @property
    def native_operation(self):
        return self.operation or self.name

    @property
    def presets(self):
        if self.category in {'screenshot', 'sequence'}: return ()
        return ('default', *self.schema['properties'].get('preset', {}).get('enum', ['full']))

    @property
    def input_schema(self):
        result = deepcopy(self.schema)
        if self.presets:
            properties = result['properties']
            previous = properties.get('preset', {})
            properties['preset'] = {
                **previous, 'type': 'string', 'enum': list(self.presets), 'default': 'default'}
            for key in ('oneOf', 'anyOf', 'allOf'):
                for branch in result.get(key, ()):
                    branch_properties = branch.setdefault('properties', {})
                    branch_properties['preset'] = properties['preset'].copy()
                    for name, shape in branch_properties.items():
                        # Shared schema nodes may also be used by the top-level property.
                        shared = properties.get(name, {})
                        if 'description' in shape and shape['description'] == shared.get('description'):
                            branch_properties[name] = {field: value for field, value in shape.items()
                                                       if field != 'description'}
        return result


SPECS = (
    ToolSpec(
        name='inspect_run_result',
        schema=RESULT_INSPECTION_SCHEMA,
        description="Read the current run result, Timeline chapter or unlock details.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='run_ending_details:inspect_result_details',
        projector='run_ending_details:result_preset',
        native_keys=()),
    ToolSpec(
        name='run_result_option',
        schema=RESULT_OPTION_SCHEMA,
        description="Click an enabled button or chapter on the run result or Timeline.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        unsubmitted_rejection_unchanged=True,
        reader='transition_details:end_turn_details',
        parser='run_ending_details:option_arguments',
        parser_operation=False),
    ToolSpec(
        name='travel_to_node',
        schema=TRAVEL_SCHEMA,
        description="Travel to a selectable map node. Leaving forfeits unclaimed rewards and may spend a Winged Boots charge.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        unsubmitted_rejection_unchanged=True,
        reader='transition_details:end_turn_details',
        parser='map_details:travel_arguments',
        parser_operation=False),
    ToolSpec(
        name='main_menu_option',
        schema=MAIN_MENU_SCHEMA,
        description="Continue a solo save or navigate the title menu, Singleplayer, Standard, Timeline and Compendium.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='compendium_option',
        schema=COMPENDIUM_SCHEMA,
        description="Return from the Compendium directory to the title or pause menu.",
        annotations=view,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='select_character',
        schema=CHARACTER_SCHEMA,
        description="Choose an enabled portrait on the solo character screen, including Random.",
        annotations=view,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='adjust_ascension',
        schema=ASCENSION_SCHEMA,
        description="Adjust Ascension by up to `repeat` levels, stopping at zero or the character's unlocked maximum.",
        annotations=view,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='character_select_option',
        schema=CHARACTER_SELECT_OPTION_SCHEMA,
        description="Embark with the selected character or go back. The first-run tutorial prompt may need manual input.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='open_pause_menu',
        schema=NO_ARGUMENTS,
        description="Open the in-run pause menu. Observe to read its options.",
        annotations=view,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        native_keys=(),
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='pause_menu_option',
        schema=PAUSE_MENU_OPTION_SCHEMA,
        description="Resume, open the Compendium or abandon confirmation, or save and quit.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=False,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='respond_to_confirmation',
        schema=CONFIRMATION_SCHEMA,
        description="Confirm abandonment to end the run, or cancel to return to the pause menu or Trial.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='confirmation_details:confirmation_arguments',
        parser_operation=False,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='set_divination_tool',
        schema=TOOL_SCHEMA,
        description="Switch divination tool without spending a reveal.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='observation_details:observation_details',
        parser='divination_details:divination_arguments',
        parser_operation=True,
        projector='observation_presets:actions_only_result',
        unchanged_view_rejections=True),
    ToolSpec(
        name='divine',
        schema=DIVINE_SCHEMA,
        description="Reveal a # cell with the active divination tool, spending one reveal.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='divination_details:divination_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_event',
        schema=EVENT_SCHEMA,
        description="Read event narrative and options or the divination board.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='event_details:inspect_event_details',
        projector='event_presets:inspect_event_preset',
        native_keys=(),
        media=True),
    ToolSpec(
        name='choose_event_option',
        schema=EVENT_OPTION_SCHEMA,
        description="Click an enabled event option. Use proceed once the event is finished.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        unsubmitted_rejection_unchanged=True,
        reader='transition_details:end_turn_details',
        parser='event_details:event_arguments',
        parser_operation=True),
    ToolSpec(
        name='inspect_ancient',
        schema=ANCIENT_SCHEMA,
        description="Read Ancient dialogue, gift effects and hover help.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='ancient_details:inspect_ancient_details',
        parser='ancient_presets:ancient_inspection_arguments',
        projector='ancient_presets:ancient_preset',
        native_keys=()),
    ToolSpec(
        name='choose_ancient_option',
        schema=ANCIENT_OPTION_SCHEMA,
        description="Choose an enabled Ancient gift.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='ancient_details:ancient_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='advance_dialogue',
        schema=NO_ARGUMENTS,
        description="Advance one Ancient or Architect line. Use proceed at the final Proceed button.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='ancient_details:ancient_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='open_shop',
        schema=NO_ARGUMENTS,
        description="Open the merchant's inventory.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='shop_details:shop_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='close_shop',
        schema=NO_ARGUMENTS,
        description="Close the inventory and return to the merchant.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='shop_details:shop_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_shop',
        schema=SHOP_SCHEMA,
        description="Read open shop inventory, prices, effects and purchasing resources.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='shop_details:inspect_shop_details',
        parser='shop_presets:shop_inspection_arguments',
        projector='shop_presets:shop_preset',
        native_keys=()),
    ToolSpec(
        name='buy_item',
        schema=BUY_SCHEMA,
        description="Buy a displayed item. Check purchase_result. Resolve a selection or reward if pending.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='action_details:purchase_details',
        reader_argument='request',
        parser='shop_details:shop_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='get_observation',
        schema=OBSERVATION_SCHEMA,
        description="Read the current screen, visible state and available_actions. Inspect separately for card effects or hover help.",
        annotations=read_only,
        category='observation',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        operation='get_state',
        reader='observation_details:observation_details',
        projector='observation_presets:observation_preset',
        native_keys=()),
    ToolSpec(
        name='inspect_rewards',
        schema=REWARD_SCHEMA,
        description="Read reward rows and hover help. Use inspect_selection after opening a card reward.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='reward_details:inspect_rewards_details',
        parser='reward_presets:reward_inspection_arguments',
        projector='reward_presets:reward_preset',
        native_keys=()),
    ToolSpec(
        name='claim_reward',
        schema=CLAIM_SCHEMA,
        description="Claim one reward. Cards open a selection. A full belt leaves the potion unclaimed; blocked gain can consume it (not_obtained).",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='action_details:claim_reward_details',
        reader_argument='request',
        parser='reward_details:reward_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='proceed',
        schema=NO_ARGUMENTS,
        description="Click the current Skip or Proceed button. Leaving rewards forfeits unclaimed items.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='reward_details:reward_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='loot_treasure',
        schema=LOOT_SCHEMA,
        description="Open a solo chest and take its relic, or take the displayed relic. Set open_only to stop after opening.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='treasure_details:loot_arguments',
        parser_operation=False,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_treasure',
        schema=TREASURE_SCHEMA,
        description="Read the chest state and displayed relic effects.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='treasure_details:inspect_treasure_details',
        projector='treasure_presets:treasure_preset',
        native_keys=()),
    ToolSpec(
        name='inspect_rest_site',
        schema=REST_SCHEMA,
        description="Read rest-site options, including disabled ones, and their effects.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='rest_site_details:inspect_rest_site_details',
        parser='rest_site_presets:rest_inspection_arguments',
        projector='rest_site_presets:rest_site_preset',
        native_keys=()),
    ToolSpec(
        name='choose_rest_option',
        schema=REST_OPTION_SCHEMA,
        description="Choose an enabled rest-site option. Resolve Smith and other card choices with the selection tools.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='rest_site_details:rest_option_arguments',
        parser_operation=False,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_hand',
        schema=HAND_SCHEMA,
        description="Read current hand effects, costs, energy, stars and pile counts. Check targeting with inspect_targets.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='hand_details:hand_details',
        parser='hand_presets:hand_arguments',
        parser_operation=False,
        projector='hand_presets:hand_preset',
        native_keys=()),
    ToolSpec(
        name='inspect_targets',
        schema=TARGET_SCHEMA,
        description="Read a hand card or potion's usability, targeting requirements and legal target candidates.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='card_play_details:target_details',
        parser='card_play_details:card_play_arguments',
        parser_operation=True,
        reader_argument='request'),
    ToolSpec(
        name='play_cards',
        schema=BATCH_SCHEMA,
        description="Queue hand cards in order. Let cost cuts or energy gains resolve before queuing dependent cards. After a choice, check card_plays before resubmitting.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='card_batch_details:play_cards_details',
        reader_argument='request',
        parser='card_batch_details:batch_arguments',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='play_card',
        schema=PLAY_SCHEMA,
        description="Play one hand card. Use inspect_targets to check whether it needs a target.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='card_play_details:card_play_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_ui',
        schema=UI_SCHEMA,
        description="Read hover help for visible top-bar and combat controls, such as energy and pile counters.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='ui_details:ui_details',
        parser='ui_presets:ui_arguments',
        parser_operation=False,
        projector='ui_presets:ui_preset',
        native_keys=()),
    ToolSpec(
        name='inspect_potions',
        schema=POTION_INSPECTION_SCHEMA,
        description="Read potion effects and shared hover help for the current belt.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='potion_details:potion_details',
        reader_argument='request',
        parser='potion_presets:potion_arguments',
        projector='potion_presets:potion_preset',
        native_keys=('level',)),
    ToolSpec(
        name='use_potion',
        schema=USE_SCHEMA,
        description="Use a potion during or outside combat when allowed. Check targeting with inspect_targets.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='potion_action_details:potion_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='discard_potion',
        schema=POTION_SCHEMA,
        description="Discard a potion, including automatic potions. During a choice, discard may queue until it resolves; check potion_discard.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='potion_discard_output:discard_potion_details',
        reader_argument='request',
        parser='potion_action_details:potion_arguments',
        parser_operation=True,
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='inspect_combatants',
        schema=COMBATANT_SCHEMA,
        description="Read combatants, intents, powers, orbs, Sovereign Blades and poison/Doom previews. Hover help is limited during drag, aim or play.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='combatant_details:combatant_details',
        parser='combatant_presets:combatant_arguments',
        parser_operation=False,
        projector='combatant_presets:combatant_preset',
        native_keys=('preset',), native_renames=(('preset', 'level'),)),
    ToolSpec(
        name='inspect_relics',
        schema=RELIC_SCHEMA,
        description="Read visible relics, counters and effects.",
        annotations=read_only,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='relic_details:relic_details',
        reader_argument='request',
        parser='relic_presets:relic_arguments',
        parser_operation=False,
        projector='relic_presets:relic_preset',
        native_keys=('level',)),
    ToolSpec(
        name='inspect_deck',
        schema=DECK_SCHEMA,
        description="Open or reuse the full-deck view. It stays open until closed with close_card_view.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='deck_details:deck_details',
        parser='deck_presets:deck_arguments',
        parser_operation=False,
        projector='deck_presets:deck_preset',
        native_keys=('view_upgrades', 'sort_by', 'descending'),
        unchanged_view_rejections=True),
    ToolSpec(
        name='inspect_pile',
        schema=PILE_SCHEMA,
        description="Open or replace a combat pile view. Cards follow the displayed order. Close with close_card_view.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='pile_details:pile_details',
        parser='pile_presets:pile_arguments',
        parser_operation=False,
        projector='pile_presets:pile_preset',
        native_keys=('pile',),
        reader_argument='pile',
        unchanged_view_rejections=True),
    ToolSpec(
        name='inspect_card_detail',
        schema=CARD_DETAIL_SCHEMA,
        description="Read the open card detail, or pass one control to open, preview an upgrade or turn a page. Close with close_card_view.",
        annotations=view,
        category='inspection',
        effect='read',
        requires_permission=False,
        changes_view_with_arguments=True,
        permission_with_arguments=True,
        returns_transition=False,
        records_events=False,
        reader='card_detail:inspect_card_detail',
        projector='card_detail:detail_summary',
        native_keys=tuple(CARD_DETAIL_INPUTS),
        unchanged_view_rejections=True),
    ToolSpec(
        name='close_card_view',
        schema=NO_ARGUMENTS,
        description="Close the top card detail, deck or combat pile view and return to its source.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='observation_details:observation_details',
        projector='observation_presets:actions_only_result',
        native_keys=(),
        unchanged_view_rejections=True),
    ToolSpec(
        name='inspect_map',
        schema=MAP_SCHEMA,
        description="Open the current-act map and read routes or selectable nodes. Close with close_map or move with travel_to_node.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='map_details:map_details',
        parser='map_details:map_arguments',
        parser_operation=False,
        projector='map_details:map_preset',
        native_keys=(),
        unchanged_view_rejections=True),
    ToolSpec(
        name='close_map',
        schema=NO_ARGUMENTS,
        description="Use the exposed map's enabled Back button.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='view_details:closed_map',
        projector='observation_presets:actions_only_result',
        native_keys=(),
        unchanged_view_rejections=True),
    ToolSpec(
        name='inspect_selection',
        schema=SELECTION_SCHEMA,
        description="Read the exposed card choices, bundles, buttons and previews.",
        annotations=view,
        category='inspection',
        effect='read',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='selection_details:inspect_selection_details',
        parser='selection_presets:selection_inspection_arguments',
        parser_operation=False,
        projector='selection_presets:selection_preset',
        native_keys=('view_upgrades',),
        changes_view_with_arguments=True,
        unchanged_view_rejections=True),
    ToolSpec(
        name='select_card',
        schema=CARD_SCHEMA,
        description="Click a candidate. Multi-select clicks toggle it; a single-choice screen may submit immediately. Confirm via selection_option when offered.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        unsubmitted_rejection_unchanged=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='selection_details:selection_arguments',
        parser_operation=True),
    ToolSpec(
        name='selection_option',
        schema=OPTION_SCHEMA,
        description="Click an enabled selection button to confirm, cancel, skip or choose a bundle.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        unsubmitted_rejection_unchanged=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        parser='selection_details:selection_arguments',
        parser_operation=True),
    ToolSpec(
        name='set_selection_view',
        schema=VIEW_SCHEMA,
        description="Use the selection eye to inspect the battlefield or restore the choice. Resolve the choice before resuming combat.",
        annotations=view,
        category='view',
        effect='view',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        reader='observation_details:observation_details',
        parser='selection_details:selection_arguments',
        parser_operation=True,
        projector='observation_presets:actions_only_result',
        unchanged_view_rejections=True,
        media=True),
    ToolSpec(
        name='end_turn',
        schema=NO_ARGUMENTS,
        description="End the player's turn. A pending choice can stop the transition before the next turn.",
        annotations=action,
        category='action',
        effect='action',
        requires_permission=True,
        returns_transition=True,
        records_events=True,
        reader='transition_details:end_turn_details',
        unsubmitted_rejection_unchanged=True),
    ToolSpec(
        name='run_sequence',
        schema={'type': 'object', 'additionalProperties': False, 'required': ['calls'], 'properties': {
            'calls': {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': {
                'type': 'object', 'additionalProperties': False, 'required': ['name'], 'properties': {
                    'name': {'type': 'string', 'minLength': 1},
                    'arguments': {'type': 'object'}}}}}},
        description="Run other STS2 tools in order (e.g. play_cards then end_turn). Use unprefixed names and known arguments. Stops on errors, choices, incomplete actions or combat end. Check results before resuming.",
        annotations=action,
        category='sequence',
        effect='sequence',
        requires_permission=False,
        returns_transition=False,
        records_events=False),
    ToolSpec(
        name='capture_screenshot',
        schema=SCREENSHOT_SCHEMA,
        description="Save the current viewport as a PNG and return its local path and pixel dimensions.",
        annotations=view,
        category='screenshot',
        effect='file',
        requires_permission=False,
        returns_transition=False,
        records_events=False,
        parser='screenshot_tool:screenshot_arguments',
        parser_operation=False,
        refreshes_permission=False, media=True),
)
TOOLS = {spec.name: spec for spec in SPECS}
NATIVE_TOOLS = {spec.native_operation: spec for spec in SPECS if spec.category != 'sequence'}
