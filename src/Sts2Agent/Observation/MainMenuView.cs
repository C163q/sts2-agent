using Godot;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.MainMenu;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal static class MainMenuView
{
    public const string Action = "main_menu_option";
    public const string RootView = "main_menu";
    public const string SingleplayerView = "singleplayer";

    internal sealed record Page(NMainMenu Menu, Control Root, string View);

    public static Page? Current
    {
        get
        {
            if (NGame.Instance?.MainMenu is not { } menu || !menu.IsNodeReady() || menu.IsQueuedForDeletion()
                || menu.SubmenuStack == null) return null;
            return menu.SubmenuStack.Peek() switch
            {
                null => new(menu, menu, RootView),
                NSingleplayerSubmenu submenu when submenu.IsNodeReady() && !submenu.IsQueuedForDeletion() =>
                    new(menu, submenu, SingleplayerView),
                _ => null
            };
        }
    }

    public static bool ValidOption(string id) => id is "singleplayer" or "continue" or "timeline" or CompendiumView.View or "standard" or "back";

    private static IEnumerable<(string id, NButton button, string? textKey)> Buttons(Page page)
    {
        (string id, string path, string? textKey)[] entries = page.View == RootView
            ? [("continue", "MainMenuTextButtons/ContinueButton", "CONTINUE"),
                ("singleplayer", "MainMenuTextButtons/SingleplayerButton", "SINGLE_PLAYER"),
                ("timeline", "MainMenuTextButtons/TimelineButton", "TIMELINE"),
                (CompendiumView.View, "MainMenuTextButtons/CompendiumButton", "COMPENDIUM")]
            : [("standard", "StandardButton", "STANDARD.title"), ("back", "BackButton", null)];
        foreach (var (id, path, textKey) in entries)
        {
            var button = page.Root.GetNode<NButton>(path);
            if (VisibleUi.OnScreen(button)) yield return (id, button, textKey);
        }
    }

    public static string Status(Page page)
    {
        if (NModalContainer.Instance?.OpenModal != null || page.Menu.PatchNotesScreen.IsOpen)
            return "covered";
        if (!VisibleUi.Shown(page.Root) || RunUi.Transitioning() || RunManager.Instance.IsInProgress
            || RewardInspection.Animating(page.Menu, "_backstopTween")
            || page.View == SingleplayerView && RewardInspection.Animating(page.Root.GetNode<NBackButton>("BackButton"), "_moveTween"))
            return "not_ready";
        return "visible";
    }

    private static bool Clickable(NButton button) => button.IsEnabled && button.MouseFilter != Control.MouseFilterEnum.Ignore;

    public static bool CanChoose(Page page) => Status(page) == "visible" && Buttons(page).Any(option => Clickable(option.button));

    public static NButton? InteractiveButton(Page page, string id) => Status(page) == "visible"
        ? Buttons(page).FirstOrDefault(option => option.id == id && Clickable(option.button)).button : null;

    public static object Read(Page page)
    {
        string status = Status(page);
        var options = status == "visible" ? EnglishCardText.Read(() => Buttons(page).Select(option => new
        {
            option.id,
            text = option.textKey == null ? "Back"
                : EnglishCardText.Plain(new LocString("main_menu_ui", option.textKey).GetFormattedText()),
            enabled = Clickable(option.button)
        }).ToArray()) : [];
        return new { status, options };
    }
}
