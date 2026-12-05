"""Validate generated files and save reproducible quality report."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]

def validate(root=ROOT):
    d=root/'data'; raw=pd.read_csv(d/'raw/cam_bien_raw.csv'); clean=pd.read_csv(d/'processed/cam_bien_clean.csv'); rooms=pd.read_csv(d/'raw/phong_hoc.csv'); ev=pd.read_csv(d/'labels/events.csv'); gt=pd.read_csv(d/'labels/ground_truth.csv'); schedule=pd.read_csv(d/'raw/thoi_khoa_bieu.csv'); cfg=json.loads((root/'config/simulation.json').read_text())
    keys=['timestamp','room_id']; expected=30*8*7*288; checks={}
    def check(name,value): checks[name]=bool(value)
    check('30 rooms, 3 buildings',len(rooms)==30 and rooms.building_id.nunique()==3)
    check('expected ground truth count',len(gt)==expected and not gt.duplicated(keys).any())
    check('300 events and exact configured counts',len(ev)==300 and ev.event_type.value_counts().to_dict()==cfg['event_counts'])
    check('clean unique keys',not clean.duplicated(keys).any())
    check('valid room and building',clean.merge(rooms[['room_id','building_id']],on=['room_id','building_id']).shape[0]==len(clean))
    check('nonnegative clean power',clean.power_kw.ge(0).all())
    check('energy conversion',np.allclose(clean.energy_kwh,clean.power_kw/12,atol=5.1e-7,rtol=0))
    check('valid humidity and occupancy',clean.humidity_pct.between(0,100).all() and clean.merge(rooms[['room_id','capacity']],on='room_id').eval('0 <= occupancy_count <= capacity').all())
    check('valid binary flags',clean[['ac_on','light_on','scheduled']].isin([0,1]).all().all())
    check('clean no nulls',not clean.isna().any().any())
    check('no labels in feature files',not set(['event_id','event_type','is_waste','is_power_anomaly','excess_energy_kwh','true_occupancy','true_temperature_c','normal_power_kw'])&set(clean.columns))
    check('timestamps valid and on five-minute grid',pd.to_datetime(clean.timestamp,utc=True).dt.minute.mod(5).eq(0).all())
    check('event intervals positive', (pd.to_datetime(ev.end_time)>pd.to_datetime(ev.start_time)).all())
    check('events nonoverlap',all((g.start_time.iloc[1:].to_numpy()>=g.end_time.iloc[:-1].to_numpy()).all() for _,g in ev.sort_values('start_time').groupby('room_id')))
    split={}; parts=[]; prev=None
    for name in ['train','validation','test']:
        p=pd.read_csv(d/f'processed/{name}.csv'); parts.append(p); split[name]={'rows':len(p),'first':p.timestamp.min(),'last':p.timestamp.max(),'events':int((ev.split==name).sum()),'waste_events':int(((ev.split==name)&(ev.is_waste==1)).sum())}; check(name+' chronological separation',prev is None or prev<p.timestamp.min()); prev=p.timestamp.max()
    check('splits reconstruct clean',pd.concat(parts,ignore_index=True).equals(clean))
    missing_count=int(ev.loc[ev.event_type=='MISSING_DATA','duration_minutes'].sum()/5); invalid_count=int(ev.loc[ev.event_type=='INVALID_DATA','duration_minutes'].sum()/5); duplicate_count=int(ev.loc[ev.event_type=='DUPLICATE','duration_minutes'].sum()/5)
    check('missing row accounting',expected-len(raw.drop_duplicates(keys))==missing_count)
    check('invalid row accounting',int(raw.power_kw.lt(0).sum())==invalid_count)
    check('duplicate row accounting',int(raw.duplicated(keys).sum())==duplicate_count)
    check('clean row accounting',len(clean)==expected-missing_count-invalid_count)
    check('test contains all event types',ev.loc[ev.split=='test','event_type'].nunique()==10)
    check('test has >=30 waste events',split['test']['waste_events']>=30)
    # verify injected waste against actual input and independent baseline
    merged=clean.merge(gt,on=keys); ok=True
    for e in ev[ev.is_waste==1].itertuples():
        rows=merged[(merged.room_id==e.room_id)&(merged.timestamp>=e.start_time)&(merged.timestamp<e.end_time)]
        ok &= len(rows)==e.duration_minutes//5 and rows.true_occupancy.eq(0).all() and rows.scheduled.eq(0).all() and abs((rows.power_kw-rows.normal_power_kw).sum()/12-e.excess_energy_kwh)<.002
    check('all waste labels consistent with actual input and baseline',ok)
    report={'expected_samples':expected,'raw_rows':len(raw),'clean_rows':len(clean),'missing_rows':missing_count,'duplicate_rows':duplicate_count,'invalid_rows':invalid_count,'schedule_rows':len(schedule),'event_counts':cfg['event_counts'],'splits':split,'checks':checks,'passed':sum(checks.values()),'total_checks':len(checks),'simulated_waste_kwh':round(float(ev.excess_energy_kwh.sum()),3)}
    (root/'docs/data_quality_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2)); assert all(checks.values())
    return report
if __name__=='__main__': validate()
