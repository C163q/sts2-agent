using MegaCrit.Sts2.Core.Combat;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Rooms;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal static class ObservationContext
{
    public static string Scene(RunResultInspection.Context? ending, EpilogueInspection.Context? epilogue) =>
        ending is { FromMainMenu: false } ? "run_result"
        : NGame.Instance?.MainMenu != null ? "main_menu"
        : epilogue != null ? "epilogue" : CombatManager.Instance.IsInProgress ? "combat"
        : RewardInspection.Current != null ? "rewards"
        : RestSiteInspection.Current != null ? "rest_site"
        : TreasureInspection.Current != null ? "treasure"
        : AncientInspection.Current != null ? "ancient"
        : ShopInspection.Current != null ? "shop"
        : EventInspection.Current != null ? "event"
        : RunManager.Instance.DebugOnlyGetState()?.CurrentRoom is MapRoom ? "map"
        : "unrecognized";

    public static string Visibility(string scene, object? map,
        EpilogueInspection.Context? epilogue, RunResultInspection.Context? ending)
    {
        string status = scene == "combat" ? CombatObservation.Status() : "not_applicable";
        if (scene == "unrecognized" && RunUi.NonCombatVisible()) status = "visible";
        if (scene == "rewards") status = RewardInspection.Exposed(RewardInspection.Current!) ? "visible" : "covered";
        if (scene == "rest_site") status = RestSiteInspection.Exposed(RestSiteInspection.Current!) ? "visible" : "covered";
        if (scene == "treasure") status = TreasureInspection.Exposed(TreasureInspection.Current!) ? "visible" : "covered";
        if (scene == "shop") status = ShopInspection.Exposed(ShopInspection.Current!) ? "visible" : "covered";
        if (scene == "ancient") status = AncientInspection.Exposed(AncientInspection.Current!) ? "visible" : "covered";
        if (scene == "event") status = EventInspection.Exposed(EventInspection.Current!) ? "visible" : "covered";
        if (DivinationInspection.Current is { } board && DivinationInspection.Exposed(board)) status = "visible";
        if (EventConfirmation.Current is { } dialog && EventConfirmation.Exposed(dialog)) status = "visible";
        if (map != null) status = "covered";
        if (epilogue != null && map == null) status = EpilogueInspection.Exposed(epilogue) ? "visible" : "covered";
        if (ending != null) status = RunResultInspection.Exposed(ending) ? "visible" : "covered";
        return status;
    }

    public static Dictionary<string, string> Screen(string scene, string status, bool mapVisible,
        RunResultInspection.Context? ending, MainMenuView.Page? menu)
    {
        if (RelicDetailView.Current != null) return new() { ["status"] = "covered", ["view"] = RelicDetailView.View };
        if (CardDetailView.Current != null) return new() { ["status"] = "covered", ["view"] = "card_detail" };
        if (EventConfirmation.Current is { } confirmation && EventConfirmation.FromPauseMenu(confirmation))
            return new() { ["status"] = EventConfirmation.Exposed(confirmation) ? "visible" : "covered", ["view"] = "confirmation" };
        if (CompendiumView.Current is { } book)
            return new() { ["status"] = scene == "main_menu" ? CompendiumView.Status(book) : "covered", ["view"] = CompendiumView.ViewOf(book) };
        if (PauseMenuView.Current != null && MegaCrit.Sts2.Core.Nodes.CommonUi.NModalContainer.Instance?.OpenModal == null)
            return new() { ["status"] = "covered", ["view"] = "pause_menu" };
        if (CharacterSelectView.Current is { } characterSelect)
            return new() { ["status"] = CharacterSelectView.Status(characterSelect), ["view"] = CharacterSelectView.View };
        if (menu != null)
            return new() { ["status"] = MainMenuView.Status(menu), ["view"] = menu.View };
        if (ending is { FromMainMenu: true })
            return new() { ["status"] = status, ["view"] = ending.Field };
        var screen = CardView.Screen(status);
        if (scene == "run_result" || scene == "epilogue" && !mapVisible && CardView.Current == null)
            screen["view"] = scene;
        return screen;
    }
}
