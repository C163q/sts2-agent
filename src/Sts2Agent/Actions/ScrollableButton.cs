using Godot;
using MegaCrit.Sts2.Core.Helpers;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;

namespace Sts2Agent;

internal static class ScrollableButton
{
    public static bool Clickable(NButton button) => button.IsEnabled && VisibleUi.Browsable(button)
        && button.GetMouseFilterWithOverride() != Control.MouseFilterEnum.Ignore;

    public static async Task<bool> Reveal(NButton button, Func<Task> frame)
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
                await frame();
                if (!GodotObject.IsInstanceValid(button) || !VisibleUi.Browsable(button)) return false;
                if (VisibleUi.OnScreen(button)) return true;
            } while (DateTime.UtcNow < deadline);
            break;
        }
        return false;
    }
}
