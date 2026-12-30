using Godot;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.MainMenu;

namespace Sts2Agent;

internal static class CompendiumView
{
    public const string View = "compendium";
    public const string Action = "compendium_option";

    private static readonly (string Id, string Node, string Key)[] Sections = [
        ("card_library", "%CardLibraryButton", "COMPENDIUM_CARD_LIBRARY"),
        ("relic_collection", "%RelicCollectionButton", "COMPENDIUM_RELIC_COLLECTION"),
        ("potion_lab", "%PotionLabButton", "COMPENDIUM_POTION_LAB"),
        ("bestiary", "%BestiaryButton", "COMPENDIUM_BESTIARY"),
        ("statistics", "%StatisticsButton", "STATISTICS"),
        ("run_history", "%RunHistoryButton", "RUN_HISTORY")
    ];

    public static NCompendiumSubmenu? Current
    {
        get
        {
            var top = NGame.Instance?.MainMenu is { } menu ? menu.SubmenuStack?.Peek()
                : PauseMenuView.CurrentPage;
            return top is NCompendiumSubmenu page && page.IsNodeReady() && !page.IsQueuedForDeletion() ? page : null;
        }
    }

    private static NBackButton Back(NCompendiumSubmenu page) => page.GetNode<NBackButton>("BackButton");

    private static bool Clickable(NButton button) => VisibleUi.OnScreen(button)
        && button.IsEnabled && button.MouseFilter != Control.MouseFilterEnum.Ignore;

    public static string Status(NCompendiumSubmenu page)
    {
        if (NModalContainer.Instance?.OpenModal != null || NGame.Instance?.MainMenu?.PatchNotesScreen.IsOpen == true)
            return "covered";
        if (!VisibleUi.Shown(page) || RunUi.Transitioning() || RewardInspection.Animating(Back(page), "_moveTween")
            || NGame.Instance?.MainMenu is { } menu && RewardInspection.Animating(menu, "_backstopTween")
            || NRun.Instance?.GlobalUi is { } ui && RewardInspection.Animating(ui.CapstoneContainer, "_backstopFade"))
            return "not_ready";
        return "visible";
    }

    public static NBackButton? InteractiveBack(NCompendiumSubmenu page) =>
        Status(page) == "visible" && Clickable(Back(page)) ? Back(page) : null;

    public static string? OpenBoundary() => Current is not { } page ? "interrupted"
        : Status(page) == "visible" ? "action_completed" : null;

    private static IEnumerable<object> ReadSections(NCompendiumSubmenu page)
    {
        foreach (var (id, path, key) in Sections)
        {
            var button = page.GetNode<NButton>(path);
            bool hasDescription = button is NShortSubmenuButton;
            if (!VisibleUi.OnScreen(button)
                || VisibleUi.Text(button, hasDescription ? "%Title" : "Label") is not { Length: > 0 }) continue;
            string? description = null;
            if (hasDescription && VisibleUi.Text(button, "%Description") is { Length: > 0 })
            {
                var label = new LocString("main_menu_ui", key + (button.IsEnabled ? ".description" : ".LOCKED.description"));
                if (!button.IsEnabled && !label.Exists()) label = new LocString("main_menu_ui", key + ".description");
                description = EnglishCardText.Plain(label.GetFormattedText());
            }
            string text = EnglishCardText.Plain(new LocString("main_menu_ui", key + ".title").GetFormattedText());
            yield return new { id, text, enabled = Clickable(button), description };
        }
    }

    public static object Read(NCompendiumSubmenu page)
    {
        string status = Status(page);
        var sections = status == "visible" ? EnglishCardText.Read(() => ReadSections(page).ToArray()) : [];
        var back = Back(page);
        object[] options = status == "visible" && VisibleUi.OnScreen(back)
            ? [new { id = "back", text = "Back", enabled = Clickable(back) }] : [];
        return new { status, sections, options };
    }
}
