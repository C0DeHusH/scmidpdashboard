"""One active weekly plan and immutable closing snapshots."""
from datetime import date, timedelta
from . import allocation as a, monitor

def monday(day):
    return (day-timedelta(days=day.weekday())).isoformat()

def status(row):
    qty=row['quantity']
    done=row.get('delivered',0)
    return {**row,'carried':row.get('carried',0),'delivered':done,'pending':qty-done,
            'status':'Delivered' if done==qty else 'Partial' if done else 'Pending'}

def active(plan,refs,today):
    items=[]
    for row,normalized in zip(plan['rows'],a.normalize_rows(plan['rows'],refs)):
        items.append(status({**row,**normalized}))
    rows=[]
    for r in a.enrich(items,refs):
        snap=r.get('snapshot',{})
        r.update({k:v for k,v in snap.items() if k!='area' or (v and not r.get('area'))})
        rows.append(status(r))
    return {'week_start':plan.get('week_start') or monday(today),'rows':rows}

def edit_revision(current):
    """Ignore Warehouse activity only. Changes to the plan or week invalidate edits."""
    fields=('key','area','quantity','priority','remarks','source','allocation_date','class','carried')
    return a.revision([current['week_start'],[[r.get(k) for k in fields] for r in current['rows']]])

def edit(plan,current,rows,week):
    if (plan.get('week_start') and (plan['rows'] or plan.get('history'))) and week!=current['week_start']:
        raise ValueError('Close the active week before changing its date.')
    if week!=current['week_start'] and date.fromisoformat(week).weekday()!=0:
        raise ValueError('Select Monday as the week start.')
    old={r['key']:r for r in current['rows']}
    saved=[]
    for row in rows:
        prior=old.pop(row['key'],{})
        if not row.get('area') and prior.get('area'):
            row['area'] = prior['area']
        if row['quantity']<prior.get('delivered',0):
            raise ValueError(f"{row['branch']} / {row['model']} already has {prior['delivered']} delivered units. Enter at least that quantity.")
        if prior.get('carried') and prior.get('allocation_date'):
            row['allocation_date']=prior['allocation_date']
        saved.append({**row,**{k:prior[k] for k in ('carried','delivered','delivery_note','updated_at','updates','snapshot','sts','delivery_date','branch_comment') if k in prior}})
        if prior.get('carried'):
            original=prior.get('original_carried',prior['carried'])
            saved[-1].update(original_carried=original,carried=min(original,row['quantity']))
    if any(r['carried'] or r['delivered'] or r.get('updates') for r in old.values()):
        raise ValueError('Keep all carried lines and lines with delivery updates in the plan.')
    return {**plan,'rows':saved,'week_start':week}

def deliver(plan,current,changes,stamp,user,role):
    if not isinstance(changes,list) or not changes:
        raise ValueError('Enter a delivery update.')
    by_key={r['key']:i for i,r in enumerate(current['rows'])}
    seen=set()
    for change in changes:
        if not isinstance(change,dict) or set(change)-{'key','delivered','delivery_note','sts','delivery_date','branch_comment'}:
            raise ValueError('Only delivered quantity and delivery note may be changed.')
        key=change.get('key')
        if not isinstance(key,str) or key not in by_key or key in seen:
            raise ValueError('Unknown or duplicate allocation.')
        seen.add(key)
        row=plan['rows'][by_key[key]]
        qty=change.get('delivered')
        note=change.get('delivery_note','')
        if type(qty) is not int or not 0<=qty<=row['quantity'] or not isinstance(note,str) or len(note)>500:
            raise ValueError('Enter whole delivered units from zero to the allocation and a note up to 500 characters.')
        if qty<row.get('delivered',0) and not note.strip():
            raise ValueError('Explain any reduction in delivered quantity in the delivery note.')
        sts=change.get('sts',row.get('sts'))
        if not isinstance(sts,str) or not sts.strip() or len(sts.strip())>200:
            raise ValueError(f"{row['branch']} / {row['model']}: enter an STS No. (1–200 characters) before saving.")
        row['sts']=sts.strip()
        supplied=change.get('delivery_date',row.get('delivery_date'))
        try:
            if not a.clean(supplied):raise ValueError
            row['delivery_date']=monitor.day(supplied)
        except ValueError:
            raise ValueError(f"{row['branch']} / {row['model']}: enter a valid Delivery Date before saving.") from None
        if role not in ("warehouse","staff"):
            row['branch_comment']=a.clean(change.get('branch_comment',row.get('branch_comment')))[:1000]
        row.setdefault('updates',[]).append(dict(at=stamp,previous=row.get('delivered',0),delivered=qty,note=note.strip(),role=role,user=user,sts=row['sts'],delivery_date=row['delivery_date'],branch_comment=row.get('branch_comment','')))
        row.update(delivered=qty,delivery_note=note.strip(),updated_at=stamp)
    plan['week_start']=current['week_start']
    return plan

def close(plan,current,stamp):
    week=current['week_start']
    history=plan.get('history',[])
    if any(h['week_start']==week for h in history):
        raise ValueError('This week is already archived.')
    next_week=(date.fromisoformat(week)+timedelta(days=7)).isoformat()
    rows=[]
    for r in current['rows']:
        if r['pending']:
            rows.append({**{k:r[k] for k in ('key','branch','brand','model','class','priority','remarks','source','line_id','allocation_date','area') if k in r},
                         'quantity':r['pending'],'carried':r['pending'],'delivered':0,
                         **({'snapshot':{'area':r.get('area','')}} if not r.get('matched') else {})})
    return {'week_start':next_week,'rows':rows,'history':history+[{**current,'closed_at':stamp}]}
