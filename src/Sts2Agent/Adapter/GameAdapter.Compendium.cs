using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.Bestiary;
using MegaCrit.Sts2.Core.Nodes.Screens.PotionLab;
using MegaCrit.Sts2.Core.Nodes.Screens.RelicCollection;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private string InspectCompendium(Request request, JsonElement before)
    {
        bool full = true;
        if (request.Arguments is { } args && args.EnumerateObject().Any())
        {
            if (args.EnumerateObject().Count() != 1 || !args.TryGetProperty("level", out var level)
                || level.ValueKind != JsonValueKind.String || level.GetString() is not ("summary" or "full"))
                return FileMailbox.Error(request.Id, "invalid_request", "Expected full or summary.");
            full = level.GetString() == "full";
        }
        if (CompendiumView.Current is { } page && CompendiumView.Status(page) == "visible")
        {
            if (page is NBestiary)
                return InspectionSuccess(request, before, new { entries = before.GetProperty(BestiaryView.View).GetProperty("entries") });
            if (page is NPotionLab lab) return InspectionSuccess(request, before, PotionLabInspection.Inspect(lab, full));
            if (page is NRelicCollection collection)
                return InspectionSuccess(request, before, RelicCollectionInspection.Inspect(collection, full));
        }
        return FileMailbox.Error(request.Id, "illegal_action", "Open a supported Compendium section first.", publicMessage: true);
    }

    private async Task<string> CompendiumRequest(Request request, JsonElement before)
    {
        var args = request.Arguments?.EnumerateObject().ToArray() ?? [];
        string? id = null, character = null;
        int? entry = null;
        if (args.Length == 1)
        {
            var value = args[0].Value;
            if (args[0].Name == "entry_id" && value.ValueKind == JsonValueKind.Number
                && value.TryGetInt32(out int index) && index >= 0) entry = index;
            else if (args[0].Name == "character_id" && value.ValueKind == JsonValueKind.String) character = value.GetString();
            else if (args[0].Name == "option_id" && value.ValueKind == JsonValueKind.String) id = value.GetString();
        }
        if (entry == null && string.IsNullOrEmpty(character) && id is not ("back" or PotionLabInspection.View
            or RelicCollectionInspection.View or BestiaryView.View or BestiaryView.ShowActions or BestiaryView.ShowStats))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "Supply one Compendium option, entry or character.");
        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Observe the current Compendium page before choosing an option.");
        NButton? Target() => CompendiumView.Current switch
        {
            { } current when id != null => CompendiumView.InteractiveButton(current, id),
            NBestiary book when CompendiumView.Status(book) == "visible" => BestiaryView.Target(book, entry, character),
            _ => null
        };
        if (CompendiumView.Current is not { } page || Target() is not { } button)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "That Compendium control is unavailable.");
        if (entry != null && (!await ScrollableButton.Reveal(button, ObservationFrame)
            || !ReferenceEquals(page, CompendiumView.Current) || !ReferenceEquals(Target(), button)
            || Capture().Token != request.ExpectedState))
            return FileMailbox.Error(request.Id, "stale_state", "The Bestiary changed while locating the entry.");

        var menu = NGame.Instance?.MainMenu;
        var run = RunManager.Instance.DebugOnlyGetState();
        UiChanged();
        button.ForceClick();

        string? Boundary()
        {
            if (NModalContainer.Instance?.OpenModal != null) return "manual_input_required";
            if (!ReferenceEquals(NGame.Instance?.MainMenu, menu) || !ReferenceEquals(run, RunManager.Instance.DebugOnlyGetState()))
                return "interrupted";
            if (page is NBestiary bestiary && id != "back")
            {
                if (!ReferenceEquals(CompendiumView.Current, page)) return "interrupted";
                if (CompendiumView.Status(page) != "visible") return null;
                return BestiaryView.Applied(bestiary, button, id) ? "action_completed" : "interrupted";
            }
            if (id != null && id != "back") return CompendiumView.OpenBoundary(id);
            if (page is NPotionLab or NRelicCollection or NBestiary) return CompendiumView.OpenBoundary();
            if (menu != null)
                return MainMenuView.Current is { View: MainMenuView.RootView } main
                    ? MainMenuView.Status(main) == "visible" ? "action_completed" : null : "interrupted";
            if (PauseMenuView.Current is not { } pause)
                return "interrupted";
            return PauseMenuView.Ready(pause) ? "action_completed" : null;
        }

        var (after, reason) = await ActionObservation(Boundary, waitForMotion: false);
        return TransitionSuccess(request, after, reason);
    }
}
