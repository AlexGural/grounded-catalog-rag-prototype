import type { AddonSummary, HotelPackageSummary, HotelSummary } from "../../api/types";
import { HotelPackageCard } from "./HotelPackageCard";

export function HotelPackageList({
  packages,
  selectedId,
  onSelect,
  liveAddons,
}: {
  packages: HotelPackageSummary[];
  selectedId?: number | null;
  onSelect?: (hotel: HotelSummary) => void;
  liveAddons?: AddonSummary[];
}) {
  if (packages.length === 0) return null;
  return (
    <div className="hotel-packages">
      <p className="suggested-stay-label">Suggested stay</p>
      {packages.map((hotelPackage) => (
        <HotelPackageCard
          key={hotelPackage.hotel.id}
          hotelPackage={hotelPackage}
          selected={hotelPackage.hotel.id === selectedId}
          onSelect={onSelect}
          liveAddons={hotelPackage.hotel.id === selectedId ? liveAddons : undefined}
        />
      ))}
    </div>
  );
}
