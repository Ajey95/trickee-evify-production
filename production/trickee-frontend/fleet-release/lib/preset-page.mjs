/** Bound DOM work without dropping saved coordinates or changing their meaning. */
export function presetPage(presets, search = '', page = 0, size = 24) {
  const query=search.trim().toLowerCase();
  const matches=query?presets.filter(p=>`${p.label} ${p.lat} ${p.lng}`.toLowerCase().includes(query)):presets;
  const pages=Math.ceil(matches.length/size);
  const current=Math.min(Math.max(0,page),Math.max(0,pages-1));
  return {rows:matches.slice(current*size,(current+1)*size),total:matches.length,pages,page:current};
}
