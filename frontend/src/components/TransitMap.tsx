import { useEffect, useRef } from "react";
import L from "leaflet";

export interface MapStop {
  id?: number;
  stop_name: string;
  sequence?: number;
  latitude?: number | null;
  longitude?: number | null;
  address?: string | null;
  is_skipped?: boolean;
  is_temporary?: boolean;
  alternative_stop?: string | null;
  notes?: string | null;
}

interface TransitMapProps {
  stops: MapStop[];
  height?: string;
  zoom?: number;
  center?: [number, number];
  interactive?: boolean;
  className?: string;
  diversionActive?: boolean;
}

const MYSORE_DEFAULT_CENTER: [number, number] = [12.3086, 76.6531]; // City Bus Stand (CBS)

export default function TransitMap({
  stops,
  height = "420px",
  zoom = 13,
  center = MYSORE_DEFAULT_CENTER,
  interactive = true,
  className = "",
  diversionActive = false,
}: TransitMapProps) {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);

  useEffect(() => {
    if (!mapContainerRef.current) return;

    // Destroy any existing map instance on re-render
    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove();
      mapInstanceRef.current = null;
    }

    const map = L.map(mapContainerRef.current, {
      center,
      zoom,
      dragging: interactive,
      scrollWheelZoom: interactive,
      zoomControl: interactive,
    });

    mapInstanceRef.current = map;

    // OpenStreetMap tiles
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | TransitIQ Mysore',
      maxZoom: 19,
    }).addTo(map);

    const validStops = stops.filter(
      (s) => typeof s.latitude === "number" && typeof s.longitude === "number",
    );

    if (validStops.length === 0) {
      // Default marker at City Bus Stand
      L.marker(MYSORE_DEFAULT_CENTER)
        .addTo(map)
        .bindPopup("<b>City Bus Stand (CBS)</b><br>Central Hub, Mysore")
        .openPopup();
      return;
    }

    const polylineCoords: [number, number][] = [];
    const markers: L.Layer[] = [];

    validStops.forEach((stop, index) => {
      const lat = stop.latitude!;
      const lng = stop.longitude!;
      polylineCoords.push([lat, lng]);

      let markerColor = "#2563eb"; // Blue for standard stops
      let radius = 7;
      let strokeColor = "#ffffff";

      if (stop.is_skipped) {
        markerColor = "#dc2626"; // Red for skipped stops
        radius = 8;
        strokeColor = "#fecaca";
      } else if (stop.is_temporary) {
        markerColor = "#d97706"; // Amber for temporary diversion stops
        radius = 8;
        strokeColor = "#fef3c7";
      } else if (index === 0) {
        markerColor = "#16a34a"; // Green for origin
        radius = 8;
      } else if (index === validStops.length - 1) {
        markerColor = "#7c3aed"; // Purple for destination
        radius = 8;
      }

      const circle = L.circleMarker([lat, lng], {
        radius,
        fillColor: markerColor,
        color: strokeColor,
        weight: 2,
        opacity: 1,
        fillOpacity: 0.9,
      }).addTo(map);

      let popupHtml = `
        <div style="font-family: inherit; font-size: 13px; min-width: 170px;">
          <div style="font-weight: 700; color: #1e293b; margin-bottom: 2px;">
            ${stop.sequence ? `#${stop.sequence} ` : ""}${stop.stop_name}
          </div>
          ${stop.address ? `<div style="color: #64748b; font-size: 11px; margin-bottom: 4px;">${stop.address}</div>` : ""}
      `;

      if (stop.is_skipped) {
        popupHtml += `
          <div style="background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; padding: 4px 6px; border-radius: 4px; font-size: 11px; margin-top: 4px;">
            <strong>⚠️ STOP SKIPPED</strong><br>
            ${stop.alternative_stop ? `Board at: <strong>${stop.alternative_stop}</strong>` : "Active road diversion in effect."}
          </div>
        `;
      } else if (stop.is_temporary) {
        popupHtml += `
          <div style="background: #fffbeb; border: 1px solid #fde68a; color: #92400e; padding: 4px 6px; border-radius: 4px; font-size: 11px; margin-top: 4px;">
            <strong>⭐ TEMPORARY DIVERSION STOP</strong>
          </div>
        `;
      }

      popupHtml += `</div>`;
      circle.bindPopup(popupHtml);
      markers.push(circle);
    });

    // Draw route polyline
    if (polylineCoords.length > 1) {
      const routeLine = L.polyline(polylineCoords, {
        color: diversionActive ? "#d97706" : "#2563eb",
        weight: 4,
        opacity: 0.75,
        dashArray: diversionActive ? "6, 8" : undefined,
      }).addTo(map);
      markers.push(routeLine);

      // Fit map bounds to show entire route
      const group = L.featureGroup(markers);
      map.fitBounds(group.getBounds().pad(0.12));
    } else {
      map.setView(polylineCoords[0], zoom);
    }

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, [stops, zoom, center, interactive, diversionActive]);

  return (
    <div
      ref={mapContainerRef}
      style={{ height, width: "100%", borderRadius: "12px", zIndex: 10 }}
      className={`relative overflow-hidden border border-slate-200 shadow-sm ${className}`}
    />
  );
}
