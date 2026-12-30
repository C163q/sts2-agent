using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.Nodes.Screens.PotionLab;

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
        if (CompendiumView.Current is not NPotionLab lab || CompendiumView.Status(lab) != "visible")
            return FileMailbox.Error(request.Id, "illegal_action", "Open the Potion Lab first.", publicMessage: true);
        return InspectionSuccess(request, before, PotionLabInspection.Inspect(lab, full));
    }

    private async Task<string> CompendiumRequest(Request request, JsonElement before)
    {
        if (request.Arguments is not { ValueKind: JsonValueKind.Object } args
            || args.EnumerateObject().Count() != 1 || !args.TryGetProperty("option_id", out var option)
            || option.ValueKind != JsonValueKind.String || option.GetString() is not { } id || id is not ("back" or PotionLabInspection.View))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "Expected back or potion_lab.");
        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Observe the current Compendium page before choosing an option.");
        if (CompendiumView.Current is not { } page || CompendiumView.InteractiveButton(page, id) is not { } button)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "That Compendium option is unavailable.");

        var menu = NGame.Instance?.MainMenu;
        var run = RunManager.Instance.DebugOnlyGetState();
        UiChanged();
        button.ForceClick();

        string? Boundary()
        {
            if (NModalContainer.Instance?.OpenModal != null) return "manual_input_required";
            if (!ReferenceEquals(NGame.Instance?.MainMenu, menu) || !ReferenceEquals(run, RunManager.Instance.DebugOnlyGetState()))
                return "interrupted";
            if (id == PotionLabInspection.View) return CompendiumView.OpenBoundary(PotionLabInspection.View);
            if (page is NPotionLab) return CompendiumView.OpenBoundary();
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
