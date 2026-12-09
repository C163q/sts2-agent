using Godot;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens;
using MegaCrit.Sts2.Core.Nodes.Screens.PauseMenu;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal static class PauseMenuView
{
    private static readonly (string Id, string Node, string Text)[] Options = [
        ("resume", "Resume", "RESUME"), ("abandon", "GiveUp", "GIVE_UP"),
        ("save_and_quit", "SaveAndQuit", "SAVE_AND_QUIT")
    ];

    private static NCapstoneSubmenuStack? Stack =>
        NRun.Instance?.GlobalUi.CapstoneContainer.CurrentCapstoneScreen is NCapstoneSubmenuStack stack
            && stack.Type == CapstoneSubmenuType.PauseMenu && GodotObject.IsInstanceValid(stack) ? stack : null;

    public static bool IsOpen => Stack != null;
    public static NPauseMenu? Current => RunContext.Singleplayer && !RunManager.Instance.IsGameOver
        && Stack?.Stack.Peek() is NPauseMenu menu && menu.IsNodeReady()
        && !menu.IsQueuedForDeletion() && menu.IsVisibleInTree() ? menu : null;

    public static string? OpenUnavailableReason()
    {
        if (!RunContext.Singleplayer || RunManager.Instance.IsGameOver || NGame.Instance?.MainMenu != null
            || EpilogueInspection.Current != null)
            return "An active single-player run is required to open the pause menu.";
        if (IsOpen) return "The pause menu is already open.";
        if (!RunUi.TopBarReadable() || RunUi.Transitioning() || CardDetailView.IsOpen
            || NModalContainer.Instance?.OpenModal != null
            || NRun.Instance?.GlobalUi.TopBar.Pause is not { } button || !Clickable(button))
            return "The Settings button is not currently available.";
        return null;
    }

    private static NPauseMenuButton Button(NPauseMenu menu, string node) =>
        menu.GetNode<NPauseMenuButton>($"%ButtonContainer/{node}");

    private static bool Clickable(NClickableControl button) => VisibleUi.OnScreen(button)
        && button.IsEnabled && button.MouseFilter != Control.MouseFilterEnum.Ignore;

    public static bool Ready(NPauseMenu menu) => ReferenceEquals(Current, menu)
        && NModalContainer.Instance?.OpenModal == null && !RunUi.Transitioning()
        && !RewardInspection.Animating(NRun.Instance!.GlobalUi.CapstoneContainer, "_backstopFade")
        && !RewardInspection.Animating(NRun.Instance.GlobalUi.TopBar, "_hideTween")
        && VisibleUi.Shown(menu);

    public static bool CanChoose(NPauseMenu menu) => Ready(menu)
        && Options.Any(option => Clickable(Button(menu, option.Node)));

    public static bool ValidOption(string? id) => Options.Any(option => option.Id == id);

    public static NPauseMenuButton? InteractiveButton(NPauseMenu menu, string id)
    {
        if (!Ready(menu)) return null;
        var button = Button(menu, Options.Single(option => option.Id == id).Node);
        return Clickable(button) ? button : null;
    }

    public static object? Read() => Current is { } menu && NModalContainer.Instance?.OpenModal == null
        ? EnglishCardText.Read(() =>
        {
            bool ready = Ready(menu);
            var options = Options
                .Where(option => ready && VisibleUi.Text(Button(menu, option.Node), "Label") is { Length: > 0 })
                .Select(option => new
                {
                    id = option.Id,
                    text = EnglishCardText.Plain(new LocString("gameplay_ui", "PAUSE_MENU." + option.Text).GetFormattedText()),
                    enabled = Clickable(Button(menu, option.Node))
                }).ToArray();
            return new { status = ready ? "visible" : "not_ready", options };
        }) : null;
}
