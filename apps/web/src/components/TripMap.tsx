import { APIProvider, Map as GoogleMap, Marker, useMap } from "@vis.gl/react-google-maps";
import { useEffect, useState } from "react";
import type { ShortlistRecord, TripItemRecord } from "../lib/api";
import { TOKENS } from "../tokens";

interface TripMapProps {
  items: TripItemRecord[];
  shortlist?: ShortlistRecord[];
  selectedItemId: string | null;
  onSelectItem: (item: TripItemRecord) => void;
  apiKey?: string;
}

const MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY || "";

function DayPolyline({ points }: { points: Array<{ lat: number; lng: number }> }) {
  const map = useMap();
  useEffect(() => {
    if (!map || points.length < 2 || typeof google === "undefined") return;
    const poly = new google.maps.Polyline({
      path: points,
      geodesic: true,
      strokeColor: TOKENS.colors.accent,
      strokeOpacity: 0.85,
      strokeWeight: 3,
      map,
    });
    return () => poly.setMap(null);
  }, [map, points]);
  return null;
}

export function TripMap({
  items,
  shortlist = [],
  selectedItemId,
  onSelectItem,
  apiKey = MAPS_API_KEY,
}: TripMapProps) {
  const [catFilter, setCatFilter] = useState<string>("all");
  const stops = items.filter(
    (i): i is TripItemRecord & { lat: number; lng: number } =>
      i.lat !== null && i.lng !== null && (catFilter === "all" || i.type === catFilter)
  );
  const shortlistPins = shortlist
    .filter((s) => catFilter === "all" || s.kind === catFilter)
    .map((s) => ({
      id: s.id,
      title: String(s.snapshot.title || s.kind),
      lat: Number(s.snapshot.lat),
      lng: Number(s.snapshot.lng),
    }))
    .filter((p) => !Number.isNaN(p.lat) && !Number.isNaN(p.lng));

  const focused = stops.find((s) => s.id === selectedItemId) ?? stops[0] ?? null;

  const filterBar = (
    <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
      <span className="font-medium text-muted">Map pins ({stops.length + shortlistPins.length})</span>
      <select
        aria-label="Filter map category"
        value={catFilter}
        onChange={(e) => setCatFilter(e.target.value)}
        className="rounded-input border border-border bg-panel px-2 py-1 text-ink"
      >
        <option value="all">All categories</option>
        <option value="hotel">Hotels</option>
        <option value="activity">Activities</option>
        <option value="place">Places</option>
      </select>
    </div>
  );

  if (!apiKey) {
    return (
      <div className="rounded-card border border-hairline bg-surface p-3 text-xs text-muted">
        {filterBar}
        <p className="font-semibold text-ink">Map Preview Unavailable</p>
        <p className="mt-1">
          Set <code className="rounded bg-panel px-1">VITE_GOOGLE_MAPS_API_KEY</code> to enable the
          interactive Google Map.
        </p>
        {stops.length > 0 && (
          <ul className="mt-2 space-y-1">
            {stops.map((s, idx) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => onSelectItem(s)}
                  className={s.id === selectedItemId ? "font-semibold text-accent" : "text-ink hover:underline"}
                >
                  #{idx + 1} {String(s.details?.title || s.type)} ({s.lat.toFixed(3)}, {s.lng.toFixed(3)})
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  const center = focused ? { lat: focused.lat, lng: focused.lng } : { lat: 15.49, lng: 73.82 };
  const path = stops.map((s) => ({ lat: s.lat, lng: s.lng }));

  return (
    <div>
      {filterBar}
      <div className="h-56 overflow-hidden rounded-card border border-hairline">
        <APIProvider apiKey={apiKey}>
          <GoogleMap defaultCenter={center} center={center} defaultZoom={12} gestureHandling="greedy">
            {stops.map((stop, idx) => (
              <Marker
                key={stop.id}
                position={{ lat: stop.lat, lng: stop.lng }}
                label={String(idx + 1)}
                onClick={() => onSelectItem(stop)}
              />
            ))}
            {shortlistPins.map((pin) => (
              <Marker key={pin.id} position={{ lat: pin.lat, lng: pin.lng }} label="★" />
            ))}
            <DayPolyline points={path} />
          </GoogleMap>
        </APIProvider>
      </div>
    </div>
  );
}
