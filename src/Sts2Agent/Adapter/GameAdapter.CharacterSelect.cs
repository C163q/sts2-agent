using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.CharacterSelect;
using MegaCrit.Sts2.Core.Nodes.Screens.MainMenu;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> CharacterSelectRequest(Request request, JsonElement before)
    {
        string key = request.Operation switch
        {
            CharacterSelectView.SelectAction => "character_id",
            CharacterSelectView.AscensionAction => "direction",
            _ => "option_id"
        };
        if (request.Arguments is not { ValueKind: JsonValueKind.Object } args
            || args.EnumerateObject().Count() != 1 || !args.TryGetProperty(key, out var argument)
            || argument.ValueKind != JsonValueKind.String || argument.GetString() is not { Length: > 0 } value
            || request.Operation == CharacterSelectView.AscensionAction && value is not ("increase" or "decrease")
            || request.Operation == CharacterSelectView.PageAction && value is not ("embark" or "back"))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", $"Invalid {key}.");

        if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Read the current screen before using character selection.");
        if (CharacterSelectView.Current is not { } page
            || CharacterSelectView.InteractiveButton(page, request.Operation, value) is not { } button)
            return FileMailbox.RejectedBeforeSubmission(request.Id, "illegal_action",
                "That control is not currently available on the single-player character selection screen.");

        var menu = NGame.Instance!.MainMenu!;
        var lobby = page.Lobby;
        UiChanged();
        // The native portrait is selected by FocusEntered, not by the Released signal.
        if (button is NCharacterSelectButton portrait) portrait.Select();
        else button.ForceClick();

        string? Boundary()
        {
            if (NModalContainer.Instance?.OpenModal != null) return "manual_input_required";
            if (request.Operation == CharacterSelectView.PageAction && value == "embark")
            {
                if (RunManager.Instance.IsInProgress && NGame.Instance?.MainMenu == null) return NonCombatBoundary();
                return ReferenceEquals(page, CharacterSelectView.Current) && ReferenceEquals(page.Lobby, lobby)
                    ? null : RunUi.Transitioning() ? null : "interrupted";
            }
            if (!ReferenceEquals(NGame.Instance?.MainMenu, menu)) return "interrupted";
            if (request.Operation == CharacterSelectView.PageAction)
            {
                var target = menu.SubmenuStack.Peek();
                return target == null && VisibleUi.Shown(menu) || target is NSingleplayerSubmenu && VisibleUi.Shown(target)
                    ? RunUi.Transitioning() ? null : "action_completed" : "interrupted";
            }
            if (!ReferenceEquals(page, CharacterSelectView.Current) || !ReferenceEquals(page.Lobby, lobby)) return "interrupted";
            return CharacterSelectView.Status(page) == "visible" ? "action_completed" : null;
        }

        var (after, reason) = await ActionObservation(Boundary, waitForMotion: request.Operation == CharacterSelectView.PageAction && value == "embark");
        return TransitionSuccess(request, after, reason);
    }
}
