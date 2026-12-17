import type { AddonSummary, HotelPackageSummary } from "../../api/types";
import { AddonGrid } from "../../components/AddonGrid";

export function HotelPackageCard({
  hotelPackage: { hotel, addons },
  selected = false,
  onSelect,
  liveAddons,
}: {
  hotelPackage: HotelPackageSummary;
  selected?: boolean;
  onSelect?: (hotel: HotelPackageSummary["hotel"]) => void;
  /** Once selected, the chat's contextual addon recommendations replace the
   * static search-time preview — falls back to the preview list while the
   * live recommendation is still streaming in, to avoid a blank flash. */
  liveAddons?: AddonSummary[];
}) {
  const className = ["card", onSelect ? "card-clickable" : "", selected ? "card-selected" : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <div
      className={className}
      onClick={onSelect ? () => onSelect(hotel) : undefined}
      role={onSelect ? "button" : undefined}
      tabIndex={onSelect ? 0 : undefined}
    >
      <h3>{hotel.name}</h3>
      <p className="card-meta">{hotel.city}</p>
      {selected ? (
        <AddonGrid addons={liveAddons && liveAddons.length > 0 ? liveAddons : addons} />
      ) : (
        addons.length > 0 && (
          <p className="card-meta">{addons.map((addon) => addon.name).join(" · ")}</p>
        )
      )}
      {onSelect && (
        <p className="card-meta">{selected ? "✓ Chatting about this hotel" : "Tap to see full options"}</p>
      )}
    </div>
  );
}
