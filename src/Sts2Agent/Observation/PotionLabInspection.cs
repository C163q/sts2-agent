using Godot;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.HoverTips;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.Potions;
using MegaCrit.Sts2.Core.Nodes.Screens.PotionLab;

namespace Sts2Agent;

internal static class PotionLabInspection
{
    public const string View = "potion_lab";
    private static readonly (string Id, string Path)[] Groups =
        [("common", "%Common"), ("uncommon", "%Uncommon"), ("rare", "%Rare"), ("special", "%Special")];

    private sealed record Entry(int Id, string Category, NLabPotionHolder Holder, NPotion Icon);

    private static IEnumerable<Entry> Entries(NPotionLab page)
    {
        int id = 0;
        foreach (var (category, path) in Groups)
        {
            var group = page.GetNode<NPotionLabCategory>(path);
            foreach (var holder in group.GetNode<GridContainer>("%PotionsContainer").GetChildren().OfType<NLabPotionHolder>())
                yield return new Entry(id++, category, holder, (NPotion)PrivateFields.Read(holder, "_potionNode")!);
        }
    }

    public static bool Ready(NPotionLab page) =>
        PrivateFields.Read(page, "_loadTask") is Task { IsCompletedSuccessfully: true }
        && !RewardInspection.Animating(page, "_screenTween")
        && Groups.All(group => VisibleUi.Browsable(page.GetNode<NPotionLabCategory>(group.Path).GetNode<Control>("Header")))
        && Entries(page).All(item => VisibleUi.Browsable(item.Holder) && VisibleUi.Browsable(item.Icon.Image)
            && item.Icon.Image.Texture != null);

    private static string? Character(NPotion icon)
    {
        if (!VisibleUi.Browsable(icon.Outline)) return null;
        var color = icon.Outline.Modulate;
        foreach (var character in ModelDb.AllCharacters)
        {
            var outline = character.PotionPool.LabOutlineColor;
            if (color.R == outline.R && color.G == outline.G && color.B == outline.B)
                return EnglishCardText.Plain(character.Title.GetFormattedText());
        }
        return null;
    }

    private static Dictionary<string, object?> Read(Entry entry, bool details)
    {
        var value = new Dictionary<string, object?> { ["id"] = entry.Id };
        // The lab keeps a real model behind each silhouette and padlock.
        var visibility = (ModelVisibility)PrivateFields.Read(entry.Holder, "_visibility")!;
        bool hover = details && (entry.Holder.MouseFilter != Control.MouseFilterEnum.Ignore
            || entry.Holder.FocusMode == Control.FocusModeEnum.All);
        if (details)
        {
            value["description"] = null;
            value["hover_tips"] = Array.Empty<HoverTipText>();
        }
        if (visibility == ModelVisibility.Visible)
        {
            value["name"] = EnglishCardText.Plain(entry.Icon.Model.Title.GetFormattedText());
            value["character"] = Character(entry.Icon);
            if (hover)
            {
                var text = PotionInspection.Details(entry.Icon.Model);
                value["description"] = text.description;
                value["hover_tips"] = text.hover_tips;
            }
        }
        else
        {
            string status = visibility switch
            {
                ModelVisibility.NotSeen => "unknown",
                ModelVisibility.Locked => "locked",
                _ => throw new InvalidOperationException("Invalid Potion Lab visibility.")
            };
            value["status"] = status;
            if (hover)
            {
                string key = "POTION_LAB_COLLECTION." + status;
                value["hover_tips"] = new[] { HoverTipText.From(new HoverTip(
                    new LocString("main_menu_ui", key + ".title"), new LocString("main_menu_ui", key + ".description"))) };
            }
        }
        return value;
    }

    public static object Overview(NPotionLab page, string status, object[] options)
    {
        var result = new Dictionary<string, object?> { ["status"] = status, ["options"] = options };
        if (status != "visible") return result;
        return EnglishCardText.Read(() =>
        {
            var entries = Entries(page).ToLookup(item => item.Category);
            foreach (var group in Groups)
                result[group.Id] = entries[group.Id].Select(item => Read(item, false)).ToArray();
            return result;
        });
    }

    public static object Inspect(NPotionLab page, bool full) => EnglishCardText.Read(() => new
    {
        potions = Entries(page).Select(entry =>
        {
            var row = Read(entry, full);
            row["category"] = entry.Category;
            return row;
        }).ToArray()
    });
}
