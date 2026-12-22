import type {Map, TileEvent, TileLayerOptions} from 'leaflet';

export const TILE_WAIT_MS = 3500;
export type TileStatus = 'loading' | 'ready' | 'slow' | 'partial' | 'unavailable';

type TileLibrary = Pick<typeof import('leaflet'), 'tileLayer'>;

export function mountStreetTiles(
  leaflet: TileLibrary,
  map: Map,
  report: (status: TileStatus) => void,
  options: Pick<TileLayerOptions, 'className'> = {},
) {
  const layer = leaflet.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
    updateWhenIdle: true,
    updateWhenZooming: false,
    ...options,
  });
  const loaded = new Set<HTMLElement>();
  const failed = new Set<HTMLElement>();
  let timer: ReturnType<typeof setTimeout> | undefined;

  function loading() {
    clearTimeout(timer);
    report('loading');
    timer = setTimeout(() => report('slow'), TILE_WAIT_MS);
  }

  function settled() {
    clearTimeout(timer);
    report(failed.size ? (loaded.size ? 'partial' : 'unavailable') : 'ready');
  }

  layer.on({
    loading,
    load: settled,
    tileload: (event: TileEvent) => {
      failed.delete(event.tile);
      loaded.add(event.tile);
    },
    tileerror: (event: TileEvent) => { failed.add(event.tile); },
    tileunload: (event: TileEvent) => {
      loaded.delete(event.tile);
      failed.delete(event.tile);
    },
  });
  map.on('moveend', updateVisibleStatus);
  function updateVisibleStatus() {
    if (!layer.isLoading()) settled();
  }
  loading();
  layer.addTo(map);

  return {
    retry() {
      loading();
      layer.redraw();
    },
    dispose() {
      clearTimeout(timer);
      map.off('moveend', updateVisibleStatus);
      layer.off();
      layer.remove();
    },
  };
}
