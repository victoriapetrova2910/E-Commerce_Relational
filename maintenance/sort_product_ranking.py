import json
from flask import g
from flask_login import login_user
from superset.app import create_app

app=create_app()
with app.app_context(),app.test_request_context('/'):
    from superset import db,security_manager
    from superset.models.slice import Slice
    from superset.common.query_context_factory import QueryContextFactory
    from superset.commands.chart.data.get_data_command import ChartDataCommand
    admin=security_manager.find_user(username='admin')
    login_user(admin)
    g.user=admin
    s=db.session.get(Slice,31)
    p=json.loads(s.params)
    assert p['x_axis']=='product_name' and p['orientation']=='horizontal'
    label=p['metrics'][0]['label']
    # Category order runs bottom-to-top on the horizontal chart.
    p.update(x_axis_sort=label,x_axis_sort_asc=True,order_desc=True,
             timeseries_limit_metric=p['metrics'][0])
    qc=json.loads(s.query_context)
    qc['form_data']=p
    qc['force']=True
    for q in qc['queries']:
        q['orderby']=[[p['metrics'][0],False]]
        ops=[op for op in q.get('post_processing',[]) if op['operation']!='sort']
        ix=next((i for i,op in enumerate(ops) if op['operation']=='flatten'),len(ops))
        ops.insert(ix,dict(operation='sort',options=dict(by=label,ascending=True)))
        q['post_processing']=ops
    result=ChartDataCommand(QueryContextFactory().create(**qc)).run()
    data=result['queries'][0]['data']
    vals=[r[label] for r in data]
    assert all(a<=b for a,b in zip(vals,vals[1:]))
    qc['force']=False
    s.params=json.dumps(p,ensure_ascii=False)
    s.query_context=json.dumps(qc,ensure_ascii=False)
    db.session.commit()
    print('SAVED chart31 sorted by units; largest at top. Rows:',len(data),'min:',vals[0],'max:',vals[-1],flush=True)
