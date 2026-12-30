using Godot;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.Relics;
using MegaCrit.Sts2.Core.Nodes.Screens.RelicCollection;

namespace Sts2Agent;

internal static class RelicCollectionInspection
{
    public const string View = "relic_collection";
    private static readonly EnglishText English = new();
    private static readonly string[] Groups = ["Starter", "Common", "Uncommon", "Rare", "Shop", "Ancient", "Event"];

    private sealed record Entry(int Id, string Category, NRelicCollectionEntry Button, string? Ancient, int? Row);

    private static string AncientName(NRelicCollectionCategory group)
    {
        var header = group.GetNode<RichTextLabel>("%Header");
        // Native headings can draw text beyond a zero-width label.
        if (!VisibleUi.Shown(header)) return "???";
        string displayed = header.GetParsedText().Trim();
        foreach (var ancient in ModelDb.Acts.SelectMany(act => act.AllAncients).Concat(ModelDb.AllSharedAncients).Distinct())
        {
            var title = new LocString("relic_collection", "ANCIENT_SUBCATEGORY");
            title.Add("Ancient", ancient.Title);
            if (EnglishCardText.Plain(title.GetFormattedText()) == displayed)
                return English.Name(ancient.Title) ?? "???";
        }
        return "???";
    }

    private static IEnumerable<Entry> Entries(NRelicCollection page)
    {
        int id = 0;
        foreach (string name in Groups)
        {
            var section = page.GetNode<NRelicCollectionCategory>("%" + name);
            NRelicCollectionCategory[] groups = name is "Starter" or "Ancient"
                ? section.GetChildren().OfType<NRelicCollectionCategory>().Where(g => !g.IsQueuedForDeletion()).ToArray()
                : [section];
            for (int row = 0; row < groups.Length; row++)
            {
                var group = groups[row];
                if (!VisibleUi.Shown(group)) continue;
                string? ancient = name == "Ancient" ? AncientName(group) : null;
                foreach (var button in group.GetNode<GridContainer>("%RelicsContainer").GetChildren().OfType<NRelicCollectionEntry>())
                    if (VisibleUi.Browsable(button) && PrivateFields.Read(button, "_relicNode") is Control icon
                        && VisibleUi.Browsable(icon is NRelic relic ? relic.Icon : icon))
                        yield return new(id++, name.ToLowerInvariant(), button, ancient, name == "Starter" ? row : null);
            }
        }
    }

    public static bool Ready(NRelicCollection page) =>
        PrivateFields.Read(page, "_loadTask") is Task { IsCompletedSuccessfully: true }
        && !RewardInspection.Animating(page, "_screenTween")
        && Groups.All(name => VisibleUi.Shown(page.GetNode<NRelicCollectionCategory>("%" + name)))
        && VisibleUi.OnScreen(page.GetNode<Control>("%ScreenContents"));

    public static bool CanInspect(NRelicCollection page) => Entries(page).Any(entry => ScrollableButton.Clickable(entry.Button));

    public static NRelicCollectionEntry? Button(NRelicCollection page, int id) =>
        Entries(page).ElementAtOrDefault(id)?.Button;

    private static Dictionary<string, object?> Read(Entry entry, bool details)
    {
        var button = entry.Button;
        var value = new Dictionary<string, object?> { ["id"] = entry.Id };
        if (entry.Ancient != null) value["ancient"] = entry.Ancient;
        if (entry.Row != null) value["row"] = entry.Row;
        bool hover = details && (button.MouseFilter != Control.MouseFilterEnum.Ignore || button.FocusMode == Control.FocusModeEnum.All);
        if (details)
        {
            value["description"] = null;
            value["hover_tips"] = Array.Empty<HoverTipText>();
        }
        if (button.ModelVisibility == ModelVisibility.Visible)
        {
            value["name"] = English.RelicName(button.relic);
            if (PrivateFields.Read(button, "_relicNode") is NRelic icon && VisibleUi.Browsable(icon.Outline))
            {
                var color = icon.Outline.SelfModulate;
                foreach (var character in ModelDb.AllCharacters)
                {
                    var outline = character.RelicPool.LabOutlineColor;
                    if (color.R == outline.R && color.G == outline.G && color.B == outline.B)
                    {
                        value["character"] = English.Name(character.Title);
                        break;
                    }
                }
            }
            if (hover)
            {
                var text = RelicInspection.Details(button.relic, null);
                value["description"] = text.description;
                value["hover_tips"] = text.hover_tips;
            }
        }
        else CompendiumView.Concealed(value, button.ModelVisibility, hover, "COMPENDIUM_RELIC_COLLECTION");
        return value;
    }

    public static object Overview(NRelicCollection page, string status, object[] options)
    {
        var result = new Dictionary<string, object?> { ["status"] = status, ["options"] = options };
        if (status != "visible") return result;
        var entries = Entries(page).ToLookup(item => item.Category);
        foreach (string name in Groups.Select(key => key.ToLowerInvariant()))
            result[name] = entries[name].Select(item => Read(item, false)).ToArray();
        return result;
    }

    public static object Inspect(NRelicCollection page, bool full) => new
    {
        relics = Entries(page).Select(entry =>
        {
            var row = Read(entry, full);
            row["category"] = entry.Category;
            return row;
        }).ToArray()
    };
}
