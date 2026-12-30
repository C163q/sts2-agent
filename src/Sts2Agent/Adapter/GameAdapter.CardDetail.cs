using System.Text.Json;
using Godot;
using MegaCrit.Sts2.Core.Entities.Merchant;
using MegaCrit.Sts2.Core.Entities.UI;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.Cards;
using MegaCrit.Sts2.Core.Nodes.Cards.Holders;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Nodes.Screens;
using MegaCrit.Sts2.Core.Nodes.Screens.CardLibrary;
using MegaCrit.Sts2.Core.Nodes.Screens.RunHistoryScreen;
using MegaCrit.Sts2.Core.Nodes.Screens.Shops;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private static bool DetailHolder(NCardHolder holder) => CardSelection.Clickable(holder)
        && holder.CardNode!.Visibility == ModelVisibility.Visible && CardDetailView.Enabled(holder.Hitbox);

    private static bool DetailSelection(CardSelection? selection) => selection is { Status: "visible", Supported: true }
        && (selection.Kind == "bundle" ? selection.InPreview : !selection.InPreview)
        && (selection.Kind is "reward" or "choose_one" or "bundle" || selection.Grid != null)
        && (selection.Kind == "view_cards" || selection.Grid == null || NControllerManager.Instance?.IsUsingDirectionalNavigation != true)
        && selection.Grid?.IsAnimatingOut != true
        && !RewardInspection.Animating(selection.Owner, "_cardTween");

    private static bool DetailShopItem(NMerchantSlot? slot) => slot != null && ShopInspection.DisplayedSlot(slot)
        && CardDetailView.Enabled(slot.Hitbox) && slot.Hitbox.GetMouseFilterWithOverride() != Control.MouseFilterEnum.Ignore;

    private bool DetailHistory(RunResultInspection.Context? ending) => ending is { Phase: "history" }
        && runResultInspection.InspectionUnavailableReason(ending) == null && RunResultInspection.DisplayComplete(ending);

    private bool CanOpenCardDetail(CardSelection? selection, RunResultInspection.Context? ending)
    {
        if (CardDetailView.IsOpen) return false;
        if (CompendiumView.Current is NRunHistory history)
            return RunHistoryView.Readable(history)
                && RunResultInspection.HistoryCards(history).Any(ScrollableButton.Clickable);
        if (CompendiumView.Current is NCardLibrary library)
            return CompendiumView.Status(library) == "visible" && CardLibraryView.HasDetails(library);
        if (!RunManager.Instance.IsSingleplayerOrFakeMultiplayer) return false;
        if (ending != null) return DetailHistory(ending)
            && RunResultInspection.HistoryCards(ending.Root).Any(CardDetailView.Enabled);
        if (DeckView.Current is { } deck && CardView.Ready(deck))
            return DeckView.Grid(deck).CurrentlyDisplayedCardHolders.Any(DetailHolder);
        if (DetailSelection(selection)) return selection!.Holders.Any(DetailHolder);
        return ShopInspection.Current is { } shop && shop.Inventory.IsOpen && ShopInspection.Ready(shop)
            && shop.Inventory.GetAllSlots().OfType<NMerchantCard>().Any(DetailShopItem);
    }

    private async Task<CardModel?> OpenCardDetail(CardDetailOptions options, Action interact)
    {
        if (CompendiumView.Current is NCardLibrary library)
        {
            var libraryGrid = library.GetNode<NCardLibraryGrid>("%CardGrid");
            var cards = libraryGrid.VisibleCards.ToArray();
            if (!int.TryParse(options.CardId, out int index) || index < 0 || index >= cards.Length) return null;
            return await OpenGridDetail(libraryGrid, cards[index], index,
                () => ReferenceEquals(CompendiumView.Current, library) && CompendiumView.Status(library) == "visible"
                    && libraryGrid.VisibleCards.SequenceEqual(cards), interact, holder => PressDetail(holder, alt: true));
        }
        if (CompendiumView.Current is NRunHistory history)
        {
            if (options.CardId?.StartsWith("card:", StringComparison.Ordinal) != true
                || !int.TryParse(options.CardId.AsSpan(5), out int index)
                || RunResultInspection.HistoryCards(history).ElementAtOrDefault(index) is not { } entry
                || !ScrollableButton.Clickable(entry)) return null;
            interact();
            if (!await ScrollableButton.Reveal(entry, ObservationFrame) || !ReferenceEquals(CompendiumView.Current, history)
                || !RunHistoryView.Readable(history)
                || !ReferenceEquals(RunResultInspection.HistoryCards(history).ElementAtOrDefault(index), entry)
                || !ScrollableButton.Clickable(entry)) return null;
            entry.ForceClick();
            return entry.Card;
        }
        if (options.ItemId is int itemId)
        {
            if (ShopInspection.Current is not { } shop || !shop.Inventory.IsOpen || !ShopInspection.Ready(shop)
                || shopInspection.Find(shop, itemId) is not NMerchantCard slot || !DetailShopItem(slot)) return null;
            var model = ((MerchantCardEntry)slot.Entry).CreationResult!.Card;
            interact();
            slot.Call(NMerchantCard.MethodName.OnPreview);
            return model;
        }
        if (options.CardId!.StartsWith("card:", StringComparison.Ordinal))
        {
            if (runResultInspection.Current is not { } ending || !DetailHistory(ending)
                || !int.TryParse(options.CardId.AsSpan(5), out int index)
                || RunResultInspection.HistoryCards(ending.Root).ElementAtOrDefault(index) is not { } entry
                || !CardDetailView.Enabled(entry)) return null;
            interact();
            entry.ForceClick();
            return entry.Card;
        }
        if (DeckView.Current is { } deck && CardView.Ready(deck))
        {
            var cards = DeckView.Cards(deck);
            int index = Array.FindIndex(cards, card => deckInspection.CardId(card) == options.CardId);
            return index < 0 ? null : await OpenGridDetail(DeckView.Grid(deck), cards[index], index,
                () => CardView.Ready(deck) && DeckView.Cards(deck).SequenceEqual(cards), interact,
                holder => PressDetail(holder, alt: true));
        }
        var selection = CardSelection.Current;
        if (!DetailSelection(selection) || !int.TryParse(options.CardId, out int cardId)) return null;
        bool alt = selection!.Kind is not ("bundle" or "view_cards");
        if (selection.Grid is { } grid)
        {
            var cards = selection.Cards;
            int index = Array.FindIndex(cards, card => observation.CardId(card) == cardId);
            return index < 0 ? null : await OpenGridDetail(grid, cards[index], index,
                () => SelectionActions.Same(selection) && DetailSelection(selection)
                    && selection.Cards.SequenceEqual(cards), interact, holder =>
                {
                    if (selection.Kind == "combat_pile")
                    {
                        // v0.111.1 updates only the displayed grid; its inherited right-click handler passes an empty list.
                        var displayed = cards.Where(model => SelectionInspection.Identified(grid, model,
                            grid.GetCardHolder(model)?.CardNode)).ToList();
                        NGame.Instance!.GetInspectCardScreen().Open(displayed, displayed.IndexOf(cards[index]), grid.IsShowingUpgrades);
                    }
                    else PressDetail(holder, alt);
                });
        }
        var holder = selection.Holders.FirstOrDefault(holder => DetailHolder(holder)
            && observation.CardId(holder.CardNode!.Model!) == cardId);
        if (holder == null) return null;
        interact();
        PressDetail(holder, alt);
        return alt && selection.Kind == "choose_one" ? holder.CardModel : holder.CardNode!.Model;
    }

    private async Task<CardModel?> OpenGridDetail(NCardGrid grid, CardModel model, int index,
        Func<bool> unchanged, Action interact, Action<NCardHolder> press)
    {
        var holder = (NCardHolder?)grid.GetCardHolder(model);
        if (!SelectionInspection.Identified(grid, model, holder?.CardNode)) return null;
        bool upgrades = grid.IsShowingUpgrades;
        bool SameView() => unchanged() && grid.IsShowingUpgrades == upgrades;
        interact();
        if (holder == null || !DetailHolder(holder))
            holder = await CardGridInteraction.ScrollTo(grid, model, index, ObservationFrame, SameView, DetailHolder);
        if (holder == null || !SameView() || !DetailHolder(holder)) return null;
        press(holder);
        return model;
    }

    private static void PressDetail(NCardHolder holder, bool alt) =>
        holder.EmitSignal(alt ? NCardHolder.SignalName.AltPressed : NCardHolder.SignalName.Pressed, holder);

    private async Task<string> InspectCardDetail(Request request, JsonElement before)
    {
        string Reject(string message, bool? unchanged = true) => ResponseBuilder.Error(request.Id,
            "illegal_action", message, publicMessage: true, uiUnchanged: unchanged);
        CardDetailOptions options;
        try { options = CardDetailOptions.Parse(request.Arguments); }
        catch (JsonException)
        {
            return ResponseBuilder.Error(request.Id, "invalid_request",
                "Supply at most one of card_id, item_id, view_upgrades or direction.", publicMessage: true, uiUnchanged: true);
        }
        if (options.ChangesView && request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Read the current page before changing card details.");
        if (options.Opens)
        {
            if (CardDetailView.IsOpen) return Reject("Close the current card detail with close_card_view first.");
            if (!CanOpenCardDetail(CardSelection.Current, runResultInspection.Current))
                return Reject("No card detail entry is available on the current page.");
            bool interacted = false;
            void Interact() { interacted = true; UiChanged(); }
            if (await OpenCardDetail(options, Interact) is not { } opened)
                return Reject("The requested card has no available detail entry. Use an ID from the exposed page.",
                    unchanged: !interacted);
            if (CardDetailView.Current is not { } screen
                || !ReferenceEquals(CardDetailView.OriginalCard(screen), opened))
                return Reject("The requested card detail did not open. Read the current page before continuing.", null);
            return await ReadChangedDetail(request, screen);
        }
        if (CardDetailView.Current is not { } current)
            return Reject("No native card detail is open. Open a card detail from the current page first.");
        if (!CardDetailView.Ready(current)) return Reject("Wait for the card detail page to finish updating.");
        if (options.ViewUpgrades is bool upgrades)
        {
            var upgrade = CardDetailView.Upgrade(current);
            if (!CardDetailView.Enabled(upgrade)) return Reject("This card has no available upgrade checkbox.");
            if (upgrade.IsTicked != upgrades)
            {
                UiChanged();
                upgrade.ForceClick();
                return await ReadChangedDetail(request, current, expectedUpgrades: upgrades);
            }
        }
        else if (options.Direction is { } direction)
        {
            var arrow = CardDetailView.Arrow(current, direction);
            if (!CardDetailView.Enabled(arrow)) return Reject($"There is no {direction} card on this detail page.");
            int index = CardDetailView.Index(current) + (direction == "next" ? 1 : -1);
            UiChanged();
            arrow.ForceClick();
            return await ReadChangedDetail(request, current, expectedIndex: index);
        }
        return CardDetailSuccess(request, before, current);
    }

    private async Task<string> ReadChangedDetail(Request request, NInspectCardScreen screen,
        int? expectedIndex = null, bool? expectedUpgrades = null)
    {
        var cards = CardDetailView.Cards(screen);
        int index = expectedIndex ?? CardDetailView.Index(screen);
        bool upgrades = expectedUpgrades ?? CardDetailView.Upgrade(screen).IsTicked;
        using var settled = JsonDocument.Parse(await SettledObservation());
        if (!ReferenceEquals(CardDetailView.Current, screen) || !ReferenceEquals(CardDetailView.Cards(screen), cards)
            || CardDetailView.Index(screen) != index || CardDetailView.Upgrade(screen).IsTicked != upgrades)
            return ResponseBuilder.Error(request.Id, "illegal_action", "The card detail changed. Read the current page before continuing.",
                publicMessage: true);
        return CardDetailSuccess(request, settled.RootElement, screen);
    }

    private string CardDetailSuccess(Request request, JsonElement state, NInspectCardScreen screen) =>
        InspectionSuccess(request, state, new { card_detail = CardDetailView.Read(screen, full: true),
            available_actions = state.GetProperty("available_actions") });
}
