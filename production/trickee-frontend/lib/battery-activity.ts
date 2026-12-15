export type BatteryActivity={kind:string;start:string;end:string;category?:string;note?:string;evidence_status?:string};
export type ActivityBand={start:number;end:number;category:ActivityCategory};
export type ActivityCategory='driving'|'charging'|'waiting'|'parking'|'unknown';
export const ACTIVITY_STYLES={driving:{color:'#32dfbf',label:'Driving / discharging',short:'Drive'},charging:{color:'#90ef70',label:'Charging',short:'Chg'},waiting:{color:'#ffd16a',label:'Waiting / idle',short:'Wait'},parking:{color:'#9eafc2',label:'Parking / rest',short:'Park'},unknown:{color:'#64748b',label:'Unallocated',short:'Gap'}};
const categories:Record<string,ActivityCategory>={driving:'driving',charging:'charging',waiting:'waiting',work_stop:'waiting',inspection:'waiting',parked:'parking',break:'parking',parking:'parking'};

export function activityBands(activities:BatteryActivity[],start:number,end:number):ActivityBand[]{
 if(!Number.isFinite(start)||!Number.isFinite(end)||end<=start)return [];
 const unique=new Map<string,{start:number;end:number;category:ActivityCategory}>();
 for(const a of activities.slice(0,1000)){
  const left=Math.max(start,Date.parse(a.start)),right=Math.min(end,Date.parse(a.end));
  if(!Number.isFinite(left)||!Number.isFinite(right)||right<=left)continue;
  const category=categories[a.kind]||'unknown';unique.set(`${left}:${right}:${category}`,{start:left,end:right,category});
 }
 const rows=[...unique.values()],marks=[...new Set([start,end,...rows.flatMap(r=>[r.start,r.end])])].sort((a,b)=>a-b);
 const bands:ActivityBand[]=[];
 for(let i=0;i<marks.length-1;i++){
  const a=marks[i],b=marks[i+1];const matches=rows.filter(r=>r.start<=a&&r.end>=b);
  const category=matches.length===1?matches[0].category:'unknown';const previous=bands.at(-1);
  if(previous?.category===category&&previous.end===a)previous.end=b;else bands.push({start:a,end:b,category});
 }
 return bands;
}

export function activityStops(bands:ActivityBand[],start:number,end:number,width:number){
 const position=(at:number)=>width>68?(50+(at-start)/(end-start)*(width-68))/width*100:(at-start)/(end-start)*100;
 return bands.flatMap(b=>[{offset:position(b.start),color:ACTIVITY_STYLES[b.category].color},{offset:position(b.end),color:ACTIVITY_STYLES[b.category].color}]);
}
