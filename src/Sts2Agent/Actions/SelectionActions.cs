using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Nodes.Cards.Holders;

namespace Sts2Agent;

internal static class SelectionActions
{
    public static bool Same(CardSelection selection) => CardSelection.Current is { } current
        && ReferenceEquals(current.Owner, selection.Owner) && ReferenceEquals(current.Key, selection.Key);

    public static async Task Click(CardSelection selection, CardModel model, Func<Task> frame,
        Action<Action>? interact = null)
    {
        if (!selection.CanSelect || !selection.Cards.Contains(model))
            throw new InvalidOperationException("This card cannot be selected.");
        var candidates = selection.Cards;
        var selected = selection.Selected;
        var limits = selection.Limits;
        bool confirmation = selection.Prefs.RequireManualConfirmation;
        bool Unchanged() => Same(selection) && selection.Status == "visible" && !selection.InPreview
            && selection.Cards.SequenceEqual(candidates)
            && selection.Selected.SequenceEqual(selected) && selection.Limits == limits
            && selection.Prefs.RequireManualConfirmation == confirmation;
        NCardHolder? holder = selection.Holders.FirstOrDefault(holder => ReferenceEquals(holder.CardModel, model));
        if (selection.Grid is { } grid && (holder == null || !CardSelection.Clickable(holder)))
            holder = await CardGridInteraction.ScrollTo(grid, model, Array.IndexOf(candidates, model),
                frame, Unchanged, CardSelection.Clickable);
        if (!Unchanged() || !selection.CanSelect || holder == null || !CardSelection.Clickable(holder))
            throw new InvalidOperationException("The candidate is not clickable.");
        // The native holder emits this signal for mouse/controller selection.
        void Press() => holder.EmitSignal(NCardHolder.SignalName.Pressed, holder);
        if (interact == null) Press();
        else interact(Press);
    }
}
