using MegaCrit.Sts2.Core.Combat;
using MegaCrit.Sts2.Core.Context;
using MegaCrit.Sts2.Core.Entities.Players;
using MegaCrit.Sts2.Core.Multiplayer.Game;
using MegaCrit.Sts2.Core.Runs;

namespace Sts2Agent;

internal static class RunContext
{
    public static Player? LocalPlayer => LocalContext.GetMe(CombatManager.Instance.DebugOnlyGetState())
        ?? LocalContext.GetMe(RunManager.Instance.DebugOnlyGetState());
    // Loading a saved run assigns its state before initializing NetService.
    public static bool Singleplayer => RunManager.Instance.NetService?.Type == NetGameType.Singleplayer
        && RunManager.Instance.DebugOnlyGetState()?.Players.Count == 1;
}
