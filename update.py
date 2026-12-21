"""Raccoglie le classifiche pubbliche FIP per il sito statico."""
import json,re,subprocess
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import requests
from forecast import calendar, simulate, RULES
from teamstats import official_team_stats, score_rows
from bs4 import BeautifulSoup
BASE='https://fip.it/risultati/?group=campionati-regionali&regione_codice=TO&comitato_codice=RTO&sesso=M&codice_campionato=U19S/M&codice_fase=1&codice_girone='
URLS={g:BASE+str(85732+i) for i,g in enumerate('ABCDEFGHI')}
FORMULA=['1A 2F 3E 4D 1G 4H','1B 2A 3F 4E 3I 2G','1C 2B 3A 4F 3G 2H','1D 2C 3B 4A 1I 4G','1E 2D 3C 4B 1H 4I','1F 2E 3D 4C 3H 2I']
def parse(html):
 for table in BeautifulSoup(html,'html.parser').find_all('table'):
  rows=[[x.get_text(' ',strip=True) for x in tr.find_all(['td','th'])] for tr in table.find_all('tr')]
  for i,h in enumerate(rows):
   h=[x.lower().strip('.') for x in h]
   team=next((j for j,x in enumerate(h) if x in ('squadra','società','team')),None); pts=next((j for j,x in enumerate(h) if x in ('punti','pt','pti')),None)
   if team is None or pts is None: continue
   out=[]
   for r in rows[i+1:]:
    if len(r)<=max(team,pts) or not re.fullmatch(r'-?\d+',r[pts]) or not r[team]: continue
    out.append(dict(team=r[team],points=int(r[pts]),position=len(out)+1))
   if len(out)>=4 and len({r['team'] for r in out})==len(out) and all(a['points']>=b['points'] for a,b in zip(out,out[1:])): return out
 raise ValueError('Classifica non riconosciuta: verificare struttura FIP')

p=Path(__file__).parent / "docs" / "data.json"
def fetch(item):
 g,url=item
 try:
  r=requests.get(url,timeout=22)
  r.raise_for_status()
  rows=parse(r.text)
  names=[r['team'] for r in rows]
  stat={}
  model=None
  soup=BeautifulSoup(r.text,'html.parser')
  try:
   official=official_team_stats(soup,names)
   stat={'official':official}
   schedule=[]
   games=calendar(soup,url,names,schedule)
   stat['schedule']=sorted(schedule,key=lambda g:g['kickoff'])
   stat['scores']=score_rows(games,names)
   model=simulate(g,rows,games,[(official[t]['played'],official[t]['won'],official[t]['lost']) for t in names],FORMULA)
   stat['extra_scores']=model['provisional']
  except (OSError,ValueError,TypeError,requests.RequestException,RuntimeError,subprocess.SubprocessError) as e:
   print(f"{g} dettagli parziali: {e}",flush=True)
  return g,rows,model,stat
 except (requests.RequestException,ValueError) as e:
  print(f"{g}: {type(e).__name__}",flush=True)
  return g,None,None,None

def update_news(old_rows, rows, old_stats, stats, since, now):
 old_pos={r['team']:r['position'] for r in old_rows}
 new_pos={r['team']:r['position'] for r in rows}
 rank_ok=bool(since and old_pos and old_pos.keys()==new_pos.keys())
 result_ok=bool(rank_ok and 'scores' in old_stats and 'scores' in stats)
 moves=[dict(team=t,previous=old_pos[t],current=new_pos[t])
        for t in new_pos if rank_ok and old_pos[t]!=new_pos[t]]
 before={(r['home'],r['away']):(r['home_score'],r['away_score'])
         for r in old_stats.get('scores',[])}
 results=[]
 if result_ok:
  for r in stats['scores']:
   previous=before.get((r['home'],r['away']))
   if previous!=(r['home_score'],r['away_score']):
    results.append(dict(r,corrected=previous is not None))
 return dict(since=since,checked=now,ranks_compared=rank_ok,scores_compared=result_ok,
             moves=moves,results=results)

def run():
 d=json.loads(p.read_text()) if p.exists() else {}
 groups=d.get("groups",{})
 stamps=d.get("stamps",{})
 status=d.get("status",{})
 now=datetime.now(timezone.utc).isoformat(timespec="seconds")
 fresh=0
 forecasts={}
 team_stats={}
 news={}
 with ThreadPoolExecutor(3) as pool:
  for g,rows,model,stat in pool.map(fetch,URLS.items()):
   if rows is None:
    status[g]={"ok":False,"error":"Fonte FIP non disponibile; ultimi dati salvati.","checked":status.get(g,{}).get("checked")}
    groups.setdefault(g,[])
    continue
   fresh+=1
   if model is not None: forecasts[g]=model
   if stat: team_stats[g]=stat
   old=groups.get(g,[])
   news[g]=update_news(old,rows,d.get('team_stats',{}).get(g,{}),stat or {},
                       status.get(g,{}).get('checked'),now)
   if rows!=[{k:r[k] for k in ("team","points","position")} for r in old]:
    prev={r["team"]:r["position"] for r in old}
    for r in rows:
     r["delta"]=prev[r["team"]]-r["position"] if r["team"] in prev else None
    stamps[g]=now
    groups[g]=rows
   status[g]={"ok":True,"checked":now}
 if not fresh: raise SystemExit("Nessuna classifica FIP acquisita; snapshot precedente conservato.")
 slots={str(r["position"])+g:r["team"] for g,rows in groups.items() for r in rows}
 phase={f"T{i+1}":[{"slot":s,"team":slots.get(s)} for s in f.split()] for i,f in enumerate(FORMULA)}
 tmp=p.with_suffix(".tmp")
 tmp.write_text(json.dumps(dict(groups=groups,stamps=stamps,status=status,phase=phase,urls=URLS,forecast=forecasts,team_stats=team_stats,news=news,rules=RULES),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 tmp.replace(p)
 print(f"{fresh}/9 gironi acquisiti",flush=True)

if __name__=="__main__": run()
