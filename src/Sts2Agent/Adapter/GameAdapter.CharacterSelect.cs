using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.CharacterSelect;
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
            || !args.TryGetProperty(key, out var argument)
            || argument.ValueKind != JsonValueKind.String || argument.GetString() is not { Length: > 0 } value
            || request.Operation == CharacterSelectView.AscensionAction && value is not ("increase" or "decrease")
            || request.Operation == CharacterSelectView.PageAction && value is not ("embark" or "back"))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", $"Invalid {key}.");

        int repeat = 1;
        bool hasRepeat = args.TryGetProperty("repeat", out var count);
        if (hasRepeat && (request.Operation != CharacterSelectView.AscensionAction
            || count.ValueKind != JsonValueKind.Number || !count.TryGetInt32(out repeat) || repeat is < 1 or > 10))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request",
                "Only adjust_ascension accepts repeat, an integer from 1 to 10.");
        if (args.EnumerateObject().Count() != (hasRepeat ? 2 : 1))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "Unexpected character selection arguments.");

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

        // Each native arrow click updates its visibility synchronously at the level limit.
        for (int i = 1; i < repeat; i++)
        {
            if (!ReferenceEquals(page, CharacterSelectView.Current) || !ReferenceEquals(page.Lobby, lobby)
                || CharacterSelectView.InteractiveButton(page, request.Operation, value) is not { } arrow) break;
            arrow.ForceClick();
        }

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
                if (MainMenuView.Current is not { } target) return "interrupted";
                return MainMenuView.Status(target) == "visible" ? "action_completed" : null;
            }
            if (!ReferenceEquals(page, CharacterSelectView.Current) || !ReferenceEquals(page.Lobby, lobby)) return "interrupted";
            return CharacterSelectView.Status(page) == "visible" ? "action_completed" : null;
        }

        var (after, reason) = await ActionObservation(Boundary, waitForMotion: request.Operation == CharacterSelectView.PageAction && value == "embark");
        return TransitionSuccess(request, after, reason);
    }
}
