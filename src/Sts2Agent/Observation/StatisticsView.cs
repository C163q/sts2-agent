using System.Text.RegularExpressions;
using Godot;
using MegaCrit.Sts2.Core.HoverTips;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.Screens.StatsScreen;

namespace Sts2Agent;

internal static class StatisticsView
{
    public const string View = "statistics";
    private static readonly EnglishText English = new();

    private static NGeneralStatsGrid Grid(NStatsScreen page) => page.GetNode<NGeneralStatsGrid>("%StatsGrid");
    private static NStatEntry Entry(Node owner, string field) => (NStatEntry)PrivateFields.Read(owner, field)!;
    private static string? Top(NStatEntry entry) => VisibleUi.BrowsableText(entry, "%TopLabel");
    private static string? Bottom(NStatEntry entry) => VisibleUi.BrowsableText(entry, "%BottomLabel");

    public static bool Ready(NStatsScreen page) => !RewardInspection.Animating(page, "_screenTween")
        && VisibleUi.Shown(Grid(page)) && Top(Entry(Grid(page), "_playtimeEntry")) is { Length: > 0 };

    // Read the formatted labels: the UI can mask totals, omit records or show a placeholder.
    private static string? Value(string? label) =>
        Regex.Match(label ?? "", @"[0-9]+(?:/[0-9?]+|(?::[0-9]+)+)?|N/A") is { Success: true } match ? match.Value : null;

    private static int? Count(string? label) =>
        int.TryParse(Regex.Replace(label ?? "", "[^0-9]", ""), out int value) ? value : null;

    private static Dictionary<string, object?> Record(Node owner)
    {
        var time = Entry(owner, "_playtimeEntry");
        var results = Entry(owner, "_winLossEntry");
        var streak = Entry(owner, "_streakEntry");
        var counts = Regex.Matches(Bottom(results) ?? "", "[0-9]+");
        var row = new Dictionary<string, object?>
        {
            ["playtime"] = Value(Top(time)),
            ["fastest_win"] = Value(Bottom(time)),
            ["wins"] = counts.Count == 2 ? Count(counts[0].Value) : null,
            ["losses"] = counts.Count == 2 ? Count(counts[1].Value) : null,
            ["best_streak"] = Count(owner is NCharacterStats ? Bottom(streak) : Top(streak))
        };
        if (owner is NCharacterStats)
        {
            row["current_streak"] = Count(Top(streak));
            row["ascensions"] = Count(Top(results));
        }
        else
            row["ascensions"] = Value(Top(results));
        return row;
    }

    private static object Overall(NGeneralStatsGrid grid)
    {
        var row = Record(grid);
        var achievements = Entry(grid, "_achievementsEntry");
        row["achievements"] = Value(Top(achievements));
        row["epochs"] = Value(Bottom(achievements));
        var cards = Entry(grid, "_cardsEntry");
        row["cards_unlocked"] = Value(Top(cards));
        row["cards_discovered"] = Value(Bottom(cards));
        var monsters = Entry(grid, "_monsterEntry");
        row["monsters_slain"] = Count(Top(monsters));
        row["monsters_discovered"] = Value(Bottom(monsters));
        var relics = Entry(grid, "_relicEntry");
        row["relics_unlocked"] = Value(Top(relics));
        row["relics_discovered"] = Value(Bottom(relics));
        var potions = Entry(grid, "_potionEntry");
        row["potions_unlocked"] = Value(Top(potions));
        row["potions_discovered"] = Count(Bottom(potions));
        var events = Entry(grid, "_eventsEntry");
        row["events_encountered"] = Value(Top(events));
        row["events_discovered"] = Value(Bottom(events));
        return row;
    }

    private static IEnumerable<object> Characters(NGeneralStatsGrid grid)
    {
        foreach (var column in grid.GetNode("%CharacterStatsContainer").GetChildren().OfType<NCharacterStats>())
        {
            if (VisibleUi.BrowsableText(column, "%NameLabel") is not { Length: > 0 } name) continue;
            var model = ModelDb.AllCharacters.FirstOrDefault(c => c.Title.GetRawText() == name);
            var row = Record(column);
            row["name"] = model == null ? name : English.Name(model.Title) ?? name;
            yield return row;
        }
    }

    public static object Read(NStatsScreen page, string status, object[] options)
    {
        if (status != "visible") return new { status, options };
        var grid = Grid(page);
        return new { status, options, overall = Overall(grid), characters = Characters(grid).ToArray() };
    }

    public static HoverTextSources.Tip[] Tips(NStatsScreen page)
    {
        var tips = new HoverTextSources();
        void Add(string field, string key, params string[] sources)
        {
            var entry = Entry(Grid(page), field);
            if (Top(entry) == null || !HoverAccess.CanFocus(entry) || PrivateFields.Read(entry, "_hoverTip") is not HoverTip)
                return;
            tips.Add(English.Entry("stats_screen", key + ".header"), English.Entry("stats_screen", key + ".description")!, sources);
        }
        Add("_playtimeEntry", "TIP_PLAYTIME", "statistics.overall.playtime");
        Add("_winLossEntry", "TIP_WIN_LOSS", "statistics.overall.ascensions");
        return tips.Items;
    }
}
