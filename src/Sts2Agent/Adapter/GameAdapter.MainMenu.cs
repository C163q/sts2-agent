using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> MainMenuRequest(Request request, JsonElement before)
    {
        if (request.Arguments is not { ValueKind: JsonValueKind.Object } args
            || args.EnumerateObject().Count() != 1 || !args.TryGetProperty("option_id", out var argument)
            || argument.ValueKind != JsonValueKind.String || argument.GetString() is not { } id
            || !MainMenuView.ValidOption(id))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "A main menu option_id is required.");
        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Observe the current menu before choosing an option.");
        if (MainMenuView.Current is not { } source || MainMenuView.InteractiveButton(source, id) is not { } button)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action", "That menu option is not currently available.");

        UiChanged();
        button.ForceClick();

        string? Boundary()
        {
            if (NModalContainer.Instance?.OpenModal != null) return "manual_input_required";
            if (id == "continue")
            {
                if (NGame.Instance?.MainMenu == null && RunContext.Singleplayer) return NonCombatBoundary();
                return ReferenceEquals(NGame.Instance?.MainMenu, source.Menu) || RunUi.Transitioning()
                    ? null : "interrupted";
            }
            if (!ReferenceEquals(NGame.Instance?.MainMenu, source.Menu)) return "interrupted";
            if (id == CompendiumView.View) return CompendiumView.OpenBoundary();
            if (id == "timeline" && runResultInspection.Current is { FromMainMenu: true } timeline)
                return runResultInspection.Ready(timeline) ? "action_completed" : null;
            if (id is "singleplayer" or "standard" && CharacterSelectView.Current is { } characters)
                return CharacterSelectView.Status(characters) == "visible" ? "action_completed" : null;

            string? targetView = id switch
            {
                "singleplayer" => MainMenuView.SingleplayerView,
                "back" => MainMenuView.RootView,
                _ => null
            };
            if (targetView != null && MainMenuView.Current is { } page && page.View == targetView)
                return MainMenuView.Status(page) == "visible" ? "action_completed" : null;
            return "interrupted";
        }

        var (after, reason) = await ActionObservation(Boundary, waitForMotion: id == "continue");
        return TransitionSuccess(request, after, reason);
    }
}
