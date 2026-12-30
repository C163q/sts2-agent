using Godot;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Models.Monsters;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.Bestiary;
using MegaCrit.Sts2.Core.Rooms;

namespace Sts2Agent;

internal static class BestiaryView
{
    public const string View = "bestiary";
    public const string ShowStats = "view_stats";
    public const string ShowActions = "view_actions";
    private static readonly EnglishText English = new();

    private static bool Stats(NBestiary page) => VisibleUi.Shown(page.GetNode<Control>("%StatsContainer"));
    public static string Toggle(NBestiary page) => Stats(page) ? ShowActions : ShowStats;
    private static NBestiaryEntry? Selected(NBestiary page) => PrivateFields.Read(page, "_selectedEntry") as NBestiaryEntry;
    public static bool HasSelection(NBestiary page) => Selected(page) is { IsDiscovered: true };
    private static string CharacterId(NBestiaryCharacterFilter filter) => filter.character?.Id.Entry.ToLowerInvariant() ?? "all";

    private static IEnumerable<NBestiaryCharacterFilter> Filters(NBestiary page) =>
        page.GetNode("%PoolFilters").GetChildren().OfType<NBestiaryCharacterFilter>()
            .Where(button => VisibleUi.OnScreen(button) && VisibleUi.OnScreen(button.GetNode<TextureRect>("%Image")));

    public static bool Ready(NBestiary page)
    {
        if (RewardInspection.Animating(page, "_tween") || RewardInspection.Animating(page, "_arrowTween")
            || RewardInspection.Animating(page, "_dialogueTween") || !VisibleUi.OnScreen(page.GetNode<Control>("%Sidebar")))
            return false;
        if (Selected(page) == null) return true;
        bool stats = Stats(page);
        if (stats == VisibleUi.Shown(page.GetNode<Control>("%MoveContainer"))) return false;
        return !stats || (VisibleUi.Text(page, "%StatisticsFull") is { Length: > 0 }
            && Filters(page).Any(filter => filter.IsSelected));
    }

    private sealed record Row(int Id, string Category, NBestiaryEntry Button);

    private static string Category(NBestiaryLabelDivider divider)
    {
        var label = divider.GetNode<RichTextLabel>("Label");
        string title = label.GetParsedText().Trim();
        foreach (var act in ModelDb.Acts)
            if (EnglishCardText.Plain(act.Title.GetFormattedText()) == title)
                return act.Id.Entry.ToLowerInvariant();
        if (new LocString("bestiary", "EVENTS.title").GetFormattedText() == title) return "events";
        throw new InvalidOperationException("Unrecognized Bestiary heading.");
    }

    private static IEnumerable<Row> Rows(NBestiary page)
    {
        int id = 0;
        string? category = null;
        foreach (var child in page.GetNode("%BestiaryList").GetChildren())
        {
            if (child is NBestiaryLabelDivider divider)
                category = VisibleUi.Shown(divider) ? Category(divider) : null;
            else if (category != null && child is NBestiaryEntry entry && VisibleUi.Browsable(entry)
                && VisibleUi.Shown(entry.GetNode<Control>("%Label")))
                yield return new(id++, category, entry);
        }
    }

    private static bool Selectable(NBestiaryEntry entry) => entry.IsDiscovered && !entry.IsUnderConstruction
        && entry.IsEnabled && entry.GetMouseFilterWithOverride() != Control.MouseFilterEnum.Ignore;

    private static object ReadEntry(Row row)
    {
        var button = row.Button;
        if (!button.IsDiscovered) return new { id = row.Id, category = row.Category, status = "unknown" };
        string rank = button.Entry.roomType switch
        {
            RoomType.Boss => "boss",
            RoomType.Elite => "elite",
            _ => "normal"
        };
        return new { id = row.Id, category = row.Category, name = EnglishCardText.Read(button.Entry.GetEntryTitle),
            rank, enabled = Selectable(button) };
    }

    public static NButton? Target(NBestiary page, int? entryId, string? characterId)
    {
        if (entryId is int id)
        {
            var button = Rows(page).ElementAtOrDefault(id)?.Button;
            return button != null && Selectable(button) ? button : null;
        }
        return Stats(page) ? Filters(page).FirstOrDefault(filter => CharacterId(filter) == characterId
            && !filter.IsLocked && CompendiumView.Clickable(filter)) : null;
    }

    public static bool Applied(NBestiary page, NButton button, string? option) => button switch
    {
        NBestiaryEntry entry => ReferenceEquals(Selected(page), entry),
        NBestiaryCharacterFilter filter => filter.IsSelected,
        NBestiaryModeButton => Toggle(page) != option,
        _ => false
    };

    private static string[] Moves(NBestiary page, NBestiaryEntry selected)
    {
        string monster = selected.Entry.monsterModel?.Id.Entry ?? ModelDb.GetId<DecimillipedeSegment>().Entry;
        var table = LocManager.Instance.GetTable("monsters");
        var extras = table.GetLocStringsWithPrefix(monster + ".moves.")
            .Concat(table.GetLocStringsWithPrefix("GENERIC.moves."))
            .Concat(LocManager.Instance.GetTable("bestiary").GetLocStringsWithPrefix("ACTION_NAME.")).ToArray();
        List<string> moves = [];
        foreach (var button in page.GetNode("%MoveList").GetChildren().OfType<NBestiaryMoveButton>())
        {
            if (!VisibleUi.OnScreen(button) || VisibleUi.Text(button, "%Label") is not { Length: > 0 } text) continue;
            // Different English moves can share a translated label. Prefer the key of this visible button.
            LocString? label = null;
            if (button.Move.stateId is string state)
            {
                string key = state.EndsWith("_MOVE", StringComparison.Ordinal) ? state[..^5] : state;
                var title = new LocString("monsters", $"{monster}.moves.{key}.title");
                if (title.Exists() && title.GetRawText() == text) label = title;
            }
            label ??= extras.FirstOrDefault(candidate => candidate.GetRawText() == text);
            moves.Add(label == null ? text : English.Name(label) ?? text);
        }
        return moves.ToArray();
    }

    private static object Statistics(NBestiary page)
    {
        var filters = Filters(page).ToArray();
        var active = filters.First(filter => filter.IsSelected);
        string? quote = null;
        if (active.character != null && VisibleUi.Text(page, "%DialogueText") is { Length: > 0 })
            quote = English.Name(active.kills == 0 ? active.character.BestiarySeenQuote
                : active.BestiaryKillQuote ?? new LocString("bestiary", "QUOTE_PLACEHOLDER"));
        return new
        {
            character_id = CharacterId(active),
            filters = filters.Select(filter => new { id = CharacterId(filter),
                enabled = !filter.IsLocked && CompendiumView.Clickable(filter) }).ToArray(),
            encounters = active.Total, kills = active.kills, deaths = active.deaths,
            win_rate = active.Total == 0 ? "--%" : active.WinRate + "%", quote
        };
    }

    public static object Read(NBestiary page, string status, object[] options)
    {
        var result = new Dictionary<string, object?> { ["status"] = status, ["options"] = options };
        if (status != "visible") return result;
        if (VisibleUi.Text(page, "%ConstructionLabel") is { Length: > 0 })
            result["notice"] = English.Entry("bestiary", "UNDER_CONSTRUCTION");
        var rows = Rows(page).ToArray();
        result["entries"] = rows.Select(ReadEntry).ToArray();
        if (Selected(page) is { IsDiscovered: true } selected
            && rows.FirstOrDefault(row => row.Button == selected) is { } current)
        {
            result["selected_id"] = current.Id;
            result["mode"] = Stats(page) ? "stats" : "actions";
            if (Stats(page)) result["stats"] = Statistics(page);
            else result["moves"] = Moves(page, selected);
        }
        return result;
    }
}
