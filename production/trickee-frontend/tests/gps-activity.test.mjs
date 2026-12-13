import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import ts from "typescript";
const source=readFileSync(new URL("../fleet-release/lib/gps-activity.ts",import.meta.url),"utf8");
const {classify,qualified,nearbyPlaces}=await import("data:text/javascript;base64,"+Buffer.from(ts.transpile(source,{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022})).toString("base64"));
const stamp=m=>"2026-12-06T09:0"+m+":00Z";
const fix={lat:10,lng:76,observed_at:stamp(5),evidence_status:"provider_recorded"};
const label=(state,signal,readings=[])=>classify({...fix,signal},[{state,start:stamp(0),end:stamp(6)}],readings).label;
test("only time-qualified provider coordinates are accepted",()=>{
  for(const bad of [{lat:91},{lat:0,lng:0},{observed_at:""},{evidence_status:"estimated"}])
    assert.equal(qualified({...fix,...bad}),false);
});
test("activity intervals and explicit conflicting signals",()=>{
  assert.equal(label("waiting"),"Idle");
  assert.equal(label("driving"),"Moving");
  assert.equal(label("parked"),"Parked");
  assert.equal(label("stationary","stop"),"Unconfirmed");
  assert.equal(label("unobserved","charging"),"Charging");
  assert.equal(label("driving","charging"),"Unconfirmed");
  assert.equal(label("parked","idle"),"Unconfirmed");
  assert.equal(classify(fix,[{state:"waiting",start:stamp(1),end:stamp(5)}],[]).label,"Unconfirmed");
});
test("only sustained measured SOC rise within a stopped interval supports possible charging",()=>{
  const rows=[1,3,5].map(m=>({...fix,observed_at:stamp(m),recorded_soc:50+m}));
  assert.equal(label("stationary",undefined,rows),"Charging");
  assert.equal(label("parked","not_charging",rows),"Unconfirmed");
  assert.equal(label("stationary",undefined,rows.map(r=>({...r,evidence_status:"estimated"}))),"Unconfirmed");
});

test("nearby sites are distinct from vehicle evidence and preserve access restrictions",()=>{
  const [parking,charging]=nearbyPlaces({elements:[
    {type:"way",id:1,tags:{amenity:"parking",access:"private"}},
    {type:"node",id:2,tags:{amenity:"charging_station",name:"Station"}},
    {type:"unknown",id:3,tags:{amenity:"parking"}},
  ]});
  assert.equal(parking.count,1);
  assert.equal(parking.listings[0].access,"private");
  assert.equal(charging.listings[0].url,"https://www.openstreetmap.org/node/2");
  assert.equal(nearbyPlaces({elements:[]})[0].count,0);
  assert.throws(()=>nearbyPlaces({elements:[],remark:"timeout"}));
  assert.throws(()=>nearbyPlaces({}));
});
