# Fleet map tile fallback

The map uses the canonical OpenStreetMap tile endpoint. Initial tiles are requested after fitting the trip or route. On Leaflet maps, tile requests wait for pan or zoom to settle. The interactive map draws vehicle positions, charger pins, and route geometry separately from the street tiles.

A notice appears after 3.5 seconds of tile loading or when all or part of the viewport fails to load. Missing tiles leave a neutral grid behind the plotted data. Retry reloads the street layer in place, preserving the map and its controls. The retry uses normal browser caching.

Google charger search initializes independently of the Google map renderer. It can search a selected area and show connector results and directions while the tiles are pending. The notice links back to the Fleet map and its published charger catalogue.

The Fleet suite passed 123 tests. Source TypeScript and the targeted map contracts passed. An isolated Chrome session simulated stalled tiles, HTTP 503 tile errors, successful retries, and a failed Google map renderer. Trip popups and Fleet charger pins stayed interactive. Google search and directions stayed available. The test intercepted provider calls and used fixture data, so it does not measure production tile performance.
