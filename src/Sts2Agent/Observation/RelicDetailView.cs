using Godot;
using MegaCrit.Sts2.Core.Localization;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens.InspectScreens;
using MegaCrit.Sts2.Core.Nodes.Screens.ScreenContext;

namespace Sts2Agent;

internal static class RelicDetailView
{
    public const string Inspect = "inspect_relic_detail";
    public const string View = "relic_detail";
    private static readonly EnglishText English = new();

    private static NInspectRelicScreen? OpenScreen => NGame.Instance?.InspectRelicScreen is { } screen
        && GodotObject.IsInstanceValid(screen) && screen.IsNodeReady() && screen.IsVisibleInTree() ? screen : null;
    public static bool IsOpen => OpenScreen != null;
    public static NInspectRelicScreen? Current => OpenScreen is { } screen && !RunUi.Transitioning()
        && ActiveScreenContext.Instance.IsCurrent(screen) ? screen : null;

    public static bool Clickable(NButton button) => button.IsEnabled && VisibleUi.Browsable(button)
        && button.GetMouseFilterWithOverride() != Control.MouseFilterEnum.Ignore;

    public static IReadOnlyList<RelicModel> Relics(NInspectRelicScreen screen) =>
        (IReadOnlyList<RelicModel>)PrivateFields.Read(screen, "_relics")!;
    public static int Index(NInspectRelicScreen screen) => (int)PrivateFields.Read(screen, "_index")!;
    public static NButton Arrow(NInspectRelicScreen screen, string direction) =>
        screen.GetNode<NButton>(direction == "previous" ? "LeftArrow" : "RightArrow");

    private static string? Placeholder(NInspectRelicScreen screen)
    {
        string? title = VisibleUi.Text(screen, "%RelicName");
        foreach (string prefix in new[] { "LOCKED", "UNDISCOVERED" })
            if (title == EnglishCardText.LocalizedText(new LocString("inspect_relic_screen", prefix + "_TITLE")))
                return prefix;
        return null;
    }

    public static bool Ready(NInspectRelicScreen screen) => ReferenceEquals(Current, screen)
        && !RewardInspection.Animating(screen, "_screenTween") && !RewardInspection.Animating(screen, "_popupTween")
        && VisibleUi.OnScreen(screen.GetNode<NButton>("Backstop"))
        && VisibleUi.Text(screen, "%RelicName") is { Length: > 0 }
        && (VisibleUi.Text(screen, "%Rarity") is { Length: > 0 }
            || Placeholder(screen) != null && VisibleUi.Text(screen, "%RelicDescription") is { Length: > 0 })
        && Relics(screen).ElementAtOrDefault(Index(screen)) != null;

    public static object Read(NInspectRelicScreen screen, bool full = false)
    {
        bool ready = Ready(screen);
        return new
        {
            status = ready ? "visible" : "not_ready",
            relic = ready ? ReadRelic(screen, full) : null,
            can_previous = ready && CardDetailView.Enabled(Arrow(screen, "previous")),
            can_next = ready && CardDetailView.Enabled(Arrow(screen, "next"))
        };
    }

    private static object ReadRelic(NInspectRelicScreen screen, bool full)
    {
        if (VisibleUi.Text(screen, "%Rarity") is not { Length: > 0 } && Placeholder(screen) is { } prefix)
            return new { status = prefix == "LOCKED" ? "locked" : "unknown",
                description = English.Entry("inspect_relic_screen", prefix + "_DESCRIPTION") };

        var model = Relics(screen)[Index(screen)];
        return EnglishRelicText.Read(model, () =>
        {
            var result = new Dictionary<string, object?>
            {
                ["name"] = English.RelicName(model),
                ["rarity"] = model.Rarity.ToString().ToLowerInvariant(),
                ["description"] = VisibleUi.Text(screen, "%RelicDescription") is { Length: > 0 }
                    ? EnglishCardText.Plain(model.DynamicDescription.GetFormattedText()) : null,
                ["flavor"] = VisibleUi.Text(screen, "%FlavorText") is { Length: > 0 }
                    ? EnglishCardText.Plain(model.Flavor.GetFormattedText()) : null
            };
            if (full) result["hover_tips"] = EnglishRelicText.ExtraTips(model).Select(HoverTipText.From).Distinct().ToArray();
            return result;
        });
    }
}
