'use client';
import React from 'react';
import {useFleetWorkspace} from './components/fleet/FleetWorkspaceBoundary';
import {usePathname} from 'next/navigation';
import Screen0 from './app/(dashboard)/fleet/page';
import Screen1 from './app/(dashboard)/vehicle/page';
import Screen2 from './app/(dashboard)/vehicle/[id]/page';
import Screen3 from './app/(dashboard)/trips/page';
import Screen4 from './app/(dashboard)/map/page';
import Screen5 from './app/(dashboard)/ai/page';
import Screen6 from './app/(dashboard)/decisions/page';
import Screen7 from './app/(dashboard)/routes/page';
import Screen8 from './app/(dashboard)/schedule/page';
import Screen9 from './app/(dashboard)/impact/page';
import Screen10 from './app/(dashboard)/scorecards/page';
import Screen11 from './app/(dashboard)/reports/page';
import Screen12 from './app/(dashboard)/alerts/page';
import Screen13 from './app/(dashboard)/data-quality/page';
export function FleetScreen({children}:{children:React.ReactNode}){const path=usePathname();const workspace=useFleetWorkspace();if(!workspace)return children;if(path==='/fleet')return <Screen0/>;if(path==='/vehicle')return <Screen1/>;if(path.startsWith('/vehicle/'))return <Screen2/>;if(path==='/trips')return <Screen3/>;if(path==='/map')return <Screen4/>;if(path==='/ai')return <Screen5/>;if(path==='/decisions')return <Screen6/>;if(path==='/routes')return <Screen7/>;if(path==='/schedule')return <Screen8/>;if(path==='/impact')return <Screen9/>;if(path==='/scorecards')return <Screen10/>;if(path==='/reports')return <Screen11/>;if(path==='/alerts')return <Screen12/>;if(path==='/data-quality')return <Screen13/>;return children;}
