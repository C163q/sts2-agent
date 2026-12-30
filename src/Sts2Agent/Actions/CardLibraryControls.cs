using System.Text.Json;
using Godot;
using MegaCrit.Sts2.Core.Nodes.GodotExtensions;

namespace Sts2Agent;

internal sealed class CardLibraryControls(CardLibraryView view)
{
    private bool changePool;
    private string? pool;
    private string? search;
    private string? sort;
    private bool? descending;
    private readonly List<(NButton Button, bool Target)> ticks = [];
    private readonly HashSet<NButton> rarityTicks = [];

    public void Parse(JsonElement arguments)
    {
        HashSet<string> keys = [];
        foreach (var field in arguments.EnumerateObject())
        {
            if (!keys.Add(field.Name)) throw new JsonException();
            var value = field.Value;
            switch (field.Name)
            {
                case "pool": changePool = true; pool = value.GetString(); break;
                case "search":
                    search = value.GetString() ?? throw new JsonException();
                    if (search.IndexOfAny(['\r', '\n', '\t', '\0']) >= 0) throw new JsonException();
                    break;
                case "sort_by":
                    sort = value.GetString() ?? throw new JsonException();
                    if (!view.Sorters.ContainsKey(sort)) throw new JsonException();
                    break;
                case "descending": descending = value.GetBoolean(); break;
                case "types": Group(view.Types, value); break;
                case "costs": Group(view.Costs, value); break;
                case "rarities":
                    Group(view.Rarities, value);
                    rarityTicks.UnionWith(view.Rarities.Values);
                    break;
                default:
                    if (!view.Switches.TryGetValue(field.Name, out var button)) throw new JsonException();
                    ticks.Add((button, value.GetBoolean()));
                    break;
            }
        }
        if (descending.HasValue && sort == null || pool == "") throw new JsonException();
    }

    private void Group(Dictionary<string, NButton> buttons, JsonElement values)
    {
        HashSet<string> selected = [];
        foreach (var item in values.EnumerateArray())
        {
            string key = item.GetString() ?? throw new JsonException();
            if (!buttons.ContainsKey(key)) throw new JsonException();
            selected.Add(key);
        }
        foreach (var (key, button) in buttons) ticks.Add((button, selected.Contains(key)));
    }

    private NButton? PoolButton => changePool && pool != view.Pool ? view.Pools[pool ?? view.Pool!] : null;

    public string? Unavailable()
    {
        if (pool != null && !view.Pools.ContainsKey(pool) || PoolButton is { } button && !CompendiumView.Clickable(button))
            return "Choose a visible pool from card_library.pools.";
        if (search != null && (!VisibleUi.OnScreen(view.Search.TextArea) || !view.Search.TextArea.Editable
            || view.Search.TextArea.MaxLength > 0 && search.EnumerateRunes().Count() > view.Search.TextArea.MaxLength))
            return "The search field is unavailable or the query is too long.";
        if (sort != null && !CompendiumView.Clickable(view.Sorters[sort])) return "That sorter is unavailable.";
        // The pool click synchronously enables or disables the rarity group.
        if (rarityTicks.Count > 0 && (PoolButton == null ? !view.RaritiesEnabled : pool is null or "misc" or "ancients"))
            return "Rarity filters are disabled for this pool.";
        if (ticks.Any(t => !CompendiumView.Clickable(t.Button) && !(PoolButton != null && rarityTicks.Contains(t.Button))))
            return "That filter is unavailable.";
        return null;
    }

    public bool Apply()
    {
        PoolButton?.ForceClick();
        foreach (var (button, target) in ticks)
        {
            if (!CompendiumView.Clickable(button)) return false;
            if (CardLibraryView.Checked(button) != target) button.ForceClick();
        }
        if (search != null && view.Search.Text != search)
        {
            var field = view.Search.TextArea;
            field.Text = search;
            field.EmitSignal(LineEdit.SignalName.TextSubmitted, field.Text);
        }
        if (sort != null)
        {
            var sorter = view.Sorters[sort];
            sorter.ForceClick();
            if (view.Sorting.descending != (descending ?? false)) sorter.ForceClick();
        }
        return Matches();
    }

    public bool Matches() => (!changePool || pool == view.Pool) && (search == null || search == view.Search.Text)
        && (sort == null || view.Sorting == new DeckView.Sort(sort, descending ?? false))
        && ticks.All(t => CardLibraryView.Checked(t.Button) == t.Target);
}
