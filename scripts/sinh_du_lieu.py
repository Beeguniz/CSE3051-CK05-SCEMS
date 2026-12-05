"""SCEMS synthetic dataset, original implementation. Python 3.10+; numpy/pandas."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def generate(root=ROOT):
    cfg=json.loads((root/'config/simulation.json').read_text())
    rng=np.random.default_rng(cfg['seed']); step=cfg['interval_minutes']; weeks=cfg['weeks']
    assert step==5 and weeks==8, 'V1 supports 8 weeks / 5 minutes'
    n=weeks*7*288; ts=pd.date_range(cfg['start_date'],periods=n,freq='5min',tz='Etc/GMT-7')
    stamps=ts.strftime('%Y-%m-%dT%H:%M:%S+07:00').to_numpy(); hours=np.arange(n)%288/12
    outdoor=28+4*np.sin(2*np.pi*(hours-8)/24)+np.repeat(rng.normal(0,1,56),288)+rng.normal(0,.2,n)
    dirs={k:root/'data'/k for k in ('raw','processed','labels','stress_test')}
    for p in dirs.values(): p.mkdir(parents=True,exist_ok=True)
    types=[(25,40,1.5,.3,.2,.05)]*10+[(45,70,3,.6,.4,.1)]*15+[(80,120,5,1,.8,.2)]*5
    rng.shuffle(types); rooms=[]; schedules=[]; frames=[]; events=[]; truth=[]; raw_extra=[]
    counts=cfg['event_counts']; planned={i:[] for i in range(8)}
    for kind,count in counts.items():
        # 20% test, 25% validation; remainder training; each kind represented.
        nt=round(count*.2); nv=round(count*.25)
        weeklist=list(rng.integers(0,5,count-nt-nv))+list(rng.integers(5,7,nv))+[7]*nt
        for w in weeklist: planned[w].append(kind)
    allocation=[[] for _ in range(30)]
    for w,kinds in planned.items():
        for kind in kinds: allocation[int(rng.integers(30))].append((w,kind))
    for r,(cap,area,ac_kw,light_kw,other_kw,base) in enumerate(types):
        b='ABC'[r//10]; rid=f'{b}{101+r%10}'; bid=f'B{r//10+1:03d}'
        rooms.append(dict(room_id=rid,building_id=bid,capacity=cap,area_m2=area,ac_kw=ac_kw,light_kw=light_kw,other_kw=other_kw,base_kw=base))
        scheduled=np.zeros(n,dtype=int); people=np.zeros(n,dtype=int)
        for day in range(56):
            if ts[day*288].dayofweek>=5 and rng.random()>.12: continue
            off=int(rng.choice([-6,0,6]))
            for start,end in [(90,114),(120,138),(156,180),(186,204)]:
                if rng.random()<.30: continue
                a=day*288+start+off; z=day*288+end+off
                expected=int(rng.integers(max(1,int(cap*.6)),cap+1)); scheduled[a:z]=1
                schedules.append(dict(room_id=rid,start_time=stamps[a],end_time=stamps[z],expected_students=expected))
                if rng.random()<.08: continue
                actual=int(np.clip(expected+rng.integers(-4,5),1,cap)); people[a:z]=np.clip(actual+rng.integers(-1,2,z-a),1,cap)
                people[a:a+2]=np.maximum(1,(actual*np.array([.35,.75])).astype(int)); people[z-2:z]=np.maximum(1,(actual*np.array([.75,.35])).astype(int))
        # Allow a short normal shutoff delay, distinct from waste events.
        occ=people>0; active=occ.copy(); active[1:] |= occ[:-1]
        ac=active & (outdoor>25); light=active.copy(); duty=np.clip(.58+.045*(outdoor-26)+.003*people+rng.normal(0,.06,n),.3,1)
        noise=rng.normal(0,.025,n); other=other_kw*(people/cap)
        clean_power=np.maximum(.001,base+ac*ac_kw*duty+light*light_kw+other+noise)
        power=clean_power.copy(); reserved=np.zeros(n,bool); drift=np.zeros(n); reported_people=people.copy(); missing=np.zeros(n,bool); invalid=np.zeros(n,bool); duplicate=np.zeros(n,bool); status=np.full(n,'OK',dtype=object)
        # Choose non-overlapping intervals, not across week boundaries.
        for week,kind in allocation[r]:
            limits={'AC_WASTE':(3,25),'LIGHT_WASTE':(3,37),'POWER_SPIKE':(1,7),'AFTER_HOURS':(6,37),'SENSOR_DRIFT':(24,145),'OCCUPANCY_FAULT':(3,19),'MISSING_DATA':(1,13),'DUPLICATE':(1,5),'INVALID_DATA':(1,5),'EXTRA_CLASS':(6,25)}
            lo,hi=limits[kind]; dur=int(rng.integers(lo,hi)); ws=week*2016; we=ws+2016
            for attempt in range(20000):
                a=int(rng.integers(ws,we-dur-1)); z=a+dur; sl=slice(a,z)
                if reserved[max(ws,a-2):min(we,z+2)].any(): continue
                if kind in ('AC_WASTE','LIGHT_WASTE','AFTER_HOURS','EXTRA_CLASS') and (active[sl].any() or scheduled[sl].any()): continue
                if kind=='AFTER_HOURS' and not np.all((hours[sl]>=18)|(hours[sl]<6)): continue
                if kind=='EXTRA_CLASS' and not np.all((hours[sl]>=8)&(hours[sl]<20)): continue
                if kind=='OCCUPANCY_FAULT' and not np.all(people[sl]>0): continue
                break
            else: raise RuntimeError(f'Cannot place {rid} {kind}')
            reserved[sl]=True; eid=f'E{len(events)+1:04d}'; before=power[sl].copy(); excess=0.
            if kind=='AC_WASTE': ac[sl]=True; power[sl]+=ac_kw*duty[sl]
            elif kind=='LIGHT_WASTE': light[sl]=True; power[sl]+=light_kw
            elif kind=='AFTER_HOURS': ac[sl]=True; light[sl]=True; power[sl]+=ac_kw*duty[sl]+light_kw
            elif kind=='POWER_SPIKE': power[sl]+=rng.uniform(.25,1.6)*ac_kw*rng.uniform(.8,1.2,dur)
            elif kind=='SENSOR_DRIFT': drift[sl]=np.linspace(0,rng.choice([-1,1])*rng.uniform(1,4),dur)
            elif kind=='OCCUPANCY_FAULT': reported_people[sl]=0
            elif kind=='MISSING_DATA': missing[sl]=True
            elif kind=='DUPLICATE': duplicate[sl]=True
            elif kind=='INVALID_DATA': invalid[sl]=True
            elif kind=='EXTRA_CLASS':
                people[sl]=int(rng.integers(2,cap+1)); reported_people[sl]=people[sl]; ac[sl]=outdoor[sl]>25; light[sl]=True
                power[sl]+=ac[sl]*ac_kw*duty[sl]+light_kw+other_kw*people[sl]/cap
            waste=kind in ('AC_WASTE','LIGHT_WASTE','AFTER_HOURS')
            if waste: excess=float(np.sum(power[sl]-before)/12)
            events.append(dict(event_id=eid,room_id=rid,event_type=kind,start_time=stamps[a],end_time=stamps[z],week=week+1,split='train' if week<5 else 'validation' if week<7 else 'test',duration_minutes=dur*5,is_waste=int(waste),is_power_anomaly=int(kind=='POWER_SPIKE'),excess_energy_kwh=round(excess,6)))
        temp=np.empty(n); t=27.; humidity=np.empty(n); hum=65.
        for j in range(n):
            t+=.025*(outdoor[j]-t)+.001*people[j]-.055*ac[j]*ac_kw*duty[j]+rng.normal(0,.035)
            temp[j]=t; hum+=.035*(65-hum)+.06*people[j]/cap-.12*ac[j]+rng.normal(0,.25); humidity[j]=np.clip(hum,35,90)
        df=pd.DataFrame(dict(timestamp=stamps,room_id=rid,building_id=bid,power_kw=np.round(power,4),energy_kwh=np.round(np.round(power,4)/12,6),temperature_c=np.round(temp+drift,2),outdoor_temp_c=np.round(outdoor,2),humidity_pct=np.round(humidity,2),occupancy_count=reported_people,scheduled=scheduled,ac_on=ac.astype(int),light_on=light.astype(int),sensor_status=status))
        truth.append(pd.DataFrame(dict(timestamp=stamps,room_id=rid,true_occupancy=people,true_temperature_c=np.round(temp,2),normal_power_kw=np.round(clean_power,4))))
        # Clean removes known malformed samples but preserves unflagged drift/occupancy faults.
        frames.append(df.loc[~(missing|invalid)].copy())
        raw=df.loc[~missing].copy(); raw.loc[invalid[~missing],'power_kw']=-1.; raw.loc[invalid[~missing],'energy_kwh']=-1/12
        raw_extra.append(pd.concat([raw,df.loc[duplicate]],ignore_index=True))
    def write(df,path): df.to_csv(path,index=False)
    clean=pd.concat(frames,ignore_index=True).sort_values(['timestamp','room_id']); raw=pd.concat(raw_extra,ignore_index=True).sort_values(['timestamp','room_id']); ev=pd.DataFrame(events).sort_values(['start_time','room_id']); rm=pd.DataFrame(rooms)
    write(pd.DataFrame([dict(building_id=f'B{i+1:03d}',building_name=f'Toa {b}') for i,b in enumerate('ABC')]),dirs['raw']/'toa_nha.csv'); write(rm,dirs['raw']/'phong_hoc.csv'); write(pd.DataFrame(schedules),dirs['raw']/'thoi_khoa_bieu.csv'); write(raw,dirs['raw']/'cam_bien_raw.csv'); write(clean,dirs['processed']/'cam_bien_clean.csv'); write(ev,dirs['labels']/'events.csv'); write(pd.concat(truth,ignore_index=True),dirs['labels']/'ground_truth.csv')
    for name,a,z in [('train',0,5),('validation',5,7),('test',7,8)]:
        end=stamps[z*2016] if z<8 else '9999'; part=clean[(clean.timestamp>=stamps[a*2016])&(clean.timestamp<end)]; write(part,dirs['processed']/f'{name}.csv')
    write(raw[raw.duplicated(['timestamp','room_id'],keep=False)|(raw.power_kw<0)],dirs['stress_test']/'malformed_samples.csv')
    # Small SQL fixture, independent of main experiment.
    write(pd.DataFrame({'timestamp':stamps[:6],'room_id':'A101','power_kw':[3,3,3,3,3,.12],'energy_kwh':[.25,.25,.25,.25,.25,.01],'occupancy_count':[25,25,0,0,0,0],'ac_on':[1,1,1,1,1,0]}),root/'data/tap_nho.csv')
    print(f'Generated {30*n} expected samples, {len(raw)} raw, {len(clean)} clean, {len(ev)} events')

if __name__=='__main__':
    generate()
