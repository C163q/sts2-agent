using Godot;
using MegaCrit.Sts2.Core.Helpers;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Multiplayer.Game;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.CharacterSelect;

namespace Sts2Agent;

internal static class CharacterSelectView
{
    public const string View = "character_select";
    public const string SelectAction = "select_character";
    public const string AscensionAction = "adjust_ascension";
    public const string PageAction = "character_select_option";

    private const string Info = "InfoPanel/VBoxContainer/";
    private const string AscensionDescription = "HBoxContainer/AscensionDescription/Description";

    public static NCharacterSelectScreen? Current => NGame.Instance?.MainMenu?.SubmenuStack.Peek()
        is NCharacterSelectScreen { Lobby.NetService.Type: NetGameType.Singleplayer } page
        && page.IsNodeReady() && !page.IsQueuedForDeletion() && page.IsVisibleInTree() ? page : null;

    private static NAscensionPanel Panel(NCharacterSelectScreen page) => page.GetNode<NAscensionPanel>("%AscensionPanel");

    private static bool Clickable(NClickableControl button) => VisibleUi.OnScreen(button)
        && button.IsEnabled && button.MouseFilter != Control.MouseFilterEnum.Ignore;

    private static IEnumerable<(string id, NCharacterSelectButton button)> Characters(NCharacterSelectScreen page) =>
        page.GetNode("CharSelectButtons/ButtonContainer").GetChildren().OfType<NCharacterSelectButton>()
            .Select((button, index) => (id: button.IsLocked ? $"locked:{index}"
                : button.IsRandom ? "random" : button.Character.Id.Entry.ToLowerInvariant(), button))
            .Where(entry => VisibleUi.OnScreen(entry.button));

    private static NButton Arrow(NAscensionPanel panel, string direction) => panel.GetNode<NButton>(direction == "increase"
        ? "HBoxContainer/RightArrowContainer/RightArrow" : "HBoxContainer/LeftArrowContainer/LeftArrow");

    private static NButton Option(NCharacterSelectScreen page, string id) =>
        page.GetNode<NButton>(id == "embark" ? "ConfirmButton" : "BackButton");

    public static string Status(NCharacterSelectScreen page)
    {
        if (NModalContainer.Instance?.OpenModal != null) return "covered";
        if (!VisibleUi.Shown(page) || RunUi.Transitioning() || page.Lobby.IsAboutToBeginGame()
            || page.GetNode<Control>("%CharacterUnlockAnimationBackstop").Visible
            || !Characters(page).Any(entry => entry.button.IsSelected)
            || RewardInspection.Animating(page, "_infoPanelTween")
            || VisibleUi.Shown(Panel(page)) && RewardInspection.Animating(Panel(page), "_tween")
            || RewardInspection.Animating(Option(page, "back"), "_moveTween")
            || RewardInspection.Animating(Option(page, "embark"), "_moveTween")) return "not_ready";
        return "visible";
    }

    public static List<string> Actions(NCharacterSelectScreen page)
    {
        if (Status(page) != "visible") return [];
        List<string> actions = [];
        if (Characters(page).Any(entry => Clickable(entry.button))) actions.Add(SelectAction);
        if (Clickable(Arrow(Panel(page), "increase")) || Clickable(Arrow(Panel(page), "decrease"))) actions.Add(AscensionAction);
        if (Clickable(Option(page, "embark")) || Clickable(Option(page, "back"))) actions.Add(PageAction);
        return actions;
    }

    public static NButton? InteractiveButton(NCharacterSelectScreen page, string operation, string value)
    {
        if (Status(page) != "visible") return null;
        var button = operation switch
        {
            SelectAction => Characters(page).FirstOrDefault(entry => entry.id == value).button,
            AscensionAction => Arrow(Panel(page), value),
            PageAction => Option(page, value),
            _ => null
        };
        return button != null && Clickable(button) ? button : null;
    }

    private static string English(LocString text) => EnglishCardText.Plain(text.GetFormattedText());

    public static object Read(NCharacterSelectScreen page)
    {
        string status = Status(page);
        if (status != "visible")
            return new { status, characters = Array.Empty<object>(), selected_id = (string?)null,
                details = (object?)null, ascension = (object?)null, options = Array.Empty<object>() };

        return EnglishCardText.Read(() =>
        {
            var entries = Characters(page).ToArray();
            var (id, selected) = entries.Single(entry => entry.button.IsSelected);
            string? CharacterName(NCharacterSelectButton button) => button.IsLocked ? null
                : English(new LocString("characters", button.Character.CharacterSelectTitle));
            var characters = entries.Select(entry => new { entry.id, name = CharacterName(entry.button),
                locked = entry.button.IsLocked, enabled = Clickable(entry.button) }).ToArray();
            var panel = Panel(page);
            var ascension = VisibleUi.OnScreen(panel) && VisibleUi.Text(panel, AscensionDescription) is { Length: > 0 }
                ? new { level = panel.Ascension, title = English(AscensionHelper.GetTitle(panel.Ascension)),
                    description = English(AscensionHelper.GetDescription(panel.Ascension)),
                    can_increase = Clickable(Arrow(panel, "increase")), can_decrease = Clickable(Arrow(panel, "decrease")) }
                : null;
            var options = new[] { "embark", "back" }.Select(id => (id, button: Option(page, id)))
                .Where(option => VisibleUi.OnScreen(option.button))
                .Select(option => new { option.id, enabled = Clickable(option.button) }).ToArray();
            var details = VisibleUi.Text(page, Info + "Name") is { Length: > 0 }
                ? ReadDetails(page, selected, CharacterName(selected)) : null;
            return new { status, characters, selected_id = id, details, ascension, options };
        });
    }

    private static object ReadDetails(NCharacterSelectScreen page, NCharacterSelectButton button, string? name)
    {
        var character = button.Character;
        bool known = !button.IsLocked && !button.IsRandom;
        var relic = known ? character.StartingRelics.FirstOrDefault() : null;
        string? description = VisibleUi.Text(page, Info + "DescriptionLabel") is not { Length: > 0 } ? null
            : English(button.IsLocked ? character.GetUnlockText() : new LocString("characters", character.CharacterSelectDesc));
        return new
        {
            title = name ?? English(new LocString("main_menu_ui", "CHARACTER_SELECT.locked.title")),
            description,
            starting_hp = known && VisibleUi.Text(page, Info + "HpGoldSpacer/HpGold/Hp/Label") != null
                ? (int?)character.StartingHp : null,
            starting_gold = known ? VisibleUi.Number(page, Info + "HpGoldSpacer/HpGold/Gold/Label") : null,
            starting_relic = relic != null && VisibleUi.Text(page, Info + "Relic/Name/RichTextLabel") is { Length: > 0 }
                ? new { name = English(relic.Title), description = VisibleUi.Text(page, Info + "Relic/Description") is { Length: > 0 }
                    ? EnglishRelicText.Read(relic, () => English(relic.DynamicDescription)) : null } : null
        };
    }
}
