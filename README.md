# NeuroMaps India v3 — personal navigation
A standalone local desktop-style route planner for Indian endpoints, using a night map and neon driving routes. No group/meet-up functionality. This project is for occasional, personal educational use, not production navigation.

## Run
1. Extract the ZIP. Install Python 3.10+ if it isn't installed; no packages are required.
2. Double-click START_NEUROMAPS.bat. Keep its console open. On Windows the app opens Edge/Chrome in app-window mode when found, or your default browser. Mac/Linux users can run START_MAC_LINUX.sh or python3 server.py.
3. Enter a location, click the search button or press Enter, choose the result, and repeat for the destination. Searches return Indian places. Alternatively select Pick start / Pick end, then click the map. These points are checked with reverse geocoding for an Indian address.
4. Click Get directions. The online route engine returns selected-mode routes or clearly labeled road proxies, distance, estimated travel time and maneuvers. Select a route card to compare and animate it. Alternatives are not guaranteed; the shortest offered distance may differ from the fastest route.
5. Use the optional Algorithm visualization section to highlight the actual A* frontier for nearby endpoints (within 12 km); it loads a limited OSM graph and calculates a local distance-optimal route. It is separate from the online driving directions. Local explored node/road counters derive from actual search events, not the remote router. Remote search telemetry is not exposed by OSRM and remains blank.

## Internet / public services
Maps use OpenStreetMap raster tiles displayed in a dark mode; the driving path is neon. Routing uses the Project OSRM public demo service, and place searches use the Photon public demo service. They are best-effort and appropriate only for very occasional personal searches; do not scrape, distribute for production, or bulk download. The app uses explicit searches only, caches results, limits search/routing requests and requests only currently visible map tiles. If services are blocked or offline, the app reports errors. No real offline map or live traffic. Search terms, route endpoints and requested tiles are sent to these external services. Cached data is stored under cache/ locally; delete that directory to remove cached searches and routes.
- Photon: https://github.com/komoot/photon#demo-server
- OSRM routing: https://routing.openstreetmap.de/about.html
- OSM tile policy: https://operations.osmfoundation.org/policies/tiles/
- OSM attribution: https://www.openstreetmap.org/copyright

For a deployed or higher-traffic application provide your own services; server endpoints are configurable via environment variables NEUROMAPS_GEOCODER, NEUROMAPS_REVERSE_GEOCODER, NEUROMAPS_ROUTER, NEUROMAPS_TILES. The local algorithm downloads small network areas from Overpass when explicitly requested.

## Limitations
Estimated times do not incorporate current congestion. Start/end search is restricted to Indian places; the basemap may show neighboring countries, and the online router is not constrained to stay inside India's borders. No GPS tracking, voice guidance or live navigation. Local A* considers basic motor-road direction/access, not all turn restrictions. The Windows launcher is not a compiled EXE. Backend and algorithm logic tested using offline fixtures; browser visual rendering, external network services and the Windows launcher require testing on the user's device.

## Transport modes (v3.0)
Choose Car, Bike, Bus or Walk above the start/destination inputs, then click Get directions. Bike has a Motorbike/scooter or Bicycle selector. Car uses the OSRM car graph. Walking and cycling use distinct FOSSGIS OSRM foot/bicycle servers (configurable via NEUROMAPS_FOOT_ROUTER and NEUROMAPS_BICYCLE_ROUTER). Motorbike has no dedicated graph in this version: it uses car-road geometry and car ETA as an explicitly marked proxy, and may include roads not permitted for motorcycles. Bus is an illustrative road corridor estimate, not public transit directions: the displayed ETA is car ETA × 1.25 + 10 minutes, an arbitrary planning assumption, not a timetable, live wait or validated bus travel time. No real service numbers or stops are provided. Use a local bus operator for actual transit.
The advice panel displays the modeled trip average (distance / ETA) and mode-specific safety guidance. That average is NOT a recommended speed or legal limit. Follow posted limits and adapt to conditions. The 30 km/h guidance for mixed urban traffic follows WHO's Safe System recommendation, not a universal Indian legal speed limit.
Source: WHO Global Plan for the Decade of Action for Road Safety 2021–2030, speed management section, https://cdn.who.int/media/docs/default-source/documents/health-topics/road-traffic-injuries/global-plan-for-road-safety.pdf
All public services are best-effort and for occasional personal use only. Local frontier exploration is limited to car and motorbike-proxy modes, and is not a vehicle-specific safety check.
