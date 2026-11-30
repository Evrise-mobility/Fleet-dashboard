"""Rebuild index.html from the fleet CSV.  Usage: python build.py [path/to/sheet.csv]"""
import sys, json, glob
import pandas as pd

src = sys.argv[1] if len(sys.argv) > 1 else (glob.glob('data/*.csv') or [None])[0]
if not src: sys.exit('Put your CSV in the data/ folder or pass its path.')
df = pd.read_csv(src); df.columns = [c.strip() for c in df.columns]
d = df.dropna(subset=['Date']).copy()
d['D'] = pd.to_datetime(d['Date'], format='mixed', dayfirst=True)

def num(x):
    if pd.isna(x): return 0.0
    try: return float(str(x).replace('₹', '').replace(',', '').strip())
    except ValueError: return 0.0
def s(x): return '' if pd.isna(x) else str(x).strip()

PLATFORM = {'Delhiv/Por': 'Delhivery/Porter', 'Delhive/Porter': 'Delhivery/Porter'}
HUB = {'Service Cent': 'Service Centre', 'Noida': 'Noida 86'}
brand = d.groupby('Vehicle No.')['Vehicle Brand'].agg(
    lambda v: v.dropna().str.strip().mode().iloc[0] if v.notna().any() else '').to_dict()
def mode_by_vehicle(col, mapping):
    x = d.assign(_c=d[col].map(lambda v: mapping.get(s(v), s(v)))).query("_c != ''")
    return x.groupby('Vehicle No.')['_c'].agg(lambda v: v.mode().iloc[0]).to_dict()
veh_platform = mode_by_vehicle('Platform', PLATFORM)   # fill blank platform from the vehicle's usual one
veh_hub = mode_by_vehicle('Vehicle Hub', HUB)
NON_FLEET = {'2043'}          # vehicles that are not part of the fleet (shown as notes only)
recs = []
for _, r in d.sort_values('D', kind='stable').iterrows():
    ds, vs, cv = s(r['Driver Status']), s(r['Vehicle Status']), s(r['Coverage Type'])
    mg = s(r['MG Received?']).lower()
    net, mga, trips = num(r['Net Earning']), num(r['MG Amount']), num(r['Number of Trips'])
    earn = net + (mga if mg == 'yes' else 0)                       # MG counts only once received
    te = num(r['Total Expenses'])
    exp = te if te > 0 else num(r['Toll']) + num(r['Other Expense'])
    if ds == 'Weekly Off': sc = 'Weekly Off'
    elif vs == 'Off-Road (Breakdown)': sc = 'Off-Road (Breakdown)'
    elif vs == 'Not Operated': sc = 'Not Operated'
    elif cv == 'Substitute Driver': sc = 'Covered by Substitute'
    elif vs == 'Running' or earn > 0 or trips > 0: sc = 'Normal Run'
    else: sc = 'No Status Logged'
    v = s(r['Vehicle No.'])
    pf = PLATFORM.get(s(r['Platform']), s(r['Platform'])) or veh_platform.get(v, '')
    hub = HUB.get(s(r['Vehicle Hub']), s(r['Vehicle Hub'])) or veh_hub.get(v, '')
    recs.append(dict(date=r['D'].strftime('%Y-%m-%d'), dateLabel=r['D'].strftime('%d %b'), day=s(r['Day']),
        vehicle=v, hub=hub, brand=brand.get(v, ''), actual=s(r['Actual Driver']), scenario=sc,
        earn=round(earn), exp=round(exp), trips=int(trips), mgRecv=round(mga if mg == 'no' else 0),
        platform=pf, remarks=s(r['Remarks']), fleet=v not in NON_FLEET))

vehicles = []
for r in recs:
    if r['fleet'] and r['vehicle'] not in vehicles: vehicles.append(r['vehicle'])
dates = sorted({r['date'] for r in recs})
payload = json.dumps(dict(records=recs, vehicles=vehicles, dates=dates,
                          hubs=sorted({r['hub'] for r in recs if r['hub']}))).replace('</script', '<\\/script')
a, b = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
rng_short = f"{a:%d}–{b:%d %b}" if a.month == b.month else f"{a:%d %b} – {b:%d %b}"
html = open('template.html', encoding='utf-8').read()
html = (html.replace('__PAYLOAD__', payload).replace('__RANGE_SHORT__', rng_short)
            .replace('__RANGE__', f"{a:%d} – {b:%d %b %Y}" if a.month == b.month else f"{a:%d %b %Y} – {b:%d %b %Y}"))
open('index.html', 'w', encoding='utf-8').write(html)
print(f"index.html built: {len(recs)} rows, {dates[0]} to {dates[-1]}")
