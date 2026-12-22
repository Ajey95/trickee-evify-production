import assert from 'node:assert/strict';
import test from 'node:test';
import {mountStreetTiles,TILE_WAIT_MS} from '../lib/map-tiles.ts';

function harness() {
  const statuses=[];
  let handlers={}, mapEvents={}, pending=true, redrawn=0, removed=0, addedOn;
  const map={
    on(event,listener){mapEvents[event]=listener;},
    off(event){delete mapEvents[event];},
  };
  const leaflet={tileLayer(url,options){
    assert.equal(url,'https://tile.openstreetmap.org/{z}/{x}/{y}.png');
    assert.equal(options.updateWhenIdle,true);
    assert.equal(options.updateWhenZooming,false);
    return {
      on(events){handlers=events;},
      off(){handlers={};},
      addTo(instance){addedOn=instance;},
      remove(){removed++;},
      redraw(){redrawn++; pending=true;},
      isLoading(){return pending;},
    };
  }};
  const tiles=mountStreetTiles(leaflet,map,status=>statuses.push(status));
  return {tiles,status:()=>statuses.at(-1),count:()=>statuses.length,
    fire(event, tile){handlers[event]?.({tile});},
    settle(){pending=false;handlers.load?.();},
    move(){mapEvents.moveend?.();},
    redraws:()=>redrawn,removal:()=>removed,
    attached:()=>addedOn===map};
}

test('slow tiles recover in place, a manual retry keeps the attached map, and unmount cancels timers', t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const run=harness();
  assert.equal(run.status(),'loading');
  t.mock.timers.tick(TILE_WAIT_MS-1);
  assert.equal(run.status(),'loading');
  t.mock.timers.tick(1);
  assert.equal(run.status(),'slow');
  run.fire('tileload',{});
  run.settle();
  assert.equal(run.status(),'ready');
  run.tiles.retry();
  assert.equal(run.redraws(),1);
  assert.equal(run.attached(),true);
  assert.equal(run.status(),'loading');
  run.tiles.dispose();
  const count=run.count();
  t.mock.timers.tick(TILE_WAIT_MS);
  run.move();
  assert.equal(run.count(),count);
  assert.equal(run.removal(),1);
});

test('failed and incomplete tiles are shown as such and old failures clear on pan', ()=>{
  const run=harness();
  const failed={};
  run.fire('tileerror',failed);
  run.settle();
  assert.equal(run.status(),'unavailable');
  run.fire('tileload',{});
  run.settle();
  assert.equal(run.status(),'partial');
  run.fire('tileunload',failed);
  run.move();
  assert.equal(run.status(),'ready');
  run.tiles.dispose();
});
