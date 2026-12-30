using Godot;
using MegaCrit.Sts2.Core.Entities.Cards;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.CardLibrary;
using MegaCrit.Sts2.Core.Saves;

namespace Sts2Agent;

internal sealed class CardLibraryView(NCardLibrary page)
{
    public const string View = "card_library";
    public const string Inspect = "inspect_card_library";

    public NCardLibraryGrid Grid { get; } = page.GetNode<NCardLibraryGrid>("%CardGrid");
    public NSearchBar Search { get; } = page.GetNode<NSearchBar>("%SearchBar");
    public Dictionary<string, NCardPoolFilter> Pools { get; } = new[] {
        "Ironclad", "Silent", "Regent", "Necrobinder", "Defect", "Colorless", "Ancients", "Misc"
    }.Select(name => (name, button: page.GetNode<NCardPoolFilter>($"%{name}Pool")))
        .Where(item => VisibleUi.OnScreen(item.button))
        .ToDictionary(item => item.name.ToLowerInvariant(), item => item.button);

    public Dictionary<string, NButton> Types { get; } = Buttons(page, ["Attack", "Skill", "Power", "Other"], "", "Type");
    public Dictionary<string, NButton> Rarities { get; } = Buttons(page, ["Common", "Uncommon", "Rare", "Other"], "", "Rarity");
    public Dictionary<string, NButton> Costs { get; } = Buttons(page, ["0", "1", "2", "3+", "X"], "Cost", "");
    public Dictionary<string, NButton> Switches { get; } = new()
    {
        ["view_upgrades"] = page.GetNode<NLibraryStatTickbox>("%Upgrades"),
        ["view_stats"] = page.GetNode<NLibraryStatTickbox>("%Stats"),
        ["multiplayer_cards"] = page.GetNode<NLibraryStatTickbox>("%MultiplayerCards")
    };
    public Dictionary<string, NCardViewSortButton> Sorters { get; } = new()
    {
        ["type"] = page.GetNode<NCardViewSortButton>("%CardTypeSorter"),
        ["rarity"] = page.GetNode<NCardViewSortButton>("%RaritySorter"),
        ["cost"] = page.GetNode<NCardViewSortButton>("%CostSorter"),
        ["name"] = page.GetNode<NCardViewSortButton>("%AlphabetSorter")
    };

    private static Dictionary<string, NButton> Buttons(NCardLibrary page, string[] keys, string prefix, string suffix) =>
        keys.ToDictionary(key => key.ToLowerInvariant(), key => page.GetNode<NButton>($"%{prefix}{key}{suffix}"));

    public static bool Checked(NButton button) => button switch
    {
        NCardTypeTickbox type => type.IsTicked,
        NCardCostTickbox cost => cost.IsTicked,
        NTickbox tick => tick.IsTicked,
        _ => throw new InvalidOperationException("Unknown library checkbox.")
    };

    public static string[] Selected(Dictionary<string, NButton> buttons) =>
        buttons.Where(pair => Checked(pair.Value)).Select(pair => pair.Key).ToArray();

    public string? Pool => Pools.FirstOrDefault(pair => pair.Value.IsSelected).Key;
    public bool RaritiesEnabled => Rarities.Values.All(CompendiumView.Clickable);

    public DeckView.Sort Sorting => DeckView.Sorting(((List<SortingOrders>)PrivateFields.Read(page, "_sortingPriority")!)[0]);

    public static bool Ready(NCardLibrary page)
    {
        var grid = page.GetNode<NCardLibraryGrid>("%CardGrid");
        if (!VisibleUi.Shown(grid) || grid.IsAnimatingOut || PrivateFields.Read(grid, "_cardsAnimatingOutForSetCards") is true
            || PrivateFields.Read(page, "_displayCardsShortDelayCancelToken") is CancellationTokenSource { IsCancellationRequested: false }
            || VisibleUi.Text(page, "%CardCountLabel") is not { Length: > 0 }) return false;
        if (!grid.VisibleCards.Any()) return VisibleUi.Text(page, "%NoResultsLabel") is { Length: > 0 };
        return grid.CurrentlyDisplayedCardHolders.Any(holder => holder.Visible)
            && grid.CurrentlyDisplayedCardHolders.All(holder => !holder.Visible || holder.Modulate.A >= 0.999f);
    }

    public static bool HasDetails(NCardLibrary page)
    {
        var grid = page.GetNode<NCardLibraryGrid>("%CardGrid");
        return grid.VisibleCards.Any(card => SelectionInspection.Visibility(grid, card) == ModelVisibility.Visible);
    }

    private Dictionary<string, object?> Card(CardModel model, int index, bool full)
    {
        var visibility = SelectionInspection.Visibility(Grid, model);
        Dictionary<string, object?> card;
        if (visibility == ModelVisibility.Visible)
        {
            card = BrowsedCard.Read(model, index, PileType.None, Grid.IsShowingUpgrades, full, appearance: true);
        }
        else
        {
            // The type plaque remains readable under the blurred portrait.
            bool locked = visibility == ModelVisibility.Locked;
            card = new()
            {
                ["id"] = index, ["status"] = locked ? "locked" : "unknown",
                ["name"] = new LocString(View, locked ? "LOCKED.title" : "UNKNOWN.title").GetRawText(),
                ["energy_cost"] = "?", ["type"] = EnglishCardText.Plain(model.Type.ToLocString().GetFormattedText())
            };
            if (full)
            {
                card["description"] = new LocString(View, locked ? "LOCKED.description" : "UNKNOWN.description").GetRawText();
                card["hover_tips"] = Array.Empty<HoverTipText>();
            }
        }
        // The grid recycles off-screen holders. Match NCardLibraryStats.UpdateStats for all browsable rows.
        if (Grid.ShowStats)
            card["victories"] = SaveManager.Instance.Progress.CardStats.TryGetValue(model.Id, out var stats) ? stats.TimesWon : 0;
        return card;
    }

    public object Read(object options, bool full = false) => new
    {
        status = "visible", options, pools = Pools.Keys, pool = Pool, types = Selected(Types), costs = Selected(Costs),
        rarities = Selected(Rarities), rarities_enabled = RaritiesEnabled, sort = Sorting,
        search = Search.Text, search_language = LocManager.Instance.Language, view_stats = Grid.ShowStats,
        view_upgrades = Grid.IsShowingUpgrades, multiplayer_cards = Checked(Switches["multiplayer_cards"]),
        count = Grid.VisibleCards.Count(),
        cards = EnglishCardText.Read(() => Grid.VisibleCards.Select((model, i) => Card(model, i, full)).ToArray())
    };

    public HoverTextSources.Tip[] Tips()
    {
        var tips = new HoverTextSources();
        void Group<T>(string group, Dictionary<string, T> buttons) where T : NButton
        {
            foreach (var (id, button) in buttons)
            {
                if (!VisibleUi.OnScreen(button) || !HoverAccess.CanFocus(button)) continue;
                LocString? label = button switch
                {
                    NCardPoolFilter pool => pool.Loc, NCardTypeTickbox type => type.Loc,
                    NCardCostTickbox cost => cost.Loc, NCardRarityTickbox rarity => rarity.Loc, _ => null
                };
                if (label != null)
                    tips.Add(null, EnglishCardText.Read(() => EnglishCardText.Plain(label.GetFormattedText())), [$"{View}.{group}.{id}"]);
            }
        }
        Group("pools", Pools);
        Group("types", Types);
        Group("rarities", Rarities);
        Group("costs", Costs);
        return tips.Items;
    }
}
