using System.Text.Json;
using MegaCrit.Sts2.Core.Nodes.Screens.CardLibrary;

namespace Sts2Agent;

internal sealed partial class GameAdapter
{
    private async Task<string> InspectCardLibrary(Request request, JsonElement before)
    {
        bool interacted = false;
        string Reject(string message, string code = "illegal_action") =>
            ResponseBuilder.Error(request.Id, code, message, publicMessage: true, uiUnchanged: !interacted);
        if (CompendiumView.Current is not NCardLibrary page || CompendiumView.Status(page) != "visible")
            return Reject("Open the Card Library first.");
        var view = new CardLibraryView(page);
        if (request.Arguments is { } args && args.EnumerateObject().Any())
        {
            var controls = new CardLibraryControls(view);
            try { controls.Parse(args); }
            catch (Exception error) when (error is JsonException or InvalidOperationException)
            {
                return Reject("Invalid Card Library controls.", "invalid_request");
            }
            if (request.ExpectedState != before.GetProperty("snapshot_id").GetString())
                return FileMailbox.Error(request.Id, "stale_state", "Observe the Card Library before changing its controls.");
            if (controls.Unavailable() is { } reason) return Reject(reason);
            interacted = true;
            UiChanged();
            if (!controls.Apply()) return Reject("The Card Library controls changed. Read the page again.");
            // DisplayCards yields before replacing the virtualized grid.
            await ObservationFrame();
            await WaitUntil(() => !ReferenceEquals(CompendiumView.Current, page) || CompendiumView.Status(page) != "not_ready");
            if (!ReferenceEquals(CompendiumView.Current, page) || CompendiumView.Status(page) != "visible" || !controls.Matches())
                return Reject("The Card Library changed while updating. Read the page again.");
            before = Capture().State;
        }
        return InspectionSuccess(request, before, new
        {
            card_library = view.Read(before.GetProperty(CardLibraryView.View).GetProperty("options"), full: true),
            available_actions = before.GetProperty("available_actions")
        });
    }
}
