import type { UserPreferences } from "../lib/api";

interface PreferencesBarProps {
  preferences: UserPreferences;
  onUpdate: (patch: UserPreferences) => void;
}

const OPTIONS: Array<{ key: keyof UserPreferences; label: string; values: string[] }> = [
  { key: "budget_level", label: "Budget", values: ["budget", "mid", "premium"] },
  { key: "stay_type", label: "Stay", values: ["hotel", "resort", "hostel", "homestay"] },
  { key: "pace", label: "Pace", values: ["relaxed", "balanced", "packed"] },
];

export function PreferencesBar({ preferences, onUpdate }: PreferencesBarProps) {
  const active = OPTIONS.filter((o) => preferences[o.key]);
  if (active.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-1.5 border-b border-hairline bg-panel px-4 py-1.5 text-[11px]">
      <span className="font-medium text-muted">Using your preferences:</span>
      {active.map(({ key, label, values }) => {
        const val = preferences[key]!;
        return (
          <span key={key} className="inline-flex items-center gap-1 rounded-pill bg-accent-soft px-2 py-0.5 text-accent-ink">
            <span>{label}:</span>
            <select
              aria-label={`Edit ${label} preference`}
              value={val}
              onChange={(e) => onUpdate({ [key]: e.target.value || null })}
              className="bg-transparent font-semibold focus:outline-none"
            >
              {values.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
            <button
              type="button"
              aria-label={`Clear ${label} preference`}
              onClick={() => onUpdate({ [key]: null })}
              className="ml-0.5 text-muted hover:text-ink"
            >
              ×
            </button>
          </span>
        );
      })}
    </div>
  );
}
