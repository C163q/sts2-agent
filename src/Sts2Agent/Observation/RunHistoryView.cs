using Godot;
using HarmonyLib;
using MegaCrit.Sts2.addons.mega_text;
using MegaCrit.Sts2.Core.Helpers;
using MegaCrit.Sts2.Core.HoverTips;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Map;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.HoverTips;
using MegaCrit.Sts2.Core.Nodes.Potions;
using MegaCrit.Sts2.Core.Nodes.Screens.GameOverScreen;
using MegaCrit.Sts2.Core.Nodes.Screens.RunHistoryScreen;
using MegaCrit.Sts2.Core.Rooms;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.Runs.History;
using MegaCrit.Sts2.Core.Saves;

namespace Sts2Agent;

internal static class RunHistoryView
{
    public const string View = "run_history";
    public const string Older = "older";
    public const string Newer = "newer";
    private static readonly EnglishText English = new();

    public static void Initialize()
    {
        new Harmony("sts2_agent.history").Patch(AccessTools.Method(typeof(NRunHistory), "RefreshAndSelectRun"),
            finalizer: new HarmonyMethod(typeof(RunHistoryView), nameof(CompleteFailedLoad)));
    }

    private static void CompleteFailedLoad(NRunHistory __instance, ref Task? __result)
    {
        // RitsuLib 0.6.28 suppresses the rethrow after showing the warning. TaskHelper still awaits the result.
        if (__result == null && __instance.GetNode<Control>("%OutOfDateVisual").Visible)
            __result = Task.CompletedTask;
    }

    public static bool OutOfDate(NRunHistory page) => VisibleUi.Shown(page.GetNode<Control>("%OutOfDateVisual"));
    public static int Index(NRunHistory page) => (int)PrivateFields.Read(page, "_index")!;
    public static NRunHistoryPlayerIcon? Selected(NRunHistory page) =>
        PrivateFields.Read(page, "_selectedPlayerIcon") as NRunHistoryPlayerIcon;

    private static IEnumerable<NRunHistoryPlayerIcon> Players(NRunHistory page) =>
        page.GetNode("%PlayerIconContainer").GetChildren().OfType<NRunHistoryPlayerIcon>()
            .Where(icon => VisibleUi.Browsable(icon) && VisibleUi.Browsable(icon.GetNode<Control>("%Icon")));

    public static NRunHistoryPlayerIcon? Player(NRunHistory page, int index) =>
        !OutOfDate(page) && Players(page).ElementAtOrDefault(index) is { } icon && ScrollableButton.Clickable(icon) ? icon : null;

    public static bool Readable(NRunHistory page) => CompendiumView.Status(page) == "visible" && !OutOfDate(page);

    public static bool Ready(NRunHistory page) => !RewardInspection.Animating(page, "_screenTween")
        && (OutOfDate(page) || Selected(page) is { } icon && Players(page).Contains(icon)
            && !RewardInspection.Animating(icon, "_tween") && VisibleUi.BrowsableText(page, "%HpLabel") is { Length: > 0 });

    public static void AddActions(NRunHistory page, List<string> actions)
    {
        if (OutOfDate(page)) return;
        actions.Add("inspect_run_result");
        if (RunResultInspection.HistoryCards(page).Any(ScrollableButton.Clickable)) actions.Add("inspect_card_detail");
        if (RunResultInspection.Relics(page).Any(ScrollableButton.Clickable)) actions.Add(RelicDetailView.Inspect);
    }

    private static object Portrait(NRunHistoryPlayerIcon icon, int index, bool selected, RunHistory history, bool full)
    {
        var character = SaveUtil.CharacterOrDeprecated(icon.Player.Character);
        bool locked = VisibleUi.Browsable(icon.GetNode<Control>("%AchievementLock"));
        var row = new Dictionary<string, object?>
        {
            ["index"] = index, ["character"] = English.Name(character.Title),
            ["selected"] = selected, ["enabled"] = ScrollableButton.Clickable(icon)
        };
        if (locked) row["achievements_locked"] = true;
        if (full)
        {
            HoverTipText[] tips = [];
            if (HoverAccess.CanFocus(icon))
            {
                if (history.Ascension > 0 || locked)
                    tips = [HoverTipText.From(AscensionHelper.GetHoverTip(character, history.Ascension, locked))];
                else if (history.Players.Count > 1 && PrivateFields.Read(icon, "_hoverTips") is List<IHoverTip> native
                    && native.FirstOrDefault() is HoverTip tip)
                {
                    // The second line repeats the character already identified by the portrait.
                    var playerName = EnglishCardText.Plain(tip.Description).Split('\n')[0].Trim();
                    if (playerName.Length > 0) tips = [new HoverTipText(null, playerName)];
                }
            }
            row["hover_tips"] = tips;
        }
        return row;
    }

    private static object Card(NDeckHistoryEntry entry, int index, bool full, HashSet<int> floors)
    {
        var row = new Dictionary<string, object?>
        {
            ["id"] = $"card:{index}", ["name"] = EnglishCardText.Plain(entry.Card.Title),
            ["count"] = PrivateFields.Read(entry, "_amount"), ["enabled"] = ScrollableButton.Clickable(entry)
        };
        if (VisibleUi.Browsable(entry.GetNode<TextureRect>("%Enchantment")) && entry.Card.Enchantment is { } enchantment)
            row["enchantment"] = EnglishCardText.Plain(enchantment.Title.GetFormattedText());
        if (full && HoverAccess.CanFocus(entry))
            row["obtained_on"] = entry.FloorsAddedToDeck.Where(floors.Contains).Distinct().Order().ToArray();
        return row;
    }

    private static object[] Relics(NRunHistory page, bool full, HashSet<int> floors) =>
        RunResultInspection.Relics(page).Select(holder =>
        {
            var model = holder.Relic.Model;
            var row = new Dictionary<string, object?> { ["name"] = English.RelicName(model), ["enabled"] = ScrollableButton.Clickable(holder) };
            if (full && HoverAccess.CanFocus(holder))
            {
                var details = RelicInspection.Details(model, null);
                row["description"] = details.description;
                row["hover_tips"] = details.hover_tips;
                row["obtained_on"] = model.FloorAddedToDeck is int floor && floors.Contains(floor) ? new[] { floor } : Array.Empty<int>();
            }
            return (object)row;
        }).ToArray();

    private static object? Potion(NPotionHolder holder, bool full)
    {
        if (!holder.HasPotion || !VisibleUi.Browsable(holder.Potion)) return null;
        var model = holder.Potion!.Model;
        return full && HoverAccess.CanFocus(holder) ? PotionInspection.Details(model)
            : new { name = English.Name(model.Title) };
    }

    private static object Badge(NBadge badge, bool full)
    {
        var title = (LocString)PrivateFields.Read(badge, "_title")!;
        var row = new Dictionary<string, object?>
        {
            ["name"] = EnglishCardText.Plain(title.GetFormattedText()),
            ["rarity"] = Path.GetFileNameWithoutExtension(badge.GetNode<TextureRect>("%BadgeHolder").Texture.ResourcePath).Replace("badge_", "")
        };
        if (full && HoverAccess.CanFocus(badge))
            row["description"] = EnglishCardText.Plain(((LocString)PrivateFields.Read(badge, "_description")!).GetFormattedText());
        return row;
    }

    private static object FloorDetails(NMapPointHistoryEntry point, MapPointHistoryEntry entry, RunHistoryPlayer player)
    {
        // Populate a detached copy of the native tooltip. Its labels include the game's own choices and reward grouping.
        var tip = NMapPointHistoryHoverTip.Create(point.FloorNum, player.Id, entry);
        try
        {
            tip._Ready();
            string Text(string path) => EnglishCardText.Plain(tip.GetNode<RichTextLabel>(path).Text);
            string[] Lines(string text) => text.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            string[] Rows(string group) => !tip.GetNode<Control>($"%{group}Stats").Visible ? [] :
                tip.GetNode($"%{group}Rows").GetChildren().OfType<RichTextLabel>().Where(row => row.Visible)
                    .SelectMany(row => Lines(EnglishCardText.Plain(row.Text))).ToArray();
            return new { room = Text("%RoomStats"), stats = Text("%PlayerStats"),
                actions = Lines(Text("%CardStats")), rewards = Rows("Reward"), skipped = Rows("Skipped") };
        }
        finally { tip.Free(); }
    }

    private static object Floor(NMapPointHistoryEntry point, RunHistoryPlayer player, bool full)
    {
        var entry = (MapPointHistoryEntry)PrivateFields.Read(point, "_entry")!;
        var room = entry.Rooms.First().RoomType;
        string icon = entry.MapPointType == MapPointType.Ancient ? "ancient" : StringHelper.Slugify(room.ToString()).ToLowerInvariant();
        if (entry.MapPointType == MapPointType.Unknown && room != RoomType.Event) icon = "unknown_" + icon;
        var row = new Dictionary<string, object?> { ["floor"] = point.FloorNum, ["icon"] = icon };
        if (VisibleUi.Browsable(point.GetNode<TextureRect>("%QuestIcon"))) row["marked"] = true;
        if (full && HoverAccess.CanFocus(point)) row["details"] = FloorDetails(point, entry, player);
        return row;
    }

    private static string? Outcome(NRunHistory page)
    {
        var label = page.GetNode<RichTextLabel>("%DeathQuoteLabel");
        if (!VisibleUi.Browsable(label) || string.IsNullOrWhiteSpace(label.GetParsedText())) return null;
        var color = label.GetThemeColor(ThemeConstants.RichTextLabel.DefaultColor);
        return color.IsEqualApprox(StsColors.green) ? "run_won" : color.IsEqualApprox(StsColors.red) ? "run_lost" : null;
    }

    private static string? Header(Node section, string header, string categories)
    {
        if (VisibleUi.BrowsableText(section, "Header") is not { Length: > 0 }) return null;
        string title = ((LocString)PrivateFields.Read(section, header)!).GetFormattedText();
        string counts = ((LocString)PrivateFields.Read(section, categories)!).GetFormattedText().Trim(',');
        return EnglishCardText.Plain($"{title} {counts}");
    }

    public static object Read(NRunHistory page, string status, object options, bool full = false)
    {
        if (status != "visible") return new { status, options };
        // A failed load leaves the previous run's nodes mounted behind the warning.
        if (OutOfDate(page)) return new { status, options, out_of_date = true };
        var history = (RunHistory)PrivateFields.Read(page, "_history")!;
        var selected = Selected(page)!;
        var acts = VisibleUi.Descendants<NActHistoryEntry>(page).Where(VisibleUi.Browsable).ToArray();
        var points = acts.Select(act => act.Entries.Where(point => VisibleUi.Browsable(point)
            && VisibleUi.Browsable(point.GetNode<TextureRect>("%Icon"))).ToArray()).ToArray();
        var floors = points.SelectMany(group => group).Select(point => point.FloorNum).ToHashSet();
        string? Label(string path) => RunResultInspection.Text(page.GetNode<CanvasItem>(path));
        return EnglishEventText.Read(() => new
        {
            status, options, date = Label("%DateLabel"), duration = Label("%RunTimeLabel"),
            seed = Label("%SeedLabel") != null ? history.Seed : null, build = Label("%BuildLabel"),
            mode = Label("%GameModeLabel"), outcome = Outcome(page), quote = Label("%DeathQuoteLabel"),
            floor = int.Parse(Label("%FloorNumLabel")!), hp = Label("%HpLabel"), gold = int.Parse(Label("%GoldLabel")!),
            ascension = int.TryParse(VisibleUi.BrowsableText(selected, "%AscensionLabel"), out var level) ? level : (int?)null,
            players = Players(page).Select((icon, i) => Portrait(icon, i, icon == selected, history, full)).ToArray(),
            acts = acts.Select((act, index) => new
            {
                name = English.Name((LocString)PrivateFields.Read(act, "_actName")!),
                floors = points[index].Select(point => Floor(point, selected.Player, full)).ToArray()
            }).ToArray(),
            badges = VisibleUi.Descendants<NBadge>(page).Where(VisibleUi.Browsable).Select(b => Badge(b, full)).ToArray(),
            potions = page.GetNode("%PotionHolders").GetChildren().OfType<NPotionHolder>().Where(VisibleUi.Browsable)
                .Select(holder => Potion(holder, full)).ToArray(),
            deck_header = Header(page.GetNode("%DeckHistory"), "_deckHeader", "_cardCategories"),
            cards = RunResultInspection.HistoryCards(page).Select((entry, i) => Card(entry, i, full, floors)).ToArray(),
            relics_header = Header(page.GetNode("%RelicHistory"), "_relicHeader", "_relicCategories"),
            relics = Relics(page, full, floors)
        });
    }
}
