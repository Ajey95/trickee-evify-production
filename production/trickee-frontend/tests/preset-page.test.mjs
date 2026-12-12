import test from 'node:test';
import assert from 'node:assert/strict';
import {presetPage} from '../fleet-release/lib/preset-page.mjs';

const points=Array.from({length:11215},(_,i)=>({label:i%2?'Arrival area':'Departure area',lat:i/100000,lng:76+i/100000}));
test('large saved-location history renders a bounded window while every point remains reachable',()=>{
  const rows=[];
  for(let page=0;page<Math.ceil(points.length/24);page++){
    const result=presetPage(points,'',page);assert.ok(result.rows.length<=24);rows.push(...result.rows);
  }
  assert.deepEqual(rows,points);
  assert.equal(presetPage(points,'',99999).rows.at(-1),points.at(-1));
});
test('search covers the entire history including offscreen coordinates and handles no matches',()=>{
  const result=presetPage(points,String(points.at(-1).lng),0);
  assert.ok(result.rows.includes(points.at(-1)));
  const departures=presetPage(points,'DEPARTURE',9999);assert.equal(departures.total,5608);
  assert.deepEqual(presetPage(points,'No such place').rows,[]);
  assert.equal(presetPage([]).page,0);
});
