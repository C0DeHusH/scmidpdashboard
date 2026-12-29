"""Distribution sheet compatibility with weekly allocation records."""
import re,secrets
from datetime import date,datetime,timedelta
from io import BytesIO
from openpyxl import load_workbook,Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
from . import allocation as a
HEADERS=['Model','CLASS','Inv. Qty Total','DoI (Branch)','Stock Status (branch)','Qty Transfer','Actual Transfer','Remaining Transfer','From (Source Location)','To(Destination Location)','Area','Remarks','STS No.','Allocation Date','Delivery Date','Lead Time','Status','Branch Comment','Brand','Priority']

def day(value):
    if isinstance(value,datetime): return value.date().isoformat()
    return a.normalize_week(value)

def lead(row):
    start,end=row.get('allocation_date'),row.get('delivery_date')
    if start and end:
        delta=(date.fromisoformat(end)-date.fromisoformat(start)).days
        return delta if delta>=0 else 'Check dates'
    return None

def distribution(path,week):
    wb=load_workbook(path,data_only=True,read_only=True)
    try:
        match=re.fullmatch(r'DISTRIBUTION\s+(\d+)-(\d+) TO (\d+) (\d{4})',wb.active.title,re.I)
        if match:
            month,start,end,year=map(int,match.groups())
            week=date(year,month,start).isoformat()
        start=date.fromisoformat(week)
        if start.weekday()!=0:raise ValueError('Select a Monday week start.')
        ws=wb.active
        rows=ws.iter_rows(max_col=20,values_only=True)
        head=next(rows,())
        if [a.clean(x).lower() for x in head[5:8]]!=[h.lower() for h in HEADERS[5:8]]:
            raise ValueError('Select a distribution sheet containing Qty Transfer, Actual Transfer and Remaining Transfer in F–H.')
        items=[]
        for n,values in enumerate(rows,2):
            m,c,inv,doi,stock,qty,done,_,source,branch,area,remarks,sts,ad,dd,_,_,comment,brand,flag=values
            if not any(a.clean(x) for x in (m,qty,branch,done)):continue
            done=0 if done is None else done
            if not a.clean(m) or not a.clean(branch) or any(type(x) not in (int,float) or not float(x).is_integer() for x in (qty,done)) or not 0<=done<=qty or not 0<qty<=1000000:
                raise ValueError(f'Check model, destination and transfer quantities on row {n}.')
            items.append(dict(priority=a.priority(flag) if a.clean(head[19]).lower()=="priority" else False,model=a.clean(m),branch=a.clean(branch),brand=a.clean(brand) if len(head)>18 and a.clean(head[18]).lower()=='brand' else '',quantity=int(qty),delivered=int(done),
                area=a.clean(area) if area!='#N/A' else '',line_id=secrets.token_hex(10),remarks=a.clean(remarks),source=a.clean(source),sts=a.clean(sts),
                allocation_date=day(ad),delivery_date=day(dd),branch_comment=a.clean(comment),
                snapshot=dict(inventory=inv,doi=doi,stock_status=a.clean(stock),area=a.clean(area) if area!='#N/A' else ''),
                **{'class':a.clean(c)}))
            if len(items)>20000:raise ValueError('Too many lines.')
        if not items:raise ValueError('Empty distribution sheet.')
        return week,items
    finally:wb.close()

def export(weeks):
    wb=Workbook()
    wb.remove(wb.active)
    for week in weeks:
        d=date.fromisoformat(week['week_start'])
        end=d+timedelta(days=5)
        title=f'DISTRIBUTION {d:%m-%d} TO {end:%d} {d:%Y}' if d.month==end.month else f'DIST {d:%Y-%m-%d} TO {end:%m-%d}'
        ws=wb.create_sheet(title)
        ws.append(HEADERS)
        for i,r in enumerate(week['rows'],2):
            def dt(k):
                return date.fromisoformat(r[k]) if r.get(k) else None
            ws.append([r['model'],'Class '+r['class'] if r.get('class') else '',r.get('inventory'),r.get('doi'),r.get('stock_status'),r['quantity'],r['delivered'],f'=F{i}-G{i}',r.get('source'),r['branch'],r.get('area'),r.get('remarks'),r.get('sts'),dt('allocation_date'),dt('delivery_date'),lead(r),r['status'],r.get('branch_comment'),r.get('brand'),'Priority Allocation' if r.get('priority') else 'Normal'])
            if r.get('priority'):ws.cell(i,20).fill=PatternFill('solid',fgColor='FFDA74')
            for cell in ws[i]:
                if cell.column!=8 and isinstance(cell.value,str):cell.data_type='s'
                if cell.column in (14,15):cell.number_format='mmm d, yyyy'
                if cell.column in (6,7,8):cell.fill=PatternFill('solid',fgColor={6:'E7EFFF',7:'DCFCE7',8:'FFF0CA'}[cell.column])
        for cell,width in zip(ws[1],[32,12,12,13,17,13,13,15,21,28,15,27,22,18,18,15,15,32,20,24]):
            ws.column_dimensions[cell.column_letter].width=width
            cell.font=Font(bold=True,color='FFFFFF')
            cell.fill=PatternFill('solid',fgColor='00003E')
            cell.alignment=Alignment(wrap_text=True,vertical='center',horizontal='center')
        ws.freeze_panes='A2'
        ws.auto_filter.ref=ws.dimensions
        ws.row_dimensions[1].height=44
        ws.sheet_view.showGridLines=True
    wb.active=len(wb.worksheets)-1
    output=BytesIO();wb.save(output);return output.getvalue()
