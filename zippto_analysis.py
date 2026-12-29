# Zippto Night Owl: margin (M2) and experiment (M4). Run from the folder with the CSV files and zippto_queries.sql.
import duckdb, numpy as np, pandas as pd
from scipy import stats
db = duckdb.connect()
for s in db.extract_statements(open('zippto_queries.sql').read()):
    if s.type.name != 'SELECT':
        db.execute(s)

# ---- Balance check ----
u=db.sql("""SELECT e.customer_id, e.experiment_group g, count(o.order_id) orders, sum(o.gmv)::DOUBLE gmv
FROM exp e LEFT JOIN o ON o.customer_id=e.customer_id AND NOT o.launched GROUP BY 1,2""").df().fillna(0)
n=u.g.value_counts(); print(n, 'SRM p', stats.chisquare(n.values).pvalue)
u['any']=(u.orders>0).astype(float); u['aov']=u.gmv/u.orders.replace(0,np.nan)
for c in ['any','orders','aov']:
    a=u[u.g=='free_delivery'][c].dropna(); b=u[u.g=='control'][c].dropna()
    se=np.sqrt(a.var()/len(a)+b.var()/len(b)); d=a.mean()-b.mean()
    print(c,a.mean(),b.mean(),d,d-1.96*se,d+1.96*se,stats.ttest_ind(a,b,equal_var=False).pvalue)
cu=db.sql("select * from read_csv('customers.csv') join exp using(customer_id)").df()
print(cu.columns.tolist())
if 'city' in cu:
    t=pd.crosstab(cu.city,cu.experiment_group); print(t, stats.chi2_contingency(t).pvalue)

# ---- Treatment effects ----
print(db.sql("""SELECT experiment_group, part, launched, avg(fee) fee, avg((fee=0)::INT) free_share, count(*) n FROM o JOIN exp USING(customer_id) GROUP BY ALL ORDER BY ALL""").df().to_string(index=False))
u=db.sql("""
WITH x AS (SELECT o.*, 0.22*(gmv-discount)::DOUBLE + fee::DOUBLE - rc - 7 AS cm FROM o JOIN rider USING(hr))
SELECT e.customer_id, e.experiment_group g,
 count(x.order_id) FILTER (NOT launched) pre_n,
 coalesce(sum(cm) FILTER (NOT launched),0) pre_cm,
 coalesce(sum(gmv) FILTER (NOT launched),0)::DOUBLE pre_gmv,
 count(x.order_id) FILTER (launched AND part='night') n_night,
 count(x.order_id) FILTER (launched) n_all,
 avg(gmv::DOUBLE) FILTER (launched AND part='night') aov,
 coalesce(sum(cm) FILTER (launched AND part='night'),0) cm_night,
 coalesce(sum(cm) FILTER (launched),0) cm_all
FROM exp e LEFT JOIN x USING(customer_id) GROUP BY 1,2""").df()
u['T']=(u.g=='free_delivery').astype(float); u['conv']=(u.n_night>0).astype(float); u['pre_any']=(u.pre_n>0).astype(float)
def eff(col):
    d=u.dropna(subset=[col])
    cov=d[['pre_any','pre_n','pre_cm','pre_gmv']].astype(float); cov=cov-cov.mean()
    X=np.column_stack([np.ones(len(d)),d['T'],cov,cov.mul(d['T'],axis=0)])
    y=d[col].astype(float).values
    XtXi=np.linalg.pinv(X.T@X); b=XtXi@X.T@y; r=y-X@b
    V=XtXi@(X.T@(X*(r**2)[:,None]))@XtXi*len(y)/(len(y)-X.shape[1])
    se=np.sqrt(V[1,1]); m=d.groupby('g')[col].mean()
    print(f"{col}: free {m['free_delivery']:.4f} control {m['control']:.4f} raw {m['free_delivery']-m['control']:.4f} adj {b[1]:.4f} CI [{b[1]-1.96*se:.4f},{b[1]+1.96*se:.4f}] p {2*stats.norm.sf(abs(b[1]/se)):.2g} rel {100*b[1]/m['control']:.1f}%")
for c in ['conv','n_night','aov','cm_night','n_all','cm_all']: eff(c)

# ---- Novelty effect ----
d=db.sql("""WITH w AS (SELECT unnest(range(9,17)) w),
c AS (SELECT customer_id, date_diff('day',DATE '2026-08-03',ts::DATE)//7+1 w, count(*) k FROM o WHERE launched AND part='night' GROUP BY ALL)
SELECT e.customer_id, e.experiment_group g, w.w, coalesce(c.k,0) k FROM exp e CROSS JOIN w LEFT JOIN c USING(customer_id,w)""").df()
p=d.pivot_table(index=['customer_id','g'],columns='w',values='k').reset_index('g')
W=list(range(9,17))
for w in W:
    a=p[p.g=='free_delivery'][w]; b=p[p.g=='control'][w]; diff=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    print(w,round(a.mean(),4),round(b.mean(),4),f"lift {100*diff/b.mean():.1f}% diff {diff:.4f} [{diff-1.96*se:.4f},{diff+1.96*se:.4f}]")
x=np.array(W)-np.mean(W); s=p[W].values@x/(x@x)
a=s[p.g=='free_delivery'];b=s[p.g=='control']; diff=a.mean()-b.mean(); se=np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
print('slope diff per week',diff,diff-1.96*se,diff+1.96*se,2*stats.norm.sf(abs(diff/se)))

# ---- Margin by hour band and city ----
db.execute("""CREATE TABLE x AS WITH n AS (SELECT store_id, ts::DATE d, count(*) k FROM o WHERE launched AND part='night' GROUP BY ALL)
SELECT o.city, o.hr, o.part, gmv::DOUBLE gmv, discount::DOUBLE disc, fee::DOUBLE fee, rc,
 0.22*(gmv-discount)::DOUBLE+fee::DOUBLE net, CASE WHEN part='night' THEN 2300.0/n.k ELSE 0 END store, e.experiment_group g
FROM o JOIN rider USING(hr) JOIN exp e USING(customer_id) LEFT JOIN n ON o.store_id=n.store_id AND o.ts::DATE=n.d WHERE launched""")
band="CASE WHEN hr<4 THEN printf('%02d-%02d',hr,hr+1) WHEN hr<12 THEN '06-12' WHEN hr<18 THEN '12-18' ELSE '18-24' END"
cols="count(*) n, round(avg(gmv),2) gmv, round(avg(disc),2) disc, round(avg(net),2) net, round(avg(rc),2) rider, round(avg(net-rc-7),2) before_store, round(avg(store),2) store, round(avg(net-rc-7-store),2) cm"
for k in ['part',band+' band','city, part','part, g']:
    print(db.sql(f"select {k}, {cols} from x group by all order by all").df().to_string(index=False))
print(db.sql("select city, count(*)/(select count(distinct store_id)*56.0 from o where launched and part='night' and city=x.city) per_store_night, 2300/avg(net-rc-7) breakeven from x where part='night' group by city").df())

# ---- Bonus: day orders and night forecast ----
from scipy import stats
q=lambda x: print(db.sql(x).df().to_string(index=False))
# bonus 1: day orders of night users vs others, before and after
q("""with nu as (select distinct customer_id from o where launched and part='night'),
u as (select e.customer_id, e.experiment_group g, e.customer_id in (select customer_id from nu) night_user,
 count(o.order_id) filter (part='day' and not launched) pre, count(o.order_id) filter (part='day' and launched) post
 from exp e left join o using(customer_id) group by 1,2,3)
select night_user, count(*) users, avg(pre) pre, avg(post) post from u group by 1 order by 1""")
# bonus 2: 4-week night forecast, weekday means of last 28 days
d=db.sql("select ts::date d, count(*) n from o where launched and part='night' group by 1 order by 1").df().set_index('d').n
d.index=pd.to_datetime(d.index)
def fc(tr,h): m=tr[-28:].groupby(tr[-28:].index.dayofweek).mean(); i=pd.date_range(tr.index[-1]+pd.Timedelta('1D'),periods=h); return pd.Series(m.reindex(i.dayofweek).values,index=i)
tr,te=d[:-28],d[-28:]
f=fc(tr,28); naive=pd.Series(np.tile(tr[-7:].values,4),index=te.index)
print('mape',(abs(f.values-te.values)/te.values).mean(),'naive',(abs(naive.values-te.values)/te.values).mean())
F=fc(d,28); print(F.values.reshape(4,7).sum(1), d[-7:].sum(), len(d))
from scipy import stats
u=db.sql("""with nu as (select distinct customer_id from o where launched and part='night')
select e.customer_id, e.experiment_group g, e.customer_id in (select customer_id from nu) nu,
 count(o.order_id) filter (part='day' and not launched) pre, count(o.order_id) filter (part='day' and launched) post
 from exp e left join o using(customer_id) group by 1,2,3""").df()
u['chg']=u.post-u.pre
def diff(a,b):
    d=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b)); print(d,d-1.96*se,d+1.96*se,2*stats.norm.sf(abs(d/se)))
diff(u[u.nu].chg,u[~u.nu].chg)
diff(u[u.g=='free_delivery'].chg,u[u.g=='control'].chg)
