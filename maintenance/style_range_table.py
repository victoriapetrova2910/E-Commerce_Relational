import json
from superset.app import create_app

app=create_app()
with app.app_context():
    from superset import db
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    d=db.session.get(Dashboard,1)
    s=db.session.get(Slice,44)
    p=json.loads(s.params)
    assert p['groupby']==['amount_range']
    p['show_cell_bars']=True
    s.params=json.dumps(p,ensure_ascii=False)
    q=json.loads(s.query_context)
    q['form_data']=p
    s.query_context=json.dumps(q,ensure_ascii=False)
    start='/* range-table-44-palette:start */'
    end='/* range-table-44-palette:end */'
    css=d.css or ''
    if start in css:
        left,rest=css.split(start,1)
        _,right=rest.split(end,1)
        css=left+right
    scope=':is(.dashboard-chart-id-44, #chart-id-44, #slice-container-44)'
    rules=[start]
    for columns,color in [([2],'#515EB8'),([3,5],'#28C795'),([4,6],'#C263B2')]:
        for col in columns:
            rules.append(f'{scope} tbody td:nth-child({col}) .cell-bar {{ background-color: {color} !important; opacity: .30; }}')
            rules.append(f'{scope} thead th:nth-child({col}) {{ color: {color} !important; }}')
    rules.append(f'{scope} tbody td {{ color: #E7EAF2 !important; }}')
    rules.append(f'{scope} thead th {{ background-color: #1B1D29 !important; padding-top: 12px; padding-bottom: 12px; }}')
    rules.append(end)
    d.css=css.rstrip()+'\n\n'+'\n'.join(rules)+'\n'
    db.session.commit()
    db.session.expire_all()
    assert start in db.session.get(Dashboard,1).css
    print('SAVED table 44: counts blue; shares green; amounts and average check purple. Other tables unchanged.')
