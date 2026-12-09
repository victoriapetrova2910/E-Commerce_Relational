import copy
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
    for ident,expected in [(40,15),(41,15),(42,10)]:
        s=db.session.get(Slice,ident)
        p=json.loads(s.params)
        assert p['orientation']=='horizontal'
        selection=p['timeseries_limit_metric']
        label=p['metrics'][0]['label']
        p.update(x_axis_sort=label,x_axis_sort_asc=True,order_desc=True)
        qc=json.loads(s.query_context)
        qc['form_data']=p
        qc['force']=True
        for q in qc['queries']:
            q['orderby']=[[selection,False]]
            ops=[op for op in q.get('post_processing',[]) if op['operation']!='sort']
            ix=next((i for i,op in enumerate(ops) if op['operation']=='flatten'),len(ops))
            ops.insert(ix,dict(operation='sort',options=dict(by=label,ascending=True)))
            q['post_processing']=ops
        for period in ['Весь период','2022']:
            check=copy.deepcopy(qc)
            for q in check['queries']:
                q['filters']=[f for f in q.get('filters',[]) if f['col']!='period']+[dict(col='period',op='IN',val=[period])]
            result=ChartDataCommand(QueryContextFactory().create(**check)).run()
            data=result['queries'][0]['data']
            vals=[r[label] for r in data]
            assert len(vals)==expected and all(a<=b for a,b in zip(vals,vals[1:]))
            print('CHECK',ident,period,len(vals),'sorted',flush=True)
        if ident==42:
            assert selection['sqlExpression']=='SUM(purchase_amount)'
            assert label=='Средний чек'
        qc['force']=False
        s.params=json.dumps(p,ensure_ascii=False)
        s.query_context=json.dumps(qc,ensure_ascii=False)
    db.session.commit()
    print('SAVED 40,41,42: descending visually from top; original country selection metrics retained.',flush=True)
