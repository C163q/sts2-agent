using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> PauseMenuRequest(Request request, JsonElement before)
    {
        string Reject(string message) => FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", message);

        bool opening = request.Operation == "open_pause_menu";
        string? option = null;
        if (!opening && (request.Arguments is not { ValueKind: JsonValueKind.Object } args
            || args.EnumerateObject().Count() != 1 || !args.TryGetProperty("option_id", out var value)
            || value.ValueKind != JsonValueKind.String || !PauseMenuView.ValidOption(option = value.GetString())))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request",
                "Invalid pause menu option_id.");
        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Read the current screen before using the pause menu.");

        var run = RunManager.Instance.DebugOnlyGetState();
        if (opening)
        {
            if (PauseMenuView.OpenUnavailableReason() is { } reason) return Reject(reason);
            UiChanged();
            NRun.Instance!.GlobalUi.TopBar.Pause.ForceClick();
        }
        else
        {
            if (!RunContext.Singleplayer || PauseMenuView.Current is not { } menu
                || PauseMenuView.InteractiveButton(menu, option!) is not { } button)
                return Reject("That pause menu option is not currently available.");
            UiChanged();
            button.ForceClick();
        }

        var openedMenu = opening ? PauseMenuView.Current : null;
        var openedConfirmation = option == "abandon" ? EventConfirmation.Current : null;
        string? Boundary()
        {
            if (option == "save_and_quit" && MainMenuView.Current is { View: MainMenuView.RootView } main)
                return NModalContainer.Instance?.OpenModal != null ? "manual_input_required"
                    : MainMenuView.Status(main) == "visible" ? "action_completed" : null;
            if (!ReferenceEquals(run, RunManager.Instance.DebugOnlyGetState()))
                return option == "save_and_quit" && !RunManager.Instance.IsInProgress ? null : "interrupted";
            var modal = NModalContainer.Instance?.OpenModal;
            if (openedConfirmation != null && ReferenceEquals(EventConfirmation.Current, openedConfirmation))
                return EventConfirmation.Ready(openedConfirmation) ? "choice_required" : null;
            if (modal != null) return "manual_input_required";
            if (opening)
            {
                if (openedMenu == null || !ReferenceEquals(PauseMenuView.Current, openedMenu)) return "interrupted";
                return PauseMenuView.Ready(openedMenu) ? "action_completed" : null;
            }
            if (option == CompendiumView.View) return CompendiumView.OpenBoundary();
            if (option == "abandon") return "interrupted";
            if (option == "resume" && !PauseMenuView.IsOpen && !RunUi.Transitioning()
                && NRun.Instance?.GlobalUi is { } global
                && !RewardInspection.Animating(global.TopBar, "_hideTween")
                && !RewardInspection.Animating(global.CapstoneContainer, "_backstopFade"))
                return global.CapstoneContainer.InUse ? "interrupted" : "action_completed";
            return null;
        }

        // Opening the capstone can suspend motion in the room underneath it.
        var (after, stopReason) = await ActionObservation(Boundary, waitForMotion: false);
        return TransitionSuccess(request, after, stopReason);
    }
}
