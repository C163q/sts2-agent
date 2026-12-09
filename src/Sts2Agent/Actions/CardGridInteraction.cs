using Godot;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.Cards;
using MegaCrit.Sts2.Core.Nodes.Cards.Holders;

namespace Sts2Agent;

internal static class CardGridInteraction
{
    public static async Task<NCardHolder?> ScrollTo(NCardGrid grid, CardModel model, int index,
        Func<Task> frame, Func<bool> unchanged, Func<NCardHolder, bool> clickable)
    {
        int columns = (int)HarmonyLib.AccessTools.Property(grid.GetType(), "Columns").GetValue(grid)!;
        var size = (Vector2)PrivateFields.Read(grid, "_cardSize")!;
        float padding = (float)HarmonyLib.AccessTools.Property(grid.GetType(), "CardPadding").GetValue(grid)!;
        grid.SetScrollPosition(-(index / columns) * (size.Y + padding));
        for (int i = 0; i < 10; i++)
        {
            // Direct scrolling bypasses the native drag-update allocation.
            HarmonyLib.AccessTools.Method(grid.GetType(), "AllocateCardHolders").Invoke(grid, null);
            await frame();
            if (!unchanged()) return null;
            if (grid.GetCardHolder(model) is { } holder && clickable(holder)) return holder;
        }
        return null;
    }
}
