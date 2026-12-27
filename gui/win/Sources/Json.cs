using System.Web.Script.Serialization;

namespace IrspecWin;

/// <summary>JSON with what .NET Framework has: an object is a dictionary, a list an object[], and the rest string, bool, int, decimal, double or null.</summary>
internal static class Json
{
    private static readonly JavaScriptSerializer Serializer = new() { MaxJsonLength = int.MaxValue };

    internal static string Write(object? value) => Serializer.Serialize(value);

    /// <summary>Null when the text is no JSON.</summary>
    internal static object? Read(string text)
    {
        try { return Serializer.DeserializeObject(text); }
        catch (Exception e) when (e is ArgumentException or InvalidOperationException) { return null; }
    }

    /// <summary>What stands under a name; null when there is nothing, or no object.</summary>
    internal static object? Of(object? value, string name) => value is Dictionary<string, object?> map && map.TryGetValue(name, out var found) ? found : null;
}
