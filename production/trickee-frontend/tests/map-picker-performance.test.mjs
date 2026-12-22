import test from 'node:test';
import assert from 'node:assert/strict';
import React,{act} from 'react';
import {readFileSync} from 'node:fs';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
import {mountStreetTiles} from '../lib/map-tiles.ts';
import {presetPage} from '../fleet-release/lib/preset-page.mjs';
const dom=new JSDOM('<html><body></body></html>',{url:'https://local.example',pretendToBeVisual:true});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.FormData=dom.window.FormData;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,fireEvent,cleanup}=await import('@testing-library/react');
const places=Array.from({length:11215},(_,i)=>({label:'Departure area',lat:10+i/100000,lng:76,vehicle_id:'owned'}));
const all=[...places,{label:'OTHER-VEHICLE-POINT',lat:12,lng:77,vehicle_id:'other'}];
let created=0,invalidAfterRemoval=0,clickHandler;const markers=[],connectors=[];
const shape=(values)=>({values,addTo(){return this},remove(){},bindTooltip(){return this},setLatLng(p){this.values=p},setLatLngs(p){this.values=p}});
const leaflet={layerGroup(){return {addTo(){return this},remove(){}}},map(){created++;let removed=false;return {setView(){return this},on(name,fn){if(name==='click')clickHandler=fn;},off(){},fitBounds(){},invalidateSize(){if(removed)invalidAfterRemoval++},remove(){removed=true}}},tileLayer(){return {addTo(){},on(){},off(){},remove(){},isLoading(){return false}}},circleMarker(values){const s=shape(values);markers.push(s);return s},polyline(values){const s=shape(values);connectors.push(s);return s},latLngBounds(x){return x}};
const mods={react:React,'@/components/map/MapTileNotice':{MapTileNotice:()=>null},'@/lib/map-tiles':{mountStreetTiles},'lucide-react':{LocateFixed:()=>null,Navigation:()=>null},'@/fleet-release/lib/fleet-workspace-session':{activeFleetWorkspace:()=>({places:all})},'@/fleet-release/lib/preset-page.mjs':{presetPage},leaflet};
const js=ts.transpileModule(readFileSync(new URL('../fleet-release/components/intelligence/MapPicker.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
const exports={};new Function('require','exports',js)(name=>{assert.ok(mods[name],name);return mods[name]},exports);

test('compact picker selects exactly one nearby point for the active endpoint, retains the other endpoint and plots both without image assets',async()=>{
 let chosenOrigin=places[0],chosenDestination=places[1];
 function Wrapper(){const [origin,setOrigin]=React.useState(places[0]);const [destination,setDestination]=React.useState(places[1]);return React.createElement(exports.MapPicker,{vehicleId:'owned',origin,destination,onOriginChange:p=>{chosenOrigin=p;setOrigin(p)},onDestinationChange:p=>{chosenDestination=p;setDestination(p)}})}
 let ui;await act(async()=>{ui=render(React.createElement(Wrapper));});
 assert.equal(created,1);assert.equal(markers.length,2);assert.equal(connectors.length,1);
 assert.equal(ui.getAllByRole('button').filter(b=>b.textContent.startsWith('Departure area')).length,0);
 let picker=ui.getByRole('combobox',{name:'Saved origin location'});assert.equal(picker.options.length,24);
 fireEvent.change(picker,{target:{value:`${places[2].lat},${places[2].lng}`}});
 assert.equal(picker.selectedOptions.length,1);assert.equal(chosenOrigin,places[2]);assert.equal(chosenDestination,places[1]);
 assert.deepEqual(markers[0].values,[places[2].lat,places[2].lng]);assert.deepEqual(markers[1].values,[places[1].lat,places[1].lng]);
 fireEvent.click(ui.getByRole('button',{name:'destination',exact:true}));assert.equal(ui.getByRole('combobox',{name:'Saved destination location'}).value,`${places[1].lat},${places[1].lng}`);
 await act(async()=>clickHandler({latlng:{lat:11,lng:77}}));assert.equal(chosenDestination.label,'Picked destination');assert.equal(chosenOrigin,places[2]);
 fireEvent.click(ui.getByRole('button',{name:'origin',exact:true}));fireEvent.click(ui.getByRole('button',{name:'Next results'}));
 fireEvent.change(ui.getByRole('searchbox',{name:'Search saved locations'}),{target:{value:String(places.at(-1).lat)}});
 picker=ui.getByRole('combobox',{name:'Saved origin location'});assert.equal(picker.options.length,2);fireEvent.change(picker,{target:{value:`${places.at(-1).lat},76`}});assert.equal(chosenOrigin,places.at(-1));assert.equal(picker.selectedOptions.length,1);
 fireEvent.change(ui.getByRole('searchbox',{name:'Search saved locations'}),{target:{value:'OTHER-VEHICLE-POINT'}});assert.doesNotMatch(ui.container.textContent,/OTHER-VEHICLE-POINT/);assert.equal(ui.getByRole('combobox',{name:'Saved origin location'}).options.length,1);
 assert.match(ui.container.textContent,/not a road route or a recorded trip path/);assert.equal(created,1);
 cleanup();await new Promise(r=>setTimeout(r,850));assert.equal(invalidAfterRemoval,0);
});

test('manual coordinates preserve known zero, reject empty/out-of-range inputs and edit only the active endpoint',async()=>{
 let chosen;let ui;await act(async()=>{ui=render(React.createElement(exports.MapPicker,{origin:places[0],destination:places[1],vehicleId:'owned',onOriginChange:p=>{chosen=p},onDestinationChange(){throw Error('Destination changed unexpectedly')}}));});
 fireEvent.change(ui.getByLabelText('Latitude'),{target:{value:''}});fireEvent.submit(ui.container.querySelector('form'));assert.equal(chosen,undefined);
 fireEvent.change(ui.getByLabelText('Latitude'),{target:{value:'91'}});fireEvent.submit(ui.container.querySelector('form'));assert.equal(chosen,undefined);
 fireEvent.change(ui.getByLabelText('Latitude'),{target:{value:'0'}});fireEvent.change(ui.getByLabelText('Longitude'),{target:{value:'0'}});fireEvent.submit(ui.container.querySelector('form'));assert.deepEqual(chosen,{lat:0,lng:0,label:'Entered origin'});
 cleanup();
});
test.after(()=>dom.window.close());


test('road geometry is plotted with intermediate coordinates rather than a straight endpoint line',async()=>{
 const geometry={type:'LineString',coordinates:[[72,21],[72.2,21.4],[72.5,21.6]]};let ui;
 try{await act(async()=>{ui=render(React.createElement(exports.MapPicker,{origin:{lat:21,lng:72,label:'start'},destination:{lat:21.6,lng:72.5,label:'end'},onOriginChange(){},onDestinationChange(){},roadRoutes:[{route_id:'road',geometry}],selectedRouteId:'road'}));});
 assert.deepEqual(connectors.at(-1).values,[[21,72],[21.4,72.2],[21.6,72.5]]);assert.match(ui.container.textContent,/1 road routes plotted/);
 }finally{cleanup();}
});
