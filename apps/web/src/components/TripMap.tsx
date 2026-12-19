import { APIProvider, Map as GoogleMap, Marker, useMap } from "@vis.gl/react-google-maps";
import { useEffect } from "react";
import type { TripItemRecord } from "../lib/api";
import { TOKENS } from "../tokens";

interface TripMapProps {
  items: TripItemRecord[];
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
  selectedItemId,
  onSelectItem,
  apiKey = MAPS_API_KEY,
}: TripMapProps) {
  const stops = items.filter(
    (i): i is TripItemRecord & { lat: number; lng: number } => i.lat !== null && i.lng !== null
  );
  const focused = stops.find((s) => s.id === selectedItemId) ?? stops[0] ?? null;

  if (!apiKey) {
    return (
      <div className="rounded-lg border border-border bg-surface p-3 text-xs text-muted">
        <p className="font-semibold text-ink">Map Preview Unavailable</p>
        <p className="mt-1">
          Set <code className="rounded bg-panel px-1">VITE_GOOGLE_MAPS_API_KEY</code> to enable the
          interactive Google Map.
        </p>
        {stops.length > 0 && (
          <ul className="mt-2 space-y-1">
            {stops.map((s, idx) => (
              <li key={s.id} className={s.id === selectedItemId ? "font-semibold text-accent" : ""}>
                #{idx + 1} {String(s.details?.title || s.type)} ({s.lat.toFixed(3)},{" "}
                {s.lng.toFixed(3)})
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
    <div className="h-56 overflow-hidden rounded-lg border border-border">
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
          <DayPolyline points={path} />
        </GoogleMap>
      </APIProvider>
    </div>
  );
}
