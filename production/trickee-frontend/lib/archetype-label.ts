// Presentation alias only: scoring, source enums and financial arithmetic stay unchanged.
export function archetypeLabel(value?:string|null){
 const key=value?.trim().toLowerCase();
 return key==='normal'||key==='mixed'?'Mixed':key==='smooth'?'Smooth':key==='harsh'?'Harsh':value||'Estimated profile';
}
