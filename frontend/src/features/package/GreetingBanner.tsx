import { AddonGrid } from "../../components/AddonGrid";
import type { AddonSummary } from "../../api/types";

export function GreetingBanner({ greeting, addons }: { greeting: string; addons: AddonSummary[] }) {
  return (
    <div className="greeting-banner">
      {greeting && <p className="bubble bubble-assistant">{greeting}</p>}
      <AddonGrid addons={addons} />
    </div>
  );
}
