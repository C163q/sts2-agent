using System.Text.Json;
using System.Text.RegularExpressions;

namespace Sts2Agent;

internal sealed record CardDetailOptions(string? CardId = null, int? ItemId = null,
    bool? ViewUpgrades = null, string? Direction = null)
{
    public bool Opens => CardId != null || ItemId.HasValue;
    public bool ChangesView => Opens || ViewUpgrades.HasValue || Direction != null;

    public static CardDetailOptions Parse(JsonElement? arguments)
    {
        if (arguments == null) return new();
        if (arguments.Value.ValueKind != JsonValueKind.Object) throw new JsonException();
        var fields = arguments.Value.EnumerateObject();
        if (!fields.MoveNext()) return new();
        var field = fields.Current;
        if (fields.MoveNext()) throw new JsonException();
        var value = field.Value;
        return field.Name switch
        {
            "card_id" when value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out int id) && id >= 0
                => new(CardId: id.ToString(System.Globalization.CultureInfo.InvariantCulture)),
            "card_id" when value.ValueKind == JsonValueKind.String && value.GetString() is { } card
                && Regex.IsMatch(card, @"\A(deck|card):(0|[1-9][0-9]{0,9})\z") => new(CardId: card),
            "item_id" when value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out int item) && item >= 0
                => new(ItemId: item),
            "view_upgrades" when value.ValueKind is JsonValueKind.True or JsonValueKind.False
                => new(ViewUpgrades: value.GetBoolean()),
            "direction" when value.ValueKind == JsonValueKind.String && value.GetString() is "previous" or "next"
                => new(Direction: value.GetString()),
            _ => throw new JsonException()
        };
    }
}
