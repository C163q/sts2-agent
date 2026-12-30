using Godot;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.HoverTips;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.Bestiary;
using MegaCrit.Sts2.Core.Nodes.Screens.CardLibrary;
using MegaCrit.Sts2.Core.Nodes.Screens.MainMenu;
using MegaCrit.Sts2.Core.Nodes.Screens.PotionLab;
using MegaCrit.Sts2.Core.Nodes.Screens.RelicCollection;
using MegaCrit.Sts2.Core.Nodes.Screens.RunHistoryScreen;
using MegaCrit.Sts2.Core.Nodes.Screens.StatsScreen;

namespace Sts2Agent;

internal static class CompendiumView
{
    public const string View = "compendium";
    public const string Inspect = "inspect_compendium";
    public const string Action = "compendium_option";

    private static readonly (string Id, string Node, string Key)[] Sections = [
        (CardLibraryView.View, "%CardLibraryButton", "COMPENDIUM_CARD_LIBRARY"),
        (RelicCollectionInspection.View, "%RelicCollectionButton", "COMPENDIUM_RELIC_COLLECTION"),
        (PotionLabInspection.View, "%PotionLabButton", "COMPENDIUM_POTION_LAB"),
        (BestiaryView.View, "%BestiaryButton", "COMPENDIUM_BESTIARY"),
        (StatisticsView.View, "%StatisticsButton", "STATISTICS"),
        (RunHistoryView.View, "%RunHistoryButton", "RUN_HISTORY")
    ];

    public static void Concealed(Dictionary<string, object?> value, ModelVisibility visibility, bool hover, string prefix)
    {
        string status = visibility switch
        {
            ModelVisibility.NotSeen => "unknown",
            ModelVisibility.Locked => "locked",
            _ => throw new InvalidOperationException("Invalid Compendium visibility.")
        };
        value["status"] = status;
        if (hover)
        {
            string key = prefix + "." + status;
            value["hover_tips"] = EnglishCardText.Read(() => new[] { HoverTipText.From(new HoverTip(
                new LocString("main_menu_ui", key + ".title"), new LocString("main_menu_ui", key + ".description"))) });
        }
    }

    public static string ViewOf(NSubmenu page) => page switch
    {
        NCardLibrary => CardLibraryView.View,
        NBestiary => BestiaryView.View,
        NRunHistory => RunHistoryView.View,
        NStatsScreen => StatisticsView.View,
        NPotionLab => PotionLabInspection.View,
        NRelicCollection => RelicCollectionInspection.View,
        _ => View
    };

    public static NSubmenu? Current
    {
        get
        {
            var top = NGame.Instance?.MainMenu is { } menu ? menu.SubmenuStack?.Peek()
                : PauseMenuView.CurrentPage;
            return top is NCompendiumSubmenu or NCardLibrary or NPotionLab or NRelicCollection or NBestiary or NStatsScreen or NRunHistory
                && top.IsNodeReady() && !top.IsQueuedForDeletion() ? top : null;
        }
    }

    private static NBackButton Back(NSubmenu page) => page.GetNode<NBackButton>("BackButton");

    public static bool Clickable(NButton button) => VisibleUi.OnScreen(button)
        && button.IsEnabled && button.MouseFilter != Control.MouseFilterEnum.Ignore;

    public static string Status(NSubmenu page)
    {
        if (CardDetailView.IsOpen || RelicDetailView.IsOpen || NModalContainer.Instance?.OpenModal != null || NGame.Instance?.MainMenu?.PatchNotesScreen.IsOpen == true)
            return "covered";
        if (!VisibleUi.Shown(page) || RunUi.Transitioning() || RewardInspection.Animating(Back(page), "_moveTween")
            || page is NCardLibrary library && !CardLibraryView.Ready(library)
            || page is NRunHistory history && !RunHistoryView.Ready(history)
            || page is NStatsScreen stats && !StatisticsView.Ready(stats)
            || page is NBestiary bestiary && !BestiaryView.Ready(bestiary)
            || page is NRelicCollection collection && !RelicCollectionInspection.Ready(collection)
            || page is NPotionLab lab && !PotionLabInspection.Ready(lab)
            || NGame.Instance?.MainMenu is { } menu && RewardInspection.Animating(menu, "_backstopTween")
            || NRun.Instance?.GlobalUi is { } ui && RewardInspection.Animating(ui.CapstoneContainer, "_backstopFade"))
            return "not_ready";
        return "visible";
    }

    private static IEnumerable<(string id, NButton button, string key)> VisibleSections(NCompendiumSubmenu page)
    {
        foreach (var (id, path, key) in Sections)
        {
            var button = page.GetNode<NButton>(path);
            string label = button is NShortSubmenuButton ? "%Title" : "Label";
            if (VisibleUi.OnScreen(button) && VisibleUi.Text(button, label) is { Length: > 0 })
                yield return (id, button, key);
        }
    }

    public static bool SupportedSection(string? id) =>
        id is CardLibraryView.View or PotionLabInspection.View or RelicCollectionInspection.View or BestiaryView.View or StatisticsView.View or RunHistoryView.View;

    private static IEnumerable<(string id, NButton button, string? key)> Options(NSubmenu page)
    {
        if (page is NCompendiumSubmenu directory)
            foreach (var section in VisibleSections(directory))
                if (SupportedSection(section.id)) yield return section;
        if (page is NBestiary bestiary && BestiaryView.HasSelection(bestiary)
            && page.GetNodeOrNull<NBestiaryModeButton>("%ModeButton") is { } mode
            && VisibleUi.OnScreen(mode) && VisibleUi.Text(mode, "%ModeLabel") is { Length: > 0 })
            yield return (BestiaryView.Toggle(bestiary), mode, null);
        if (page is NRunHistory history)
        {
            var older = history.GetNode<NRunHistoryArrowButton>("LeftArrow");
            var newer = history.GetNode<NRunHistoryArrowButton>("RightArrow");
            if (VisibleUi.OnScreen(older)) yield return (RunHistoryView.Older, older, null);
            if (VisibleUi.OnScreen(newer)) yield return (RunHistoryView.Newer, newer, null);
        }
        var back = Back(page);
        if (VisibleUi.OnScreen(back)) yield return ("back", back, null);
    }

    public static NButton? InteractiveButton(NSubmenu page, string id) => Status(page) == "visible"
        ? Options(page).FirstOrDefault(item => item.id == id && Clickable(item.button)).button : null;

    public static List<string> Actions(NSubmenu page)
    {
        if (Status(page) != "visible") return [];
        List<string> actions = [];
        if (Options(page).Any(item => Clickable(item.button))) actions.Add(Action);
        if (page is NPotionLab or NRelicCollection or NBestiary) actions.Add(Inspect);
        if (page is NRelicCollection collection && RelicCollectionInspection.CanInspect(collection)) actions.Add(RelicDetailView.Inspect);
        if (page is NCardLibrary library)
        {
            actions.Add(CardLibraryView.Inspect);
            if (CardLibraryView.HasDetails(library)) actions.Add("inspect_card_detail");
        }
        if (page is NRunHistory history) RunHistoryView.AddActions(history, actions);
        if (Tips(page).Length > 0) actions.Add("inspect_ui");
        return actions;
    }

    public static HoverTextSources.Tip[] Tips(NSubmenu page) => page switch
    {
        NStatsScreen stats => StatisticsView.Tips(stats),
        NCardLibrary library => new CardLibraryView(library).Tips(),
        _ => []
    };

    public static string? OpenBoundary(string view = View) => Current is not { } page || ViewOf(page) != view
        ? "interrupted" : Status(page) == "visible" ? "action_completed" : null;

    private static string Title(string key) =>
        EnglishCardText.Plain(new LocString("main_menu_ui", key + ".title").GetFormattedText());

    private static IEnumerable<object> ReadSections(NCompendiumSubmenu page)
    {
        foreach (var (id, button, key) in VisibleSections(page))
        {
            string? description = null;
            if (button is NShortSubmenuButton && VisibleUi.Text(button, "%Description") is { Length: > 0 })
            {
                var label = new LocString("main_menu_ui", key + (button.IsEnabled ? ".description" : ".LOCKED.description"));
                if (!button.IsEnabled && !label.Exists()) label = new LocString("main_menu_ui", key + ".description");
                description = EnglishCardText.Plain(label.GetFormattedText());
            }
            yield return new { id, text = Title(key), enabled = Clickable(button), description };
        }
    }

    public static object Read(NSubmenu page)
    {
        string status = Status(page);
        object[] options = status == "visible" ? EnglishCardText.Read(() => Options(page).Select(item =>
            new { item.id, text = item.id switch
            {
                "back" => "Back",
                RunHistoryView.Older => "Older", RunHistoryView.Newer => "Newer",
                BestiaryView.ShowActions => new LocString("bestiary", "MODE.viewActions").GetRawText(),
                BestiaryView.ShowStats => new LocString("bestiary", "MODE.viewStats").GetRawText(),
                _ => Title(item.key!)
            }, enabled = Clickable(item.button) }).ToArray()) : [];
        if (page is NCardLibrary library)
            return status == "visible" ? new CardLibraryView(library).Read(options) : new { status, options };
        if (page is NRunHistory history) return RunHistoryView.Read(history, status, options);
        if (page is NStatsScreen stats) return StatisticsView.Read(stats, status, options);
        if (page is NBestiary bestiary) return BestiaryView.Read(bestiary, status, options);
        if (page is NRelicCollection collection) return RelicCollectionInspection.Overview(collection, status, options);
        if (page is NPotionLab lab) return PotionLabInspection.Overview(lab, status, options);
        var sections = status == "visible" ? EnglishCardText.Read(() => ReadSections((NCompendiumSubmenu)page).ToArray()) : [];
        return new { status, sections, options };
    }
}
