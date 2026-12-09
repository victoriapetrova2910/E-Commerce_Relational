import copy
import json
import time
from pathlib import Path
from flask import g
from flask_login import login_user
from superset.app import create_app

app = create_app()
with app.app_context(), app.test_request_context('/'):
    from superset import db, security_manager
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.common.query_context_factory import QueryContextFactory
    from superset.commands.chart.data.get_data_command import ChartDataCommand
    admin = security_manager.find_user(username='admin')
    login_user(admin)
    g.user = admin
    report = json.loads(Path('/tmp/dashboard_build_report.json').read_text())
    checks = []
    for spec in report['charts']:
        chart = db.session.get(Slice,spec['id'])
        original = json.loads(chart.query_context)
        for period in ['Весь период','2022']:
            qc = copy.deepcopy(original)
            has_period = False
            for q in qc['queries']:
                for f in q['filters']:
                    if f['col'] == 'period':
                        f['val'] = [period]
                        has_period = True
            if period == '2022' and not has_period:
                continue
            qc['force'] = True
            start = time.monotonic()
            result = ChartDataCommand(QueryContextFactory().create(**qc)).run()
            for q in result['queries']:
                assert q.get('status') != 'failed', q.get('error')
                assert q.get('data'), (spec['key'],period,'empty')
            checks.append(dict(chart=spec['key'],period=period,
                               seconds=round(time.monotonic()-start,3),
                               rows=[q.get('rowcount') for q in result['queries']]))
            if spec['key'] in ['purchases','buyers','amount','aov']:
                print(spec['key'],period,result['queries'][0]['data'],flush=True)
    d = db.session.get(Dashboard,1)
    snapshot = dict(title=d.dashboard_title,position_json=d.position_json,
                    json_metadata=d.json_metadata,css=d.css,
                    charts=[dict(id=s.id,title=s.slice_name,params=s.params,
                                 query_context=s.query_context) for s in d.slices])
    Path('/tmp/dashboard_final_snapshot.json').write_text(json.dumps(snapshot,ensure_ascii=False,indent=2))
    Path('/tmp/dashboard_final_checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    print('PASSED',len(checks),'chart/period checks; MAX',max(c['seconds'] for c in checks),flush=True)
