"""Simulazione riproducibile della prima fase; non è una previsione ufficiale."""
import random
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup

RULES = "https://toscana.fip.it/wp-content/uploads/2026/02/U19M-Regionale-Formula_2627.pdf"
SCORE = re.compile(r"\d{1,3}\s*-\s*\d{1,3}")
DATE = re.compile(r"\d{2}/\d{2}/\d{2,4}\s*-\s*\d{1,2}:\d{2}")

def key(s):
    return re.sub(r"\W+", "", s.casefold(), flags=re.UNICODE)

def calendar(soup, group_url, names, schedule=None):
    link = next((a['href'] for a in soup.find_all('a', href=True)
                 if a.get_text(' ', strip=True) == 'Scarica calendario'), '')
    link = re.sub(r'\s+', '', link)
    link=link.replace('®ione_codice=', '&regione_codice=')
    u=urlparse(link)
    if (u.scheme, u.netloc, u.path) != ('https','backend.fip.it','/api/v1/calendario.pdf'):
        raise ValueError("collegamento calendario non riconosciuto")
    from urllib.parse import parse_qs
    if parse_qs(u.query).get("codice_girone") != parse_qs(urlparse(group_url).query).get("codice_girone"):
        raise ValueError("girone diverso nel calendario")
    with requests.get(link,timeout=22,stream=True) as resp:
        resp.raise_for_status()
        payload=bytearray()
        for chunk in resp.iter_content(65536):
            payload.extend(chunk)
            if len(payload)>2_000_000: raise ValueError("calendario troppo grande")
    if not payload.startswith(b'%PDF'): raise ValueError("calendario non PDF")
    with TemporaryDirectory() as work:
        path=Path(work)/'calendar.pdf'
        path.write_bytes(payload)
        txt=subprocess.run(['pdftotext','-layout',str(path),'-'],check=True,capture_output=True,timeout=12).stdout.decode()
    return fixtures(txt,names,schedule)

def fixtures(txt,names,schedule=None):
    ids={key(s):i for i,s in enumerate(names)}
    if len(ids)!=len(names): raise ValueError("nomi ambigui")
    games=[]
    lines=txt.splitlines()
    for i,line in enumerate(lines):
        bits=re.split(r'\s{2,}',line.strip())
        if len(bits)<3: continue
        a,b,stamp=bits[-3:]
        if key(a) not in ids or key(b) not in ids: continue
        h,v=ids[key(a)],ids[key(b)]
        if SCORE.fullmatch(stamp):
            sh,sv=map(int,re.findall(r'\d+',stamp))
            if sh==sv: raise ValueError("risultato ambiguo")
            games.append((h,v,(sh,sv),None))
        elif DATE.fullmatch(stamp):
            games.append((h,v,None,stamp))
            if schedule is not None:
                day, hour = re.split(r"\s*-\s*", stamp)
                date = datetime.strptime(day+" "+hour, "%d/%m/"+("%Y" if len(day)==10 else "%y")+" %H:%M")
                venue = scheduled_venue(lines,i)
                game = dict(home=names[h],away=names[v],kickoff=date.isoformat(timespec="minutes"))
                if venue: game["venue"] = venue
                schedule.append(game)
    n=len(names)
    pairs=Counter((h,a) for h,a,_,_ in games)
    if pairs!=Counter({(h,a):1 for h in range(n) for a in range(n) if h!=a}):
        raise ValueError(f"calendario incompleto: {len(games)}/{n*(n-1)}")
    return games

def scheduled_venue(lines,i):
    # A scheduled record has a match number before the venue (possibly
    # on the same line). Never assume lines of a played match are venues.
    if re.match(r"^\s*\d{6}\s+",lines[i]):
        rest=lines[i+1:]
    else:
        rest=lines[i+1:]
        first=next((j for j,line in enumerate(rest[:10]) if line.strip() and not re.fullmatch(r"pag\. \d+ di \d+",line.strip())),None)
        if first is None: return None
        match=re.fullmatch(r"\s*\d{6}(?:\s+(.*?))?\s*",rest[first])
        if not match: return None
        rest=([match[1]] if match[1] else [])+rest[first+1:]
    line=next((line.strip() for line in rest[:10] if line.strip() and not re.fullmatch(r"pag\. \d+ di \d+",line.strip())),"")
    if len(line)<=250 and re.search(r".+\s+-\s+.+\([A-Z]{2}\)$",line):
        return " ".join(line.split())
    return None

def official_games(soup,names):
    for table in soup.find_all('table'):
        data={}
        for tr in table.find_all('tr'):
            fields=[x.get_text(' ',strip=True) for x in tr.find_all(['td','th'],recursive=False)]
            if len(fields)!=8 or not fields[0].isdigit() or fields[1] not in names: continue
            data[fields[1]]=tuple(map(int,fields[3:6]))
        if set(data)==set(names): return [data[name] for name in names]
    raise ValueError("gare giocate non disponibili")

def simulate(group,rows,games,official,formula,runs=12000):
    n=len(rows)
    gp=[0]*n
    wins=[0]*n
    elo=[1500.0]*n
    direct=[[0]*n for _ in range(n)]
    home_adv=55
    def prob(h,a):return 1/(1+10**((elo[a]-elo[h]-home_adv)/400))
    for h,a,score,_ in games:
        if score is None:continue
        outcome=int(score[0]>score[1])
        gp[h]+=1;gp[a]+=1
        winner,loser=(h,a) if outcome else (a,h)
        wins[winner]+=1;direct[winner][loser]+=1
        # Il margine modula l'aggiornamento; il limite evita che un singolo
        # risultato molto largo domini il punteggio della squadra.
        margin_factor=min(1.65,max(.65,(abs(score[0]-score[1])/12)**.5))
        change=30*margin_factor*(outcome-prob(h,a))
        elo[h]+=change;elo[a]-=change
    # Il PDF può recepire alcuni punteggi prima della classifica.
    # Ammettili solo se il surplus di vittorie/sconfitte è spiegabile
    # da un sottoinsieme dei risultati effettivamente presenti nel PDF.
    extra_w=[wins[i]-official[i][1] for i in range(n)]
    extra_l=[gp[i]-wins[i]-official[i][2] for i in range(n)]
    if (any(official[i][0]!=official[i][1]+official[i][2] for i in range(n))
        or min(extra_w+extra_l)<0 or sum(extra_w)!=sum(extra_l) or sum(extra_w)>8):
        raise ValueError("calendario e classifica non riconciliabili")
    options=[(w,l) for w in range(n) for l in range(n) if extra_w[w] and extra_l[l]
             for _ in range(direct[w][l])]
    def match(i,w,l):
        if not any(w): return True
        if len(options)-i<sum(w): return False
        a,b=options[i]
        if w[a] and l[b]:
            x,y=w.copy(),l.copy()
            x[a]-=1;y[b]-=1
            if match(i+1,x,y): return True
        return match(i+1,w,l)
    if not match(0,extra_w,extra_l):
        raise ValueError("surplus risultati non attribuibile")
    provisional=sum(extra_w)
    upcoming=[(h,a,date,prob(h,a)) for h,a,score,date in games if score is None]
    pos=[[0]*n for _ in rows]
    # Per partita: totale e arrivi nelle prime quattro, divisi per esito.
    # Si riusano gli stessi campioni della previsione generale.
    impacts=[[[0,0,0],[0,0,0]] for _ in upcoming]
    rng=random.Random(2627+ord(group))
    for _ in range(runs if upcoming or provisional else 1):
        pts=[r['points']+2*extra_w[i] for i,r in enumerate(rows)]
        mini=[r.copy() for r in direct]
        outcomes=[]
        for h,a,_,p in upcoming:
            outcome=int(rng.random()>=p)
            outcomes.append(outcome)
            winner,loser=(a,h) if outcome else (h,a)
            pts[winner]+=2;mini[winner][loser]+=1
        if upcoming or provisional:
            order=sorted(range(n),key=lambda i:(-pts[i],-sum(mini[i][j] for j in range(n) if pts[i]==pts[j]),rng.random()))
        else: order=list(range(n))
        for ix,i in enumerate(order): pos[i][ix]+=1
        top=set(order[:4])
        for ix,(h,a,_,_) in enumerate(upcoming):
            bucket=impacts[ix][outcomes[ix]]
            bucket[0]+=1
            bucket[1]+=h in top
            bucket[2]+=a in top
    total=runs if upcoming or provisional else 1
    slots={s:f"T{k+1}" for k,f in enumerate(formula) for s in f.split()}
    def pct(hits): return round(100*hits/total,1)
    result=[]
    for i,row in enumerate(rows):
        most=max(range(n),key=lambda ix:pos[i][ix])
        target={slots[str(k+1)+group]:pct(pos[i][k]) for k in range(min(4,n))}
        result.append(dict(team=row['team'],top4=pct(sum(pos[i][:4])),first=pct(pos[i][0]),expected=round(sum((k+1)*v for k,v in enumerate(pos[i]))/total,1),modal=most+1,targets=target))
    original=upcoming.copy()
    upcoming.sort(key=lambda g:tuple(map(int,re.split(r'[/ :]+',g[2].replace(' - ',' '))))[2::-1]+tuple(map(int,g[2][-5:].split(':'))))
    return dict(remaining=len(upcoming),provisional=provisional,played=len(games)-len(upcoming),runs=total,teams=result,
                impacts=[dict(home=rows[h]['team'],away=rows[a]['team'],
                              home_win=home_win,away_win=away_win)
                         for (h,a,_,_),(home_win,away_win) in zip(original,impacts)],
                upcoming=[dict(home=rows[h]['team'],away=rows[a]['team'],date=when,home_pct=round(100*p)) for h,a,when,p in upcoming[:4]])

def forecast(group,html,url,rows,formula):
    soup=BeautifulSoup(html,'html.parser')
    names=[r['team'] for r in rows]
    return simulate(group,rows,calendar(soup,url,names),official_games(soup,names),formula)
