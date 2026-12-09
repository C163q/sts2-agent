using Godot;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.HoverTips;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.Cards;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Screens;
using MegaCrit.Sts2.Core.Nodes.Screens.ScreenContext;

namespace Sts2Agent;

internal static class CardDetailView
{
    private static readonly EnglishText English = new();

    private static NInspectCardScreen? OpenScreen => NGame.Instance?.InspectCardScreen is { } screen
        && GodotObject.IsInstanceValid(screen) && screen.IsNodeReady() && screen.IsVisibleInTree() ? screen : null;
    public static bool IsOpen => OpenScreen != null;
    public static NInspectCardScreen? Current => OpenScreen is { } screen && !RunUi.Transitioning()
        && ActiveScreenContext.Instance.IsCurrent(screen) ? screen : null;

    public static List<CardModel> Cards(NInspectCardScreen screen) =>
        (List<CardModel>)PrivateFields.Read(screen, "_cards")!;
    public static int Index(NInspectCardScreen screen) => (int)PrivateFields.Read(screen, "_index")!;
    public static CardModel? OriginalCard(NInspectCardScreen screen) => Cards(screen)?.ElementAtOrDefault(Index(screen));

    private static NCard Card(NInspectCardScreen screen) => screen.GetNode<NCard>("Card");
    public static NTickbox Upgrade(NInspectCardScreen screen) => screen.GetNode<NTickbox>("%Upgrade");
    public static NButton Arrow(NInspectCardScreen screen, string direction) =>
        screen.GetNode<NButton>(direction == "previous" ? "LeftArrow" : "RightArrow");
    public static bool Enabled(NClickableControl button) => button.IsEnabled && VisibleUi.OnScreen(button);

    public static bool Ready(NInspectCardScreen screen) => ReferenceEquals(Current, screen) && screen.IsProcessingInput()
        && !RewardInspection.Animating(screen, "_openTween") && !RewardInspection.Animating(screen, "_cardTween")
        && Card(screen) is { Model: not null, Visibility: ModelVisibility.Visible } card
        && VisibleUi.Text(card, "%TitleLabel") != null && Enabled(screen.GetNode<NButton>("Backstop"));

    public static object Read(NInspectCardScreen screen, bool full = false)
    {
        bool ready = Ready(screen);
        var upgrade = Upgrade(screen);
        bool canUpgrade = ready && Enabled(upgrade);
        Dictionary<string, object?>? card = ready ? ReadCard(Card(screen), upgrade.IsTicked, full) : null;
        return new
        {
            status = ready ? "visible" : "not_ready", card,
            view_upgrades = canUpgrade ? upgrade.IsTicked : (bool?)null,
            can_view_upgrades = canUpgrade,
            can_previous = ready && Enabled(Arrow(screen, "previous")),
            can_next = ready && Enabled(Arrow(screen, "next"))
        };
    }

    private static Dictionary<string, object?> ReadCard(NCard card, bool upgraded, bool full)
    {
        var result = CombatObservation.CardFace(card, English);
        if (full)
        {
            var model = card.Model!;
            result["description"] = VisibleUi.Text(card, "%DescriptionLabel") == null ? null
                : EnglishCardText.Read(() => upgraded ? EnglishCardText.Plain(model.GetDescriptionForUpgradePreview())
                    : HoverTipText.DescribeCard(model, card.DisplayingPile));
            result["hover_tips"] = EnglishCardText.Read(() => IHoverTip.RemoveDupes(model.HoverTips)
                .Select(HoverTipText.From).ToArray());
        }
        return result;
    }
}
