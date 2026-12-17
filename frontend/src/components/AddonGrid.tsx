import type { AddonSummary } from "../api/types";

export function AddonGrid({ addons }: { addons: AddonSummary[] }) {
  if (addons.length === 0) return null;
  return (
    <div className="addon-grid-section">
      <p className="addon-grid-label">Optional add-ons available at this hotel</p>
      <div className="addon-grid">
        {addons.map((addon) => (
          <div className="card" key={addon.id}>
            <h4>{addon.name}</h4>
            <p className="card-meta">{addon.description}</p>
            <p className="card-price">
              {addon.price} {addon.currency}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
