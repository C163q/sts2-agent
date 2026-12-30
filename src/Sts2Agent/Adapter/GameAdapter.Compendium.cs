using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> CompendiumRequest(Request request, JsonElement before)
    {
        if (request.Arguments is not { ValueKind: JsonValueKind.Object } args
            || args.EnumerateObject().Count() != 1 || !args.TryGetProperty("option_id", out var option)
            || option.ValueKind != JsonValueKind.String || option.GetString() != "back")
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "Expected option_id back.");
        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Observe the current Compendium page before returning.");
        if (CompendiumView.Current is not { } page || CompendiumView.InteractiveBack(page) is not { } back)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "Compendium Back is unavailable.");

        var menu = NGame.Instance?.MainMenu;
        var run = RunManager.Instance.DebugOnlyGetState();
        UiChanged();
        back.ForceClick();

        string? Boundary()
        {
            if (NModalContainer.Instance?.OpenModal != null) return "manual_input_required";
            if (menu != null)
                return MainMenuView.Current is { View: MainMenuView.RootView } main && ReferenceEquals(main.Menu, menu)
                    ? MainMenuView.Status(main) == "visible" ? "action_completed" : null : "interrupted";
            if (!ReferenceEquals(run, RunManager.Instance.DebugOnlyGetState()) || PauseMenuView.Current is not { } pause)
                return "interrupted";
            return PauseMenuView.Ready(pause) ? "action_completed" : null;
        }

        var (after, reason) = await ActionObservation(Boundary, waitForMotion: false);
        return TransitionSuccess(request, after, reason);
    }
}
