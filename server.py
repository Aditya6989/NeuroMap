"""Local NeuroMaps server – Python standard library only."""
import json, math, os, pathlib, threading, urllib.parse, urllib.request, webbrowser, subprocess, sys, time, hashlib, re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
ROOT=pathlib.Path(__file__).resolve().parent
CACHE=ROOT/'cache'
CACHE.mkdir(exist_ok=True)
UA='NeuroMapsIndia/4.0 (personal route planning application; OpenStreetMap data)'
GEOCODER=os.environ.get('NEUROMAPS_GEOCODER','https://photon.komoot.io/api/').rstrip('/')+'/'
REVERSE_GEOCODER=os.environ.get('NEUROMAPS_REVERSE_GEOCODER','https://photon.komoot.io/reverse').rstrip('/')
ROUTER=os.environ.get('NEUROMAPS_ROUTER','https://router.project-osrm.org').rstrip('/')
FOOT_ROUTER=os.environ.get('NEUROMAPS_FOOT_ROUTER','https://routing.openstreetmap.de/routed-foot').rstrip('/')
BIKE_ROUTER=os.environ.get('NEUROMAPS_BICYCLE_ROUTER','https://routing.openstreetmap.de/routed-bike').rstrip('/')
TILES=os.environ.get('NEUROMAPS_TILES','https://tile.openstreetmap.org').rstrip('/')
locks={'geocode':threading.Lock(),'route':threading.Lock(),'roads':threading.Lock(),'weather':threading.Lock(),'poi':threading.Lock()}
last_call={}
def cached_call(kind,url,ttl=86400):
    path=CACHE/(kind+'_'+hashlib.sha256(url.encode()).hexdigest()+'.json')
    with locks[kind]:
        if path.exists() and time.time()-path.stat().st_mtime<ttl:
            return json.loads(path.read_text(encoding='utf-8'))
        time.sleep(max(0,1.05-(time.monotonic()-last_call.get(kind,0))))
        last_call[kind]=time.monotonic()
        obj=request(url,timeout=35)
        path.write_text(json.dumps(obj),encoding='utf-8')
        return obj
def india(lat,lon):
    return math.isfinite(lat) and math.isfinite(lon) and 6<=lat<=38 and 67<=lon<=98
def geocode(term):
    if len(term)<3: return []
    params=urllib.parse.urlencode({'q':term+' India','limit':12,'bbox':'67,6,98,38','lang':'en'})
    result=cached_call('geocode',GEOCODER+'?'+params,86400*30)
    output=[]
    for f in result.get('features',[]):
        p=f.get('properties',{}); lon,lat=f['geometry']['coordinates'][:2]
        if str(p.get('countrycode','')).upper()!='IN' or not india(lat,lon): continue
        fields=list(dict.fromkeys(str(p[k]) for k in ('name','street','district','city','state','postcode') if p.get(k)))
        output.append({'name':', '.join(fields) or 'Location in India','lat':lat,'lon':lon})
    return output[:7]
def reverse(lat,lon):
    if not india(lat,lon): raise ValueError('Select a point in India.')
    params=urllib.parse.urlencode({'lat':lat,'lon':lon,'limit':1,'lang':'en'})
    result=cached_call('geocode',REVERSE_GEOCODER+'?'+params,86400*30)
    for f in result.get('features',[]):
        p=f.get('properties',{})
        if str(p.get('countrycode','')).upper()!='IN': break
        fields=list(dict.fromkeys(str(p[k]) for k in ('name','street','district','city','state') if p.get(k)))
        return {'name':', '.join(fields) or f'{lat:.5f}, {lon:.5f}','lat':lat,'lon':lon}
    raise ValueError('Could not confirm this point is in India. Search for an Indian place instead.')
def route(a,b,mode="car"):
    if mode not in ("car","motorbike","bus","walk","bicycle"): raise ValueError("Unsupported travel mode.")
    if not all(india(*p) for p in (a,b)): raise ValueError('Select endpoints in India.')
    coords=f'{a[1]:.6f},{a[0]:.6f};{b[1]:.6f},{b[0]:.6f}'
    backend=FOOT_ROUTER if mode=='walk' else BIKE_ROUTER if mode=='bicycle' else ROUTER
    result=cached_call('route',backend+'/route/v1/driving/'+coords+'?alternatives=true&steps=true&geometries=geojson&overview=full&generate_hints=false',3600)
    if result.get('code')!='Ok': raise ValueError(result.get('message','No driving route found.'))
    return result

def weather(points):
    if not 1 <= len(points) <= 3 or not all(india(*p) for p in points): raise ValueError('Choose 1–3 Indian locations.')
    params=urllib.parse.urlencode({'latitude':','.join(f'{p[0]:.4f}' for p in points),'longitude':','.join(f'{p[1]:.4f}' for p in points),'current':'temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m','hourly':'temperature_2m,precipitation,precipitation_probability,visibility,wind_gusts_10m,weather_code','forecast_days':3,'timezone':'Asia/Kolkata'})
    return cached_call('weather','https://api.open-meteo.com/v1/forecast?'+params,900)

POI_FILTERS={'hospital':'["amenity"="hospital"]','police':'["amenity"="police"]','fuel':'["amenity"="fuel"]','ev':'["amenity"="charging_station"]','food':'["amenity"~"^(restaurant|cafe|fast_food)$"]','parking':'["amenity"="parking"]','rail':'["railway"~"^(station|halt)$"]','bus':'["highway"="bus_stop"]','scenic':'["tourism"~"^(viewpoint|attraction|museum)$"]'}
def pois(lat,lon,kind):
    if not india(lat,lon) or kind not in POI_FILTERS: raise ValueError('Invalid place search.')
    key='poi_'+hashlib.sha256(f'{lat:.3f},{lon:.3f},{kind}'.encode()).hexdigest()+'.json'
    path=CACHE/key
    with locks['poi']:
        if path.exists() and time.time()-path.stat().st_mtime<86400: return json.loads(path.read_text(encoding='utf-8'))
        query=f'[out:json][timeout:25];nwr(around:2500,{lat:.5f},{lon:.5f}){POI_FILTERS[kind]};out center 100;'
        raw=request('https://overpass-api.de/api/interpreter',urllib.parse.urlencode({'data':query}).encode(),35)
        out=[]
        for e in raw.get('elements',[]):
            p=e.get('center',e);t=e.get('tags',{})
            if 'lat' not in p or 'lon' not in p: continue
            out.append({'lat':p['lat'],'lon':p['lon'],'name':t.get('name') or t.get('name:en') or kind.replace('ev','Charging station').title(),'osm_id':e.get('id'),'type':e.get('type')})
        out.sort(key=lambda p:(p['lat']-lat)**2+((p['lon']-lon)*math.cos(math.radians(lat)))**2)
        out=out[:30]; path.write_text(json.dumps(out),encoding='utf-8');return out

def request(url, data=None, timeout=100):
    req=urllib.request.Request(url,data=data,headers={'User-Agent':UA,'Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.load(r)
def roads(lat,lon,radius):
    if not (6<=lat<=38 and 67<=lon<=98): raise ValueError('Choose a location within India.')
    if not 1<=radius<=15: raise ValueError('Radius must be 1–15 km.')
    key=f'{lat:.3f}_{lon:.3f}_{radius:.1f}.json'
    path=CACHE/key
    if path.exists(): return json.loads(path.read_text(encoding='utf-8'))
    dy=radius/111; dx=radius/(111*math.cos(math.radians(lat)))
    bbox=f'{lat-dy},{lon-dx},{lat+dy},{lon+dx}'
    query=f'[out:json][timeout:75];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]({bbox});(._;>;);out body;'
    raw=request('https://overpass-api.de/api/interpreter',urllib.parse.urlencode({'data':query}).encode())
    nodes={e['id']:[e['lat'],e['lon']] for e in raw['elements'] if e['type']=='node'}
    ids={}; points=[]; edges=[]; seen=set()
    speeds={'motorway':80,'trunk':60,'primary':45,'secondary':35,'tertiary':30,'residential':20,'living_street':10,'service':15}
    for way in raw['elements']:
        if way['type']!='way': continue
        t=way.get('tags',{}); h=t.get('highway','')
        if t.get('access') in ('private','no') or t.get('motor_vehicle') in ('no','private') or t.get('motorcar') in ('no','private'): continue
        s=speeds.get(h,25)
        try:
            v=float(t.get('maxspeed','')); s=min(s,v) if v>0 else s
        except ValueError: pass
        direction=-1 if t.get('oneway')=='-1' else (1 if t.get('oneway') in ('yes','1','true') or (t.get('oneway')!='no' and (t.get('junction')=='roundabout' or h=='motorway')) else 0)
        for a,b in zip(way['nodes'],way['nodes'][1:]):
            if a not in nodes or b not in nodes or a==b: continue
            for n in (a,b):
                if n not in ids: ids[n]=len(points); points.append(nodes[n])
            u,v=ids[a],ids[b]
            if (u,v,direction) in seen: continue
            seen.add((u,v,direction))
            edges.append([u,v,s,direction,2 if h in ('motorway','trunk','primary','secondary') else 1])
    if not edges: raise ValueError('No routable roads returned. Try another area.')
    result={'nodes':points,'edges':edges,'source':'OpenStreetMap contributors','center':[lat,lon],'radius':radius}
    path.write_text(json.dumps(result,separators=(',',':')),encoding='utf-8')
    return result
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT/'web'),**kwargs)
    def reply(self,obj,status=200):
        data=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def tile(self,z,x,y):
        path=CACHE/f'tile_{z}_{x}_{y}.png'
        if path.exists() and time.time()-path.stat().st_mtime<604800:
            data=path.read_bytes()
        else:
            req=urllib.request.Request(f'{TILES}/{z}/{x}/{y}.png',headers={'User-Agent':UA})
            try:
                with urllib.request.urlopen(req,timeout=12) as r: data=r.read()
                if not data.startswith(b'\x89PNG'): raise ValueError('Map tile unavailable')
                path.write_bytes(data)
            except Exception:
                if not path.exists(): raise
                data=path.read_bytes()
        self.send_response(200); self.send_header('Content-Type','image/png'); self.send_header('Cache-Control','public, max-age=604800'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        url=urllib.parse.urlparse(self.path); q=urllib.parse.parse_qs(url.query)
        try:
            if url.path=='/api/roads': return self.reply(roads(float(q['lat'][0]),float(q['lon'][0]),float(q.get('radius',['5'])[0])))
            if url.path=='/api/geocode': return self.reply(geocode(q.get('q',[''])[0].strip()[:180]))
            if url.path=='/api/reverse': return self.reply(reverse(float(q['lat'][0]),float(q['lon'][0])))
            if url.path=='/api/route':
                return self.reply(route((float(q['alat'][0]),float(q['alon'][0])),(float(q['blat'][0]),float(q['blon'][0])),q.get('mode',['car'])[0]))
            if re.fullmatch(r'/tiles/[0-9]+/[0-9]+/[0-9]+[.]png',url.path):
                z,x,y=map(int,url.path.removesuffix('.png').split('/')[2:])
                if not 3<=z<=18 or not (0<=x<2**z and 0<=y<2**z): return self.send_error(404)
                return self.tile(z,x,y)
            if url.path=='/api/weather':
                points=[tuple(map(float,p.split(','))) for p in q['points'][0].split(';')]
                return self.reply(weather(points))
            if url.path=='/api/pois': return self.reply(pois(float(q['lat'][0]),float(q['lon'][0]),q['kind'][0]))
            if url.path=='/api/health': return self.reply({'ok':True})
        except Exception as e: return self.reply({'error':str(e)},502)
        super().do_GET()
def launch(url):
    if sys.platform=='win32':
        paths=[pathlib.Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe',pathlib.Path(os.environ.get('PROGRAMFILES','C:/Program Files'))/'Google/Chrome/Application/chrome.exe']
        for path in paths:
            if path.exists(): subprocess.Popen([str(path),'--app='+url,'--window-size=1440,900']); return
    webbrowser.open(url)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('NEUROMAPS_PORT','8765'))),Handler)
    url=f'http://127.0.0.1:{server.server_port}/'
    print('NeuroMaps India:',url,'\nKeep this window open. Ctrl+C to stop.')
    if '--no-browser' not in sys.argv: threading.Timer(.5,launch,args=(url,)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
