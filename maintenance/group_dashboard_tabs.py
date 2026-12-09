import copy
import json
from collections import Counter
from pathlib import Path
from superset.app import create_app

app=create_app()
with app.app_context():
    from superset import db
    from superset.models.dashboard import Dashboard
    d=db.session.get(Dashboard,1)
    old=json.loads(d.position_json)
    md=json.loads(d.json_metadata)
    Path('/tmp/before_nested_tabs_20261205.json').write_text(json.dumps(dict(position_json=d.position_json,json_metadata=d.json_metadata),ensure_ascii=False))
    layout=copy.deepcopy(old)
    def chart_counts(tree):
        counts=Counter()
        visited=set()
        def walk(key):
            assert key not in visited,('duplicate or cycle',key)
            visited.add(key)
            n=tree[key]
            if n['type']=='CHART':counts[n['meta']['chartId']]+=1
            for child in n.get('children',[]):walk(child)
        walk('ROOT_ID')
        return counts,visited
    before,_=chart_counts(old)
    charts={n['meta']['chartId']:k for k,n in layout.items() if isinstance(n,dict) and n.get('type')=='CHART'}
    def create(key,kind,children=None,meta=None):
        layout[key]=dict(id=key,type=kind,children=children or [],parents=[],meta=meta or {})
        return key
    def row(key,ids,widths):
        children=[charts[i] for i in ids]
        for i,w in zip(ids,widths):layout[charts[i]]['meta']['width']=w
        return create(key,'ROW',children,dict(background='BACKGROUND_TRANSPARENT'))
    def tab(key,title,children):
        return create(key,'TAB',children,dict(text=title,defaultText='Tab title',placeholder='Tab title'))
    def nest(parent,key,children,kpirow):
        create(key,'TABS',children)
        layout[parent]['children']=[kpirow,key]
    # Existing KPI rows stay above the nested tabs, including the fifth behavior KPI.
    activity=tab('TAB-behavior-activity','Активность',[
        row('ROW-behavior-frequency-recency',[21,22],[6,6]),
        row('ROW-active-buyers-ranking',[45],[12])])
    rfm=tab('TAB-behavior-rfm','RFM-анализ',[
        'ROW-coursework-43',row('ROW-behavior-rfm-details',[23,24],[5,7])])
    nest('TAB-coursework-behavior','TABS-behavior-sections',[activity,rfm],'ROW-coursework-38')
    categories=tab('TAB-products-categories','Категории',['ROW-coursework-64','ROW-coursework-67'])
    goods=tab('TAB-products-brands','Товары и бренды',['ROW-coursework-71','ROW-coursework-74'])
    nest('TAB-coursework-products','TABS-products-sections',[categories,goods],'ROW-coursework-59')
    countries=tab('TAB-geo-customers','Страны покупателей',['ROW-coursework-84','ROW-coursework-87','ROW-coursework-92'])
    shipping=tab('TAB-geo-shipping','Страны доставки',[row('ROW-geo-shipping',[41],[12])])
    check=tab('TAB-geo-average-check','Средний чек',[row('ROW-geo-average-check',[42],[12])])
    nest('TAB-coursework-geography','TABS-geography-sections',[countries,shipping,check],'ROW-coursework-79')
    # Remove superseded row containers only; every chart remains reachable exactly once.
    for key in ['ROW-coursework-48','ROW-coursework-53','ROW-coursework-89']:
        layout.pop(key,None)
    def set_parents(key,parents):
        n=layout[key]
        n['parents']=parents
        for child in n.get('children',[]):set_parents(child,parents+[key])
    set_parents('ROOT_ID',[])
    after,reachable=chart_counts(layout)
    assert before==after,('changed chart membership',before-after,after-before)
    assert all(v==1 for v in after.values())
    for f in md.get('native_filter_configuration',[]):
        included=set(f.get('chartsInScope',[]))
        def has_scoped_chart(key):
            n=layout[key]
            return (n['type']=='CHART' and n['meta']['chartId'] in included) or any(has_scoped_chart(c) for c in n.get('children',[]))
        f['tabsInScope']=[key for key in reachable if layout[key]['type']=='TAB' and has_scoped_chart(key)]
    d.position_json=json.dumps(layout,ensure_ascii=False)
    d.json_metadata=json.dumps(md,ensure_ascii=False)
    db.session.commit()
    saved=json.loads(db.session.get(Dashboard,1).position_json)
    assert chart_counts(saved)[0]==before
    print('SAVED: 7 nested tabs in 3 sections;',sum(after.values()),'charts preserved exactly once; KPI rows retained; filter scope updated.',flush=True)
    for key in [activity,rfm,categories,goods,countries,shipping,check]:
        print(key,layout[key]['meta']['text'],layout[key]['children'],flush=True)
