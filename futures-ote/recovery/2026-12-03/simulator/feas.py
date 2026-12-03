"""ALPHA TERMINAL — $100..$2,000/week feasibility from the real NB-1 trade export (1 MNQ, cost B). Research only."""
import json, random, statistics as st, datetime as dt, math
from acctsim import load
P=json.load(open('results/dumps/NB.json'))
tr=load(P if isinstance(P,list) else P['parts'])
tr=[(d,n+0.02,m) for d,n,m in tr]  # rounding correction verified in sizing study
n=len(tr); net=sum(x[1] for x in tr)
d0=tr[0][0]; d1=tr[-1][0]
# weekly grid incl. no-trade weeks (Monday-based)
mon=lambda d:d-dt.timedelta(days=d.weekday())
W={}; w=mon(d0)
while w<=mon(d1): W[w]=0.0; w+=dt.timedelta(days=7)
for d,x,_ in tr: W[mon(d)]+=x
wk=list(W.values()); nw=len(wk)
wins=[x for _,x,_ in tr if x>0]; loss=[x for _,x,_ in tr if x<=0]
# streaks
def streak(seq):
    b=c=0
    for v in seq:
        c=c+1 if v<=0 else 0; b=max(b,c)
    return b
eq=pk=dd=0
for _,x,_ in tr: eq+=x; pk=max(pk,eq); dd=max(dd,pk-eq)
mu=st.mean(wk); sd=st.pstdev(wk)
# 52-week block bootstrap of max DD and annual profit (blocks of 8 weeks)
random.seed(7); B=4000; dds=[]; prof=[]
for _ in range(B):
    s=[]
    while len(s)<52:
        i=random.randrange(0,nw-8); s+=wk[i:i+8]
    s=s[:52]; e=p=m=0
    for v in s: e+=v; p=max(p,e); m=max(m,p-e)
    dds.append(m); prof.append(e)
dds.sort(); prof.sort()
q=lambda a,f:a[int(f*(len(a)-1))]
base=dict(trades=n, weeks=nw, trades_per_week=round(n/nw,2), net=round(net,2), wk_avg=round(mu,2), wk_med=round(st.median(wk),2),
 wk_sd=round(sd,2), pct_weeks_zero=round(100*sum(v==0 for v in wk)/nw,1), pct_weeks_neg=round(100*sum(v<0 for v in wk)/nw,1),
 exp_trade=round(net/n,2), win_rate=round(100*len(wins)/n,1), avg_win=round(st.mean(wins),2), avg_loss=round(st.mean(loss),2),
 pf=round(sum(wins)/-sum(loss),3), max_dd=round(dd,2), max_loss_streak_trades=streak([x for _,x,_ in tr]),
 max_losing_weeks_run=streak([v if v!=0 else 1 for v in wk]), worst_week=round(min(wk),2), best_week=round(max(wk),2),
 dd52_med=round(q(dds,.5),1), dd52_p95=round(q(dds,.95),1), prof52_p05=round(q(prof,.05),1), prof52_med=round(q(prof,.5),1),
 p_losing_year=round(100*sum(p<0 for p in prof)/B,1), t_stat_weekly=round(mu/(sd/math.sqrt(nw)),2))
# ratio: annual expected profit / 95th-pct 1-yr DD
ratio=52*mu/q(dds,.95)
rows=[]
for T in (100,250,500,1000,2000):
    k=T/mu
    rows.append(dict(target=T, mnq_equiv_at_nb1=round(k,1), exp_per_trade_needed_at_nb1_freq=round(T/(n/nw),1),
      trades_per_week_needed_at_nb1_exp=round(T/(net/n),1), dd_hist_scaled=round(k*dd), dd52_p95_scaled=round(k*q(dds,.95)),
      worst_week_scaled=round(k*min(wk)), accts_25k_at_1mnq=math.ceil(T/51.48),
      dd_allowance_needed_same_ratio=round(52*T/ratio), points_per_trade_needed=round(T/(n/nw)/2,1)))
out=dict(base=base, ratio_annual_profit_to_dd52p95=round(ratio,2), rows=rows)
json.dump(out,open('results/feasibility.json','w'),indent=1); print(json.dumps(out,indent=1))
