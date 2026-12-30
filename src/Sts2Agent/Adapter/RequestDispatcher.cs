using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Godot;
using MegaCrit.Sts2.Core.Combat;
using MegaCrit.Sts2.Core.Commands;
using MegaCrit.Sts2.Core.Context;
using MegaCrit.Sts2.Core.Entities.Players;
using MegaCrit.Sts2.Core.Entities.Cards;
using MegaCrit.Sts2.Core.GameActions;
using MegaCrit.Sts2.Core.GameActions.Multiplayer;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Models.Characters;
using MegaCrit.Sts2.Core.Models.Cards;
using MegaCrit.Sts2.Core.Models.Encounters;
using MegaCrit.Sts2.Core.Models.Potions;
using MegaCrit.Sts2.Core.Models.Powers;
using MegaCrit.Sts2.Core.Models.Relics;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Combat;
using MegaCrit.Sts2.Core.Nodes.Rooms;
using MegaCrit.Sts2.Core.Nodes.Screens;
using MegaCrit.Sts2.Core.Nodes.Screens.Capstones;
using MegaCrit.Sts2.Core.Nodes.Screens.CardLibrary;
using MegaCrit.Sts2.Core.Nodes.Screens.RunHistoryScreen;
using MegaCrit.Sts2.Core.Rooms;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.Saves;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> ExecuteCore(Request request)
    {
        if (await TestRequestBeforeCapture(request) is { } early) return early;
        var snapshot = Capture();
        string before = snapshot.Json;
        JsonElement beforeState = snapshot.State;
        if (request.Operation is not ("set_test_capture_failure" or "inspect_potions" or "inspect_relics" or "inspect_combatants" or "inspect_card_detail" or "inspect_deck" or "inspect_pile" or "inspect_selection" or "select_card" or "selection_option" or "set_selection_view" or "inspect_targets" or "play_card" or "play_cards" or "use_potion" or "discard_potion" or "claim_reward" or "choose_rest_option" or "loot_treasure" or "buy_item" or "choose_ancient_option" or "choose_event_option" or "set_divination_tool" or "divine" or "respond_to_confirmation" or "travel_to_node" or "run_result_option" or "pause_menu_option"
            or CharacterSelectView.SelectAction or CharacterSelectView.AscensionAction or CharacterSelectView.PageAction or MainMenuView.Action or CompendiumView.Action or CompendiumView.Inspect or CardLibraryView.Inspect or RelicDetailView.Inspect)
            && request.Arguments is { } arguments && arguments.EnumerateObject().Any())
            return request.Operation is "proceed" or "open_shop" or "close_shop" or "advance_dialogue" or "open_pause_menu"
                ? FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request",
                    request.Operation switch
                    {
                        "proceed" => "Proceed takes no arguments.",
                        "open_shop" => "Open_shop takes no arguments.",
                        "advance_dialogue" => "Advance_dialogue takes no arguments.",
                        "open_pause_menu" => "open_pause_menu takes no arguments.",
                        _ => "close_shop takes no arguments."
                    })
                : FileMailbox.Error(request.Id, "invalid_request", "This operation does not accept arguments.");
        if (request.Operation == "get_state")
        {
            string? capture = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_CAPTURE");
            if (testMode && capture != null && DisplayServer.GetName() != "headless")
                TestCapture.Save(capture);
            string? checks = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_CHECKS");
            if (testMode && checks != null)
                ObservationChecks.Run(checks);
            return Success(request, before);
        }
        if (request.Operation == "capture_screenshot")
        {
            if (ViewportCapture.Read() is not { } capture)
                return FileMailbox.Error(request.Id, "screenshot_unavailable", "A rendered game viewport is required.");
            return Success(request, JsonSerializer.Serialize(new
            {
                snapshot_id = beforeState.GetProperty("snapshot_id").GetString(),
                capture.width, capture.height, png_base64 = Convert.ToBase64String(capture.png)
            }));
        }
        if (await TestRequestAfterCapture(request, beforeState) is { } testResponse) return testResponse;
        if (request.Operation == RelicDetailView.Inspect)
            return await InspectRelicDetail(request, beforeState);
        if (RelicDetailView.IsOpen)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "Close the relic detail first.");
        if (request.Operation == "close_card_view" && CardDetailView.IsOpen)
        {
            if (CardDetailView.Current is not { } detail || !CardDetailView.Ready(detail))
                return ResponseBuilder.Error(request.Id, "illegal_action", "The card detail page is covered or still updating.",
                    publicMessage: true, uiUnchanged: true);
            UiChanged();
            detail.Close();
            string after = await SettledObservation();
            if (CardDetailView.IsOpen && GodotObject.IsInstanceValid(detail) && detail.IsProcessingInput())
                return ResponseBuilder.Error(request.Id, "illegal_action", "A card detail opened while returning. Read the current page before continuing.",
                    publicMessage: true);
            return Success(request, after);
        }
        if (request.Operation == "inspect_card_detail" && (CardDetailView.IsOpen || CompendiumView.Current is NCardLibrary or NRunHistory))
            return await InspectCardDetail(request, beforeState);
        if (CardDetailView.IsOpen)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "Close the card detail first.");
        if (request.Operation == "inspect_run_result" && CompendiumView.Current is NRunHistory history)
        {
            if (!RunHistoryView.Readable(history))
                return ResponseBuilder.Error(request.Id, "illegal_action", "No readable run is displayed on this page.",
                    publicMessage: true, uiUnchanged: true);
            return InspectionSuccess(request, beforeState, new
            {
                run_history = RunHistoryView.Read(history, "visible", beforeState.GetProperty(RunHistoryView.View).GetProperty("options"), full: true)
            });
        }
        if (request.Operation == CardLibraryView.Inspect)
            return await InspectCardLibrary(request, beforeState);
        if (request.Operation == CompendiumView.Inspect)
            return InspectCompendium(request, beforeState);
        if (request.Operation == CompendiumView.Action)
            return await CompendiumRequest(request, beforeState);
        if (request.Operation == "inspect_ui" && CompendiumView.Current is { } book
            && CompendiumView.Status(book) == "visible" && CompendiumView.Tips(book) is { Length: > 0 } tips)
            return InspectionSuccess(request, beforeState, new { hover_tips = tips });
        if (CompendiumView.Current != null)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "Return from the Compendium first.");
        if (request.Operation == MainMenuView.Action)
            return await MainMenuRequest(request, beforeState);
        if (request.Operation is CharacterSelectView.SelectAction or CharacterSelectView.AscensionAction or CharacterSelectView.PageAction)
            return await CharacterSelectRequest(request, beforeState);
        if (CharacterSelectView.Current != null)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action",
                "Return from character selection before using this tool.");
        if (request.Operation == "respond_to_confirmation")
            return await ConfirmationRequest(request, beforeState);
        if (request.Operation is "open_pause_menu" or "pause_menu_option")
            return await PauseMenuRequest(request, beforeState);
        if (PauseMenuView.IsOpen)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action",
                "Return from the pause menu before using this tool.");
        if (request.Operation is "inspect_run_result" or "run_result_option") return await RunResultRequest(request, beforeState);
        if (request.Operation == "proceed") return await ProceedRequest(request, beforeState);
        if (request.Operation == "advance_dialogue" && EpilogueInspection.Current != null)
            return await EpilogueRequest(request, beforeState);
        if (request.Operation == "travel_to_node") return await TravelRequest(request, beforeState);
        if (request.Operation is "use_potion" or "discard_potion" || request.Operation == "inspect_targets"
            && request.Arguments is { } targetArguments && targetArguments.TryGetProperty("potion_slot", out _))
            return await PotionRequest(request, beforeState);
        if (request.Operation is "inspect_ancient" or "choose_ancient_option" or "advance_dialogue")
            return await AncientRequest(request, beforeState);
        if (request.Operation is "set_divination_tool" or "divine"
            || request.Operation == "inspect_event" && RewardInspection.Current == null && DivinationInspection.Current != null)
            return await DivinationRequest(request, beforeState);
        if (request.Operation is "inspect_event" or "choose_event_option")
            return await EventRequest(request, beforeState);
        if (request.Operation is "open_shop" or "close_shop" or "inspect_shop" or "buy_item")
            return await ShopRequest(request, beforeState);
        if (request.Operation is "loot_treasure" or "inspect_treasure")
            return await TreasureRequest(request, beforeState);
        if (request.Operation is "inspect_rest_site" or "choose_rest_option")
            return await RestSiteRequest(request, beforeState);
        if (request.Operation is "inspect_rewards" or "claim_reward")
            return await RewardRequest(request, beforeState);
        if (request.Operation is "inspect_targets" or "play_card" or "play_cards")
            return await CardPlayRequest(request, beforeState);
        if (request.Operation is "inspect_selection" or "set_selection_view" or "select_card" or "selection_option")
            return await SelectionRequest(request, beforeState);
        if (request.Operation == "inspect_card_detail") return await InspectCardDetail(request, beforeState);
        if (request.Operation == "inspect_deck")
        {
            DeckOptions options;
            try { options = DeckOptions.Parse(request.Arguments); }
            catch (Exception error) when (error is JsonException or InvalidOperationException)
            {
                return ResponseBuilder.Error(request.Id, "invalid_request", "Invalid deck options: use view_upgrades, sort_by and descending; descending requires sort_by.",
                    publicMessage: true, uiUnchanged: true);
            }
            return await InspectDeck(request, options);
        }
        if (request.Operation == "inspect_pile")
        {
            PileOptions options;
            try { options = PileOptions.Parse(request.Arguments); }
            catch (Exception error) when (error is JsonException or InvalidOperationException)
            {
                return ResponseBuilder.Error(request.Id, "invalid_request", "Invalid combat pile options: specify pile as draw, discard or exhaust.",
                    publicMessage: true, uiUnchanged: true);
            }
            return await InspectPile(request, options);
        }
        if (request.Operation == "inspect_map")
            return await InspectMap(request);
        if (request.Operation == "close_map")
            return await CloseMap(request);
        if (request.Operation == "close_card_view")
        {
            var screen = CardView.Current;
            if (CardView.CloseUnavailableReason(screen) is { } reason)
                return ResponseBuilder.Error(request.Id, "illegal_action", reason, publicMessage: true, uiUnchanged: true);
            UiChanged();
            CardView.Close(screen!);
            return Success(request, await SettledObservation());
        }
        if (request.Operation == "close_deck")
        {
            var screen = DeckView.Current;
            if (screen == null || !DeckView.CanClose(screen))
                return FileMailbox.Error(request.Id, "illegal_action", "The current deck screen cannot be closed.");
            UiChanged();
            DeckView.Close(screen);
            return Success(request, await SettledObservation());
        }
        if (request.Operation == "inspect_relics")
        {
            bool full = true;
            if (request.Arguments is { } options)
            {
                if (options.EnumerateObject().Any(property => property.Name != "level")
                    || options.TryGetProperty("level", out var level)
                        && (level.ValueKind != JsonValueKind.String || level.GetString() is not ("summary" or "full")))
                    return FileMailbox.Error(request.Id, "invalid_request", "Relic level must be full or summary.", publicMessage: true);
                if (options.TryGetProperty("level", out level)) full = level.GetString() != "summary";
            }
            if (RelicInspection.UnavailableReason() is { } reason)
                return FileMailbox.Error(request.Id, "illegal_action", reason, publicMessage: true);
            var holders = RelicInspection.VisibleHolders()!;
            string? checks = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_RELIC_CHECKS");
            if (testMode && checks != null && full)
                RelicInspectionChecks.Run(checks);
            return InspectionSuccess(request, beforeState, RelicInspection.Inspect(holders, full));
        }
        if (request.Operation == "inspect_combatants")
            return CombatantsRequest(request, beforeState);
        if (request.Operation == "inspect_potions")
        {
            bool full = true;
            if (request.Arguments is { } options)
            {
                if (options.EnumerateObject().Any(property => property.Name != "level")
                    || options.TryGetProperty("level", out var level)
                        && (level.ValueKind != JsonValueKind.String || level.GetString() is not ("summary" or "full")))
                    return FileMailbox.Error(request.Id, "invalid_request", "Potion level must be full or summary.", publicMessage: true);
                if (options.TryGetProperty("level", out level)) full = level.GetString() != "summary";
            }
            if (PotionInspection.UnavailableReason() is { } reason)
                return FileMailbox.Error(request.Id, "illegal_action", reason, publicMessage: true);
            var holders = PotionInspection.VisibleHolders()!;
            string? checks = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_POTION_CHECKS");
            if (testMode && checks != null && full)
                PotionInspectionChecks.Run(checks, Observe);
            return InspectionSuccess(request, beforeState, PotionInspection.Read(holders, full));
        }
        if (request.Operation == "inspect_ui")
        {
            if (!UiInspection.CanRead())
                return FileMailbox.Error(request.Id, "illegal_action", "UI details are unavailable in the current screen.", publicMessage: true);
            string? checks = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_UI_CHECKS");
            if (testMode && checks != null)
                UiInspectionChecks.Run(checks);
            return InspectionSuccess(request, beforeState, new { hover_tips = UiInspection.Read() });
        }
        if (request.Operation == "inspect_hand")
        {
            var hand = NCombatRoom.Instance?.Ui.Hand;
            if (hand == null || !CanInspectHand())
                return FileMailbox.Error(request.Id, "illegal_action", "Hand details are unavailable in the current screen.", publicMessage: true);
            string? handChecks = System.Environment.GetEnvironmentVariable("STS2_AGENT_TEST_HAND_CHECKS");
            if (testMode && handChecks != null)
                HandInspectionChecks.Run(handChecks);
            var reader = new HandInspection(observation);
            var resources = CombatResources.Read();
            return InspectionSuccess(request, beforeState, new {
                energy = resources.Energy, max_energy = resources.Maximum, stars = resources.Stars,
                draw_count = resources.DrawCount, discard_count = resources.DiscardCount, exhaust_count = resources.ExhaustCount,
                hand = CombatObservation.HandCards(hand).Select(reader.Card).ToArray() });
        }
        if (request.ExpectedState != beforeState.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Read current state before submitting an action.");
        if (request.Operation == "end_turn") return await EndTurnRequest(request);
        if (!beforeState.GetProperty("available_actions").EnumerateArray()
                .Any(action => action.GetString() == request.Operation))
            return FileMailbox.Error(request.Id, "illegal_action", "Action is not available in this state.");


        return Success(request, await SettledObservation());
    }

}
