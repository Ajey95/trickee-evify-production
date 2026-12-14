"""Deterministic full-day engineering plans; no dispatch, payment or GPS claims."""
from datetime import date, datetime, timedelta
from decimal import Decimal as D, ROUND_CEILING
from hashlib import sha256
import json
import math
from statistics import median
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.services.soc_energy_planning import calculate_plan, number

TZ=ZoneInfo('Asia/Kolkata')
VERSION='fleet-week-plan-v2'
IDLE_KW=D('.06')
PARKED_KW=D('.003')


def decimal_text(value,places=6):
    return str(value.quantize(D(10)**-places)) if value is not None else None


def minute(value):
    if value=='24:00':return 1440
    bits=value.split(':')
    if len(bits)!=2 or not all(x.isdigit() for x in bits):raise ValueError('Use HH:MM')
    hour,part=map(int,bits)
    if not 0<=hour<24 or not 0<=part<60:raise ValueError('Use a valid time')
    return hour*60+part


class Point(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    lat:float=Field(ge=-90,le=90)
    lng:float=Field(ge=-180,le=180)
    label:str=Field(default='Planning point',max_length=180)


class DayTerms(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    date:date
    working:bool=True
    start:str=Field(default='09:00',max_length=5)
    end:str=Field(default='19:00',max_length=5)
    distance_km:D|None=Field(default=None,ge=0,le=500,decimal_places=2)

    @model_validator(mode='after')
    def shift(self):
        begin,finish=minute(self.start),minute(self.end)
        if finish<=begin or finish-begin<60:raise ValueError('Choose a shift of at least one hour within the same calendar day; split overnight shifts across adjacent days')
        return self


class WeekTerms(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    vehicle_id:str=Field(min_length=1,max_length=64)
    start_date:date
    history_start:date=date(2026,10,26)
    history_end:date=date(2026,12,6)
    opening_soc:D|None=Field(default=None,ge=0,le=100,decimal_places=2)
    reserve_pct:D=Field(default=D(15),ge=5,le=50,decimal_places=2)
    charger_kw:D=Field(default=D('2.2'),ge=D('.2'),le=150,decimal_places=2)
    charging_enabled:bool=True
    mid_shift_charging:bool=True
    tariff_per_kwh:D|None=Field(default=None,ge=0,le=100,decimal_places=2)
    leg_km:D|None=Field(default=None,gt=0,le=250,decimal_places=2)
    use_planning_coordinates:bool=False
    origin:Point|None=None
    destination:Point|None=None
    rotate_destinations:bool=False
    days:list[DayTerms]=Field(default_factory=list,max_length=7)

    @model_validator(mode='after')
    def dates(self):
        if self.history_end<self.history_start or (self.history_end-self.history_start).days>365:raise ValueError('Choose up to 366 days of source history')
        dates=[d.date for d in self.days]
        if len(set(dates))!=len(dates) or any(not self.start_date<=d<self.start_date+timedelta(days=7) for d in dates):raise ValueError('Day overrides must be unique dates inside the selected week')
        if self.use_planning_coordinates and (self.origin is None or self.destination is None):raise ValueError('Select both planning endpoints before assuming their geography')
        return self


def route_distance(a,b):
    """Explicit conditional geography, never a measured road or historical distance."""
    r1,r2=math.radians(a['lat']),math.radians(b['lat']);delta=math.radians(b['lng']-a['lng'])
    h=math.sin((r2-r1)/2)**2+math.cos(r1)*math.cos(r2)*math.sin(delta/2)**2
    return D(str(6371*2*math.asin(min(1,math.sqrt(max(0,h))))))*D('1.30')


def stable(vehicle,day,label,low,high):
    return low+int(sha256(f'{vehicle}:{day}:{label}'.encode()).hexdigest()[:8],16)%(high-low+1)


def charging_steps(stock,amount,capacity,wall_kw,efficiency):
    """Declared engineering curve: at most 0.5C wall power, half power above 80%."""
    amount=max(D(0),min(amount,capacity*D('.95')-stock)).quantize(D('.000001'))
    power=min(wall_kw,capacity*D('.5'));steps=[]
    while amount>0:
        knee=capacity*(D('.8') if stock<capacity*D('.8') else D('.95'))
        gain=min(amount,knee-stock)
        if gain<=0:break
        phase_power=power if stock<capacity*D('.8') else power/2
        minutes=int((gain/(phase_power*efficiency)*60).to_integral_value(rounding=ROUND_CEILING))
        steps.append((gain,minutes,phase_power));stock+=gain;amount-=gain
    return steps


def activity_samples(events,day_open,capacity,when,at_minutes):
    midnight=datetime.combine(when,datetime.min.time(),TZ);samples=[]
    for at in sorted(at_minutes):
        balance=day_open;activity='parked'
        for item in events:
            portion=D(max(0,min(at,item['end_minute'])-item['start_minute']))/D(item['end_minute']-item['start_minute'])
            balance+=(number(item['added_kwh'])-number(item['used_kwh']))*portion
            if item['start_minute']<=at<item['end_minute']:activity=item['kind']
        samples.append(dict(hour='24:00' if at==1440 else f'{at//60:02d}:{at%60:02d}',time=int((midnight+timedelta(minutes=at)).timestamp()*1000),soc=decimal_text(balance/capacity*100,2),activity=activity))
    return samples


def build_week(context,terms,now,*,start_minute=0,day_count=7,history_variation=True,charging_breaks=False):
    if not 0<=start_minute<1440 or not 1<=day_count<=7:raise ValueError('Invalid planning window')
    today=now.astimezone(TZ).date()
    if not today<=terms.start_date<=today+timedelta(days=90):raise ValueError('Planning starts today or within the next 90 days in Asia/Kolkata')
    baseline=context['inventory']
    opening=terms.opening_soc if terms.opening_soc is not None else number(baseline.get('baseline_soc'))
    if opening is None:raise ValueError('Enter a planning opening SOC; no dated inventory is available')
    initial={**baseline,'baseline_soc':str(opening),'baseline_at':now.isoformat()}
    base=calculate_plan(initial,{},0,terms.reserve_pct,now)
    if base['status']!='available':raise ValueError('Battery capacity and consumption need verification before a week can be calculated')
    capacity=number(base['capacity_kwh']);rate=number(base['planning_wh_per_km'])/1000
    reserve=capacity*terms.reserve_pct/100;maximum=capacity*D('.95')
    stock=(capacity*opening/100).quantize(D('.000001'))
    efficiency=number(base['charge']['charging_efficiency'])
    minimum_topup=max(D('.15'),capacity*D('.05'))
    tariff=terms.tariff_per_kwh if terms.tariff_per_kwh is not None else number(context.get('tariff_per_kwh'))
    samples=context['history'];positive=[r for r in samples if number(r.get('km')) is not None]
    if not positive:raise ValueError('Work-distance history needs verification; no daily work is invented')
    typical=number(context.get('typical_leg_km')) or D(6)
    pace=number(context.get('speed_kmh')) or D(22)
    pace=max(D(8),min(D(45),pace))
    places=context.get('locations') or []
    origin=terms.origin.model_dump() if terms.origin else (places[0] if places else None)
    destination=terms.destination.model_dump() if terms.destination else (places[1] if len(places)>1 else origin)
    position=origin
    overrides={d.date:d for d in terms.days};days=[]
    for index in range(day_count):
        when=terms.start_date+timedelta(days=index)
        settings=overrides.get(when) or DayTerms(date=when,working=when.weekday()!=6)
        group=[r for r in positive if date.fromisoformat(r['date']).weekday()==when.weekday()]
        pool=group if len(group)>=3 else positive
        daily=median([number(r['km']) for r in pool])
        # Stable vehicle/day demand variation is an explicit estimate, not new provider work.
        variation=D(92+int(sha256((terms.vehicle_id+str(when)).encode()).hexdigest()[:6],16)%17)/100 if history_variation else D(1)
        wanted=(daily*variation).quantize(D('.01')) if settings.working else D(0)
        day_origin=position
        dest=places[index%len(places)] if terms.rotate_destinations and places else destination
        same=lambda a,b:bool(a and b and a['lat']==b['lat'] and a['lng']==b['lng'])
        if same(day_origin,dest):
            dest=next((p for p in [origin,destination]+places if p and not same(day_origin,p)),dest)
        leg=terms.leg_km or typical;distance_basis='Own-history work allocation'
        if terms.use_planning_coordinates and terms.leg_km is None:
            leg=max(D('.1'),route_distance(day_origin,dest)).quantize(D('.01'))
            if leg>250:raise ValueError('Assumed coordinates imply a work leg above 250 km; verify the points or enter a bounded work-leg distance')
            distance_basis='Assumed planning geography: straight-line distance × 1.30; not road routing'
        if terms.leg_km is not None:distance_basis='User-entered work-leg distance'
        if (terms.leg_km is not None or terms.use_planning_coordinates) and settings.distance_km is None and wanted>0:
            wanted=leg*max(1,int((wanted/leg).to_integral_value()))
        if settings.distance_km is not None:wanted=settings.distance_km if settings.working else D(0)
        leg=max(D('.1'),leg,wanted/48 if wanted else D('.1')).quantize(D('.01'),rounding=ROUND_CEILING)
        begin,finish=minute(settings.start),minute(settings.end)
        window_start=start_minute if index==0 else 0
        if window_start>=finish:wanted=D(0)
        elif window_start>begin and settings.distance_km is None:
            wanted=(wanted*D(finish-window_start)/D(finish-begin)).quantize(D('.01'))
        day_open=stock;events=[];reasons=[];done=D(0);cursor=window_start;travel=0;wall_total=D(0);delivered=D(0);used=D(0)
        def event(kind,end,energy=None,added=D(0),km=D(0),a=None,b=None,note=''):
            nonlocal cursor,stock,used,delivered,position
            if end<=cursor:return
            if energy is None:
                load=PARKED_KW if kind in ('parked','break') else IDLE_KW if kind in ('waiting','work_stop','inspection') else D(0)
                energy=load*D(end-cursor)/60
            energy=energy.quantize(D('.000001'));added=added.quantize(D('.000001'))
            if energy>stock:
                if kind=='driving':raise ValueError('The planned driving energy exceeds the available battery')
                energy=stock
                if 'Assumed auxiliaries cannot continue after the battery is empty.' not in reasons:reasons.append('Assumed auxiliaries cannot continue after the battery is empty.')
            before=stock;stock+=added-energy;used+=energy;delivered+=added
            if b is not None:position=b
            wall=added/efficiency if kind=='charging' else D(0)
            events.append(dict(kind=kind,rest_overlap_minutes=0,start_minute=cursor,end_minute=end,start=f'{cursor//60:02d}:{cursor%60:02d}',end='24:00' if end==1440 else f'{end//60:02d}:{end%60:02d}',used_kwh=decimal_text(energy),added_kwh=decimal_text(added),wall_kwh=decimal_text(wall),wall_kw=decimal_text(wall*60/D(end-cursor),3) if kind=='charging' else None,distance_km=decimal_text(km,2),opening_kwh=decimal_text(before),closing_kwh=decimal_text(stock),start_soc=decimal_text(before/capacity*100,2),end_soc=decimal_text(stock/capacity*100,2),origin=a if a is not None else position,destination=b,evidence_status='estimated',note=note))
            cursor=end
        def charge(amount,end_limit,rest_minutes=0,partial=False,opportunity=False):
            nonlocal wall_total
            steps=charging_steps(stock,amount,capacity,terms.charger_kw,efficiency)
            if not steps or cursor>=end_limit or (not partial and cursor+sum(s[1] for s in steps)>end_limit):return False
            for gain,duration,power in steps:
                if cursor>=end_limit:break
                available=min(duration,end_limit-cursor)
                if available<duration:gain=gain*D(available)/D(duration)
                duration=available
                wall_total+=gain/efficiency
                note='Planned charging break, conditional on plugging in and charger access; not a recorded visit. ' if opportunity else ''
                event('charging',cursor+duration,added=gain,a=position,note=note+f'Planned top-up at the current assumed endpoint; wall power at most {power} kW. Assumed 0.5C cap and half power above 80%; not an OEM charging curve. No visit, payment or followed recommendation is established.')
                events[-1]['rest_overlap_minutes']=min(rest_minutes,duration)
                rest_minutes=max(0,rest_minutes-duration)
            return True
        if wanted>0:
            target=min(capacity*D('.85'),reserve+wanted*rate+D('.15'))
            need=max(D(0),target-max(D(0),stock-PARKED_KW*D(begin)/60))
            duration=sum(s[1] for s in charging_steps(stock,need,capacity,terms.charger_kw,efficiency))
            if terms.charging_enabled and need>=minimum_topup and duration and duration<=max(0,begin-15):
                event('parked',begin-15-duration,note='Planned overnight parking; assumed 3 W standby load.')
                charge(max(D(0),target-stock),begin-15)
            event('parked',begin,note='Planned rest before shift; not an observed stationary period.')
            check=stable(terms.vehicle_id,when,'inspection',12,18)
            event('inspection',min(begin+check,finish),note='Planned pre-shift checks; assumed 60 W active auxiliaries.')
            lunch=False;afternoon_topup=False;count=0
            planned_legs=max(1,min(48,int((wanted/leg).to_integral_value(rounding=ROUND_CEILING))))
            meal_at=begin+int((finish-begin)*.45)+stable(terms.vehicle_id,when,'meal-start',-15,15)
            meal_minutes=stable(terms.vehicle_id,when,'meal-length',35,55)
            while done<wanted and cursor<finish and count<48:
                if not lunch and cursor>=meal_at:
                    # Share break time with optional top-ups or the existing reserve-based plan.
                    need=min(capacity*D('.85'),reserve+(wanted-done)*rate+D('.12'))-stock
                    if charging_breaks and terms.charging_enabled and terms.mid_shift_charging:
                        # Optional operator plan: use planned break time and battery headroom.
                        before_charge=cursor
                        headroom=max(D(0),capacity*D('.80')-stock)
                        if headroom>=minimum_topup:
                            charge(headroom,min(finish,cursor+min(30,meal_minutes)),meal_minutes,partial=True,opportunity=True)
                        if cursor-before_charge<meal_minutes:event('break',min(finish,before_charge+meal_minutes),note='Planned meal/rest period; charging uses this same break time once.')
                    elif terms.charging_enabled and terms.mid_shift_charging and need>=minimum_topup:
                        before_charge=cursor
                        charge(need,finish,meal_minutes)
                        if cursor-before_charge<meal_minutes:event('break',min(finish,before_charge+meal_minutes),note='Powered-off rest after a planned top-up; assumed 3 W standby.')
                    else:event('break',min(finish,cursor+meal_minutes),note='Assumed meal/rest period; not an observed driver break.')
                    lunch=True
                # Spread departures over the shift; waiting/parking uses time, not invented work.
                slot=begin+15+int(count/max(1,planned_legs)*max(0,finish-begin-60))
                slot=min(finish,slot+stable(terms.vehicle_id,when,f'departure-{count}',-8,8))
                gap=max(0,slot-cursor)
                if gap:
                    gap_end=cursor+gap
                    headroom=max(D(0),capacity*D('.80')-stock)
                    if charging_breaks and terms.charging_enabled and terms.mid_shift_charging and not afternoon_topup and cursor>=begin+int((finish-begin)*.7) and gap>=10 and headroom>=minimum_topup:
                        afternoon_topup=charge(headroom,min(gap_end,cursor+20),min(gap,20),partial=True,opportunity=True)
                        gap=gap_end-cursor
                    idle=min(gap,stable(terms.vehicle_id,when,f'waiting-{count}',8,26))
                    event('parked',cursor+gap-idle,note='Assumed powered-off parking between work opportunities; purpose unconfirmed.')
                    event('waiting',cursor+idle,note='Planned powered-on waiting for a work opportunity; assumed 60 W load. No actual order or waiting reason is established.')
                km=min(leg,wanted-done)
                if terms.leg_km is None and not terms.use_planning_coordinates:
                    km=min(wanted-done,(leg*D(stable(terms.vehicle_id,when,f'leg-{count}',70,135))/100).quantize(D('.01')))
                peak=D('1.15') if 8<=cursor//60<10 or 17<=cursor//60<20 else D(1)
                traffic=D(stable(terms.vehicle_id,when,f'pace-{count}',94,112))/100
                duration=max(1,int((km/pace*60*peak*traffic).to_integral_value(rounding=ROUND_CEILING)))
                stop=stable(terms.vehicle_id,when,f'turnaround-{count}',4,16)
                energy=km*rate;wait_energy=IDLE_KW*D(stop)/60
                if reserve+energy+wait_energy>maximum:
                    reasons.append('A requested work leg exceeds a single-charge reserve budget; an independently verified intermediate charge or shorter leg is required.');break
                if stock<reserve+energy+wait_energy:
                    target=min(maximum,max(capacity*D('.80'),reserve+energy+wait_energy+D('.05')))
                    needed=max(D(0),target-stock)
                    charging_minutes=sum(s[1] for s in charging_steps(stock,needed,capacity,terms.charger_kw,efficiency))
                    if not terms.charging_enabled or not terms.mid_shift_charging or cursor+charging_minutes+duration+stop>finish:
                        reasons.append('Remaining shift energy or charging time cannot cover the requested work at the selected reserve.');break
                    charge(needed,finish)
                if cursor+duration+stop>finish:
                    reasons.append('Requested work exceeds the remaining shift time.');break
                a,b=(day_origin,dest) if count%2==0 else (dest,day_origin)
                event('driving',cursor+duration,energy=energy,km=km,a=a,b=b,note=distance_basis+'; net consumption includes the retained regen effect and one 15% energy margin.')
                travel+=duration;done+=km;count+=1
                event('work_stop',cursor+stop,energy=wait_energy,a=b,note='Estimated vehicle-specific 4–16 minute turnaround; not a confirmed paying journey or stop reason.')
            if not lunch and cursor+meal_minutes<=finish:
                event('parked',max(cursor,min(finish-meal_minutes,meal_at)),a=position,note='Unallocated shift time before planned rest.')
                event('break',cursor+meal_minutes,a=position,note='Assumed meal/rest period; powered-off standby only.')
            event('parked',finish,a=position,note='Unallocated shift time; no additional work is assumed.')
        tomorrow=when+timedelta(days=1);next_terms=overrides.get(tomorrow) or DayTerms(date=tomorrow,working=tomorrow.weekday()!=6)
        if index<6 and next_terms.working and terms.charging_enabled:
            next_group=[r for r in positive if date.fromisoformat(r['date']).weekday()==tomorrow.weekday()]
            next_daily=median([number(r['km']) for r in (next_group if len(next_group)>=3 else positive)])
            next_variation=D(92+int(sha256((terms.vehicle_id+str(tomorrow)).encode()).hexdigest()[:6],16)%17)/100 if history_variation else D(1)
            next_km=next_terms.distance_km if next_terms.distance_km is not None else (next_daily*next_variation).quantize(D('.01'))
            target=min(capacity*D('.85'),reserve+next_km*rate+D('.15')) if next_km>0 else D(0)
            if target-stock>=minimum_topup:
                event('parked',min(1440,max(cursor,1080 if wanted==0 else cursor)+stable(terms.vehicle_id,when,'evening-rest',35,75)),note='Assumed evening parking before plugging in for the next workday.')
                if not charge(target-stock,1440):reasons.append('The planned overnight top-up does not fit before midnight; tomorrow must allow charging or less work.')
        event('parked',1440,note='Planned powered-off parking/rest with assumed 3 W standby; no recorded activity is implied.')
        hour_marks={window_start}|{m for m in range(0,1441,60) if m>=window_start}
        hours=activity_samples(events,day_open,capacity,when,hour_marks)
        timeline=activity_samples(events,day_open,capacity,when,hour_marks|{e['start_minute'] for e in events}|{e['end_minute'] for e in events})
        activity_minutes={kind:sum(e['end_minute']-e['start_minute'] for e in events if e['kind']==kind) for kind in ('driving','waiting','work_stop','charging','parked','break','inspection')}
        charge_count=sum(e['kind']=='charging' and (i==0 or events[i-1]['kind']!='charging') for i,e in enumerate(events))
        minimum=min([day_open,stock]+[number(e['closing_kwh']) for e in events])
        if minimum<reserve:reasons.append('Planned idle/standby use exhausts the selected reserve margin; allow additional charging or review the plan.')
        state='needs_review' if done<wanted or reasons else 'rest_day' if wanted==0 else 'within_budget'
        if done<wanted and not reasons:reasons.append('Requested work was not fully allocated within the bounded shift.')
        days.append(dict(date=str(when),working=settings.working,shift_start=settings.start,shift_end=settings.end,distance_km=decimal_text(done,2),requested_km=decimal_text(wanted,2),unserved_km=decimal_text(wanted-done,2),driving_minutes=travel,opening_kwh=decimal_text(day_open),closing_kwh=decimal_text(stock),opening_soc=decimal_text(day_open/capacity*100,2),closing_soc=decimal_text(stock/capacity*100,2),minimum_soc=decimal_text(minimum/capacity*100,2),used_kwh=decimal_text(used),added_kwh=decimal_text(delivered),wall_kwh=decimal_text(wall_total),charging_cost=decimal_text(wall_total*tariff,2) if tariff is not None else '0.00' if wall_total==0 else None,status=state,reasons=reasons,origin=day_origin,destination=dest,closing_location=position,activities=events,hours=hours,soc_timeline=timeline,activity_minutes=activity_minutes,charging_sessions=charge_count,rest_during_charging_minutes=sum(e.get('rest_overlap_minutes',0) for e in events),evidence_status='estimated',basis='Estimated from own covered distance; partial-day demand remains uncertain' if any(r.get('partial_coverage') for r in pool) else 'Own weekday median' if len(group)>=3 else 'Own-history pooled median',distance_basis=distance_basis))
    content=dict(version=VERSION,inputs=terms.model_dump(mode='json'),source=context['source'])
    identity=sha256(json.dumps(content,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    sum_field=lambda key:decimal_text(sum((number(d[key]) for d in days),D(0)),6 if key in {'used_kwh','added_kwh','wall_kwh'} else 2)
    return dict(plan_id=identity,version=VERSION,calculated_at=now.isoformat(),timezone='Asia/Kolkata',currency='INR',vehicle=context['vehicle'],source=context['source'],inputs=terms.model_dump(mode='json'),method='Vehicle/day-specific engineering schedule from own-history work distance, varied driving/idle/parking blocks and need-based charging. Battery graph uses activity boundaries and carries continuously across midnight. No seven-day ML accuracy claim.',decision_authorized=False,source_status='estimated',assumptions=dict(capacity_kwh=str(capacity),consumption_wh_per_km=base['consumption_wh_per_km'],planning_wh_per_km=base['planning_wh_per_km'],energy_margin_pct=15,charging_efficiency=str(efficiency),charger_kw=str(terms.charger_kw),maximum_wall_kw=decimal_text(min(terms.charger_kw,capacity*D('.5')),3),minimum_topup_kwh=decimal_text(minimum_topup),reserve_pct=str(terms.reserve_pct),tariff_per_kwh=str(tariff) if tariff is not None else None,tariff_basis='User-entered planning rate' if terms.tariff_per_kwh is not None else context.get('tariff_basis'),opening_basis='User-entered' if terms.opening_soc is not None else 'Dated estimated inventory',opening_as_of=baseline.get('baseline_at'),peak_time_factor='1.15',auxiliary_kw='0.06',parked_loss='Assumed 3 W standby; no driving energy is assigned to parking',charging_curve='Assumed maximum 0.5C wall power, half power above 80%; not an OEM curve',turnaround='Deterministic vehicle/day 4–16 min; waiting purpose unconfirmed',rest_break='35–55 min; charging can use the same time once',demand='Own-history distance spread across the shift; variable legs and 8–26 min powered-on demand waits',geography='Unconfirmed; coordinate-distance mode is an explicit planning assumption',regen='Already included in the own-history net consumption; no second deduction'),days=days,summary=dict(distance_km=sum_field('distance_km'),requested_km=sum_field('requested_km'),unserved_km=sum_field('unserved_km'),used_kwh=sum_field('used_kwh'),added_kwh=sum_field('added_kwh'),wall_kwh=sum_field('wall_kwh'),charging_cost=sum_field('charging_cost') if all(d['charging_cost'] is not None for d in days) else None,driving_minutes=sum(d['driving_minutes'] for d in days),activity_minutes={kind:sum(d['activity_minutes'][kind] for d in days) for kind in ('driving','waiting','work_stop','charging','parked','break','inspection')},charging_sessions=sum(d['charging_sessions'] for d in days),review_days=sum(d['status']=='needs_review' for d in days)),notes=['Future work, waiting, charging and locations are estimates or user assumptions; no dispatch, physical session, payment or passenger trip is confirmed.','Battery closing quantity carries into the next day. Wall purchases include charging losses once; net driving consumption includes regen once.','The retained effective charging rate is a planning assumption, not proof of a station visit or geographic tariff eligibility.','Within planning budget is conditional on assumed charging access and work availability; current vehicle readiness must be checked separately.'])
