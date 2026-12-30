using System.Text.Json;
using Godot;
using MegaCrit.Sts2.Core.Entities.Merchant;
using MegaCrit.Sts2.Core.Helpers;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;
using MegaCrit.Sts2.Core.Nodes.Relics;
using MegaCrit.Sts2.Core.Nodes.Screens.RelicCollection;
using MegaCrit.Sts2.Core.Nodes.Screens.Shops;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private bool CanOpenRelicDetail(RunResultInspection.Context? ending)
    {
        if (!RunManager.Instance.IsSingleplayerOrFakeMultiplayer || CardDetailView.IsOpen || RelicDetailView.IsOpen)
            return false;
        if (ending?.Phase == "history")
            return DetailHistory(ending) && RunResultInspection.Relics(ending.Root).Any(RelicDetailView.Clickable);
        return RelicInspection.VisibleHolders()?.Any(RelicDetailView.Clickable) == true
            || ShopInspection.Current is { } shop && shop.Inventory.IsOpen && ShopInspection.Ready(shop)
                && shop.Inventory.GetAllSlots().OfType<NMerchantRelic>().Any(DetailShopItem);
    }

    private NButton? RelicEntry(string key, int id)
    {
        if (CompendiumView.Current is { } book)
            return key == "relic_id" && book is NRelicCollection page && CompendiumView.Status(page) == "visible"
                ? RelicCollectionInspection.Button(page, id) : null;
        if (key != "relic_index" || !RunManager.Instance.IsSingleplayerOrFakeMultiplayer) return null;
        if (runResultInspection.Current is { Phase: "history" } ending)
            return DetailHistory(ending) ? RunResultInspection.Relics(ending.Root).ElementAtOrDefault(id) : null;
        return RelicInspection.VisibleHolders()?.ElementAtOrDefault(id);
    }

    private static async Task<bool> RevealRelic(NButton button)
    {
        if (VisibleUi.OnScreen(button)) return true;
        for (Node? parent = button.GetParent(); parent != null; parent = parent.GetParent())
        {
            if (parent is not NScrollableContainer scroll || PrivateFields.Read(scroll, "_content") is not Control content
                || !content.IsAncestorOf(button)) continue;
            var viewport = content.GetParent<Control>();
            float distance = (viewport.GetGlobalTransform().AffineInverse() * button.GetGlobalRect().GetCenter()).Y
                - viewport.Size.Y / 2;
            // Feed a single native pan gesture, then wait for the scroll animation to reveal the button.
            using var pan = new InputEventPanGesture { Delta = Vector2.Down };
            pan.Delta *= distance / -ScrollHelper.GetDragForScrollEvent(pan);
            scroll.Call(NScrollableContainer.MethodName.ProcessScrollEvent, pan);
            var deadline = DateTime.UtcNow.AddSeconds(1);
            do
            {
                await ObservationFrame();
                if (!GodotObject.IsInstanceValid(button) || !VisibleUi.Browsable(button)) return false;
                if (VisibleUi.OnScreen(button)) return true;
            } while (DateTime.UtcNow < deadline);
            break;
        }
        return false;
    }

    private async Task<RelicModel?> OpenRelicDetail(string key, int id, Action interact)
    {
        if (key == "item_id")
        {
            if (CompendiumView.Current != null || !RunManager.Instance.IsSingleplayerOrFakeMultiplayer
                || ShopInspection.Current is not { } shop || !shop.Inventory.IsOpen || !ShopInspection.Ready(shop)
                || shopInspection.Find(shop, id) is not NMerchantRelic slot || !DetailShopItem(slot)) return null;
            var model = ((MerchantRelicEntry)slot.Entry).Model;
            interact();
            slot.Call(NMerchantRelic.MethodName.OnPreview);
            return model;
        }
        if (RelicEntry(key, id) is not { } button || !RelicDetailView.Clickable(button)) return null;
        interact();
        if (!await RevealRelic(button) || !ReferenceEquals(RelicEntry(key, id), button) || !RelicDetailView.Clickable(button)) return null;
        var expected = button switch
        {
            NRelicCollectionEntry entry => entry.relic,
            NRelicInventoryHolder inventory => inventory.Relic.Model,
            NRelicBasicHolder history => history.Relic.Model,
            _ => throw new InvalidOperationException("Unknown relic source.")
        };
        button.ForceClick();
        return expected;
    }

    private async Task<string> InspectRelicDetail(Request request, JsonElement before)
    {
        string Reject(string message, bool? unchanged = true) => ResponseBuilder.Error(request.Id,
            "illegal_action", message, publicMessage: true, uiUnchanged: unchanged);
        var args = request.Arguments?.EnumerateObject().ToArray() ?? [];
        string? key = args.Length == 1 ? args[0].Name : null;
        var value = args.Length == 1 ? args[0].Value : default;
        int id = -1;
        if (args.Length > 1 || !(key switch
        {
            null => true,
            "direction" => value.ValueKind == JsonValueKind.String && value.GetString() is "previous" or "next",
            "close" => value.ValueKind == JsonValueKind.True,
            "relic_id" or "relic_index" or "item_id" => value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out id) && id >= 0,
            _ => false
        }))
            return FileMailbox.RejectedBeforeSubmission(request.Id, "invalid_request", "Supply one relic detail control or none.");
        if (key != null && request.ExpectedState != before.GetProperty("snapshot_id").GetString())
            return FileMailbox.Error(request.Id, "stale_state", "Read the current page before changing relic details.");

        var screen = RelicDetailView.Current;
        int expectedIndex;
        if (id >= 0)
        {
            if (RelicDetailView.IsOpen || !before.GetProperty("available_actions").EnumerateArray()
                .Any(action => action.GetString() == RelicDetailView.Inspect)) return Reject("No relic detail entry is available.");
            bool interacted = false;
            var model = await OpenRelicDetail(key!, id, () => { interacted = true; UiChanged(); });
            if (model == null) return Reject("Use an available relic on this page.", !interacted);
            screen = RelicDetailView.Current;
            if (screen == null || !ReferenceEquals(RelicDetailView.Relics(screen).ElementAtOrDefault(RelicDetailView.Index(screen)), model))
                return Reject("The requested relic detail did not open.", null);
            expectedIndex = RelicDetailView.Index(screen);
        }
        else
        {
            if (screen == null || !RelicDetailView.Ready(screen)) return Reject("No ready relic detail is open.");
            if (key == null) return RelicDetailSuccess(request, before);
            if (key == "close")
            {
                UiChanged();
                screen.Close();
                string after = await SettledObservation();
                return RelicDetailView.IsOpen ? Reject("The relic detail is still open.", null) : Success(request, after);
            }
            string direction = value.GetString()!;
            var arrow = RelicDetailView.Arrow(screen, direction);
            if (!CardDetailView.Enabled(arrow)) return Reject($"There is no {direction} relic.");
            expectedIndex = RelicDetailView.Index(screen) + (direction == "next" ? 1 : -1);
            UiChanged();
            arrow.ForceClick();
        }
        var list = RelicDetailView.Relics(screen);
        using var settled = JsonDocument.Parse(await SettledObservation());
        if (!ReferenceEquals(RelicDetailView.Current, screen) || !ReferenceEquals(list, RelicDetailView.Relics(screen))
            || RelicDetailView.Index(screen) != expectedIndex || !RelicDetailView.Ready(screen))
            return Reject("The relic detail changed. Read the current page before continuing.", null);
        return RelicDetailSuccess(request, settled.RootElement);
    }

    private string RelicDetailSuccess(Request request, JsonElement state) =>
        InspectionSuccess(request, state, new { relic_detail = RelicDetailView.Read(RelicDetailView.Current!, full: true),
            available_actions = state.GetProperty("available_actions") });
}
