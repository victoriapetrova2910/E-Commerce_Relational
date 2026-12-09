import json
from superset.app import create_app

app=create_app()
with app.app_context():
    from superset import db
    from superset.models.dashboard import Dashboard
    d=db.session.get(Dashboard,1)
    ids={s.id for s in d.slices if s.viz_type=='big_number_total'}
    layout=json.loads(d.position_json)
    for node in layout.values():
        if isinstance(node,dict) and node.get('type')=='CHART' and node.get('meta',{}).get('chartId') in ids:
            node['meta']['height']=22
    d.position_json=json.dumps(layout,ensure_ascii=False)
    start='/* aligned-dashboard-kpis:start */'
    end='/* aligned-dashboard-kpis:end */'
    css=d.css or ''
    if start in css:
        left,rest=css.split(start,1)
        _,right=rest.split(end,1)
        css=left+right
    scope=':is('+', '.join(f'.dashboard-chart-id-{i}' for i in sorted(ids))+')'
    rules=[start,
        f'{scope} [data-test="slice-header"] {{ height: 66px !important; min-height: 66px !important; max-height: 66px !important; flex-shrink: 0; align-items: flex-start; }}',
        f'{scope} .header-title {{ font-size: 16px !important; line-height: 22px !important; -webkit-line-clamp: 3 !important; }}',
        f'{scope} .superset-legacy-chart-big-number {{ justify-content: flex-start !important; padding-top: 8px; overflow: visible !important; }}',
        f'{scope} .superset-legacy-chart-big-number .header-line {{ font-size: clamp(32px, 3.2vw, 64px) !important; line-height: 1 !important; height: 72px !important; min-height: 72px; margin: 0 !important; align-items: center !important; color: #28C795 !important; }}',
        end]
    d.css=css.rstrip()+'\n\n'+'\n'.join(rules)+'\n'
    db.session.commit()
    print('SAVED',len(ids),'KPI: same card height, 66px title area, common responsive number size, fixed value alignment.')
