"""Statistiche di squadra dalle classifiche pubbliche; mai dati dei giocatori."""

def official_team_stats(soup,names):
    expected=set(names)
    for table in soup.find_all('table'):
        data={}
        for tr in table.find_all('tr'):
            fields=[x.get_text(' ',strip=True) for x in tr.find_all(['td','th'],recursive=False)]
            if len(fields)!=8 or not fields[0].isdigit() or fields[1] not in expected: continue
            try:
                gp,w,l,pf,pa=map(int,fields[3:8])
            except ValueError:
                continue
            if min(gp,w,l,pf,pa)<0 or gp!=w+l: continue
            data[fields[1]]=dict(played=gp,won=w,lost=l,pf=pf,pa=pa)
        if set(data)==expected: return data
    raise ValueError("statistiche ufficiali non disponibili")

def score_rows(games,names):
    return [dict(home=names[h],away=names[a],home_score=score[0],away_score=score[1])
            for h,a,score,_ in games if score is not None]
