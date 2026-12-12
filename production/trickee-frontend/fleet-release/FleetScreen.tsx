'use client';
import React from 'react';
import dynamic from 'next/dynamic';
import {FleetEnergyPlanning} from './components/fleet/FleetEnergyPlanning';
import {useFleetWorkspace} from './components/fleet/FleetWorkspaceBoundary';
import {usePathname} from 'next/navigation';
import Screen0 from './app/(dashboard)/fleet/page';
// This dispatcher lives in the shared layout. Keep unopened screens out of its initial bundle.
const loading=()=> <p role="status" className="p-6">Loading page…</p>;
const Screen1=dynamic(()=>import('./app/(dashboard)/vehicle/page'),{loading});
const Screen2=dynamic(()=>import('./app/(dashboard)/vehicle/[id]/page'),{loading});
const Screen3=dynamic(()=>import('./app/(dashboard)/trips/page'),{loading});
const Screen4=dynamic(()=>import('./app/(dashboard)/map/page'),{loading});
const Screen5=dynamic(()=>import('./app/(dashboard)/ai/page'),{loading});
const Screen6=dynamic(()=>import('./app/(dashboard)/decisions/page'),{loading});
const Screen7=dynamic(()=>import('./app/(dashboard)/routes/page'),{loading});
const Screen8=dynamic(()=>import('./app/(dashboard)/schedule/page'),{loading});
const Screen9=dynamic(()=>import('./app/(dashboard)/impact/page'),{loading});
const Screen10=dynamic(()=>import('./app/(dashboard)/scorecards/page'),{loading});
const Screen11=dynamic(()=>import('./app/(dashboard)/reports/page'),{loading});
const Screen12=dynamic(()=>import('./app/(dashboard)/alerts/page'),{loading});
const Screen13=dynamic(()=>import('./app/(dashboard)/data-quality/page'),{loading});
export function FleetScreen({children}:{children:React.ReactNode}){const path=usePathname();const workspace=useFleetWorkspace();if(!workspace)return children;if(path==='/fleet')return <Screen0/>;if(path==='/vehicle')return <><FleetEnergyPlanning/><Screen1/></>;if(path.startsWith('/vehicle/'))return <><FleetEnergyPlanning/><Screen2/></>;if(path==='/trips')return <Screen3/>;if(path==='/map')return <Screen4/>;if(path==='/ai')return <Screen5/>;if(path==='/decisions')return <Screen6/>;if(path==='/routes')return <><FleetEnergyPlanning/><Screen7/></>;if(path==='/schedule')return <Screen8/>;if(path==='/impact')return <Screen9/>;if(path==='/scorecards')return <Screen10/>;if(path==='/reports')return <Screen11/>;if(path==='/alerts')return <Screen12/>;if(path==='/data-quality')return <Screen13/>;return children;}
