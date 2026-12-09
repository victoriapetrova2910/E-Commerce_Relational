import copy
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from flask import g
from flask_login import login_user
from superset.app import create_app

def metric(sql,label):
    return dict(expressionType='SQL',sqlExpression=sql,hasCustomLabel=True,label=label,
                optionName='metric_'+hashlib.md5((sql+label).encode()).hexdigest()[:12],
                aggregate=None,column=None)

app=create_app()
with app.app_context(),app.test_request_context('/'):
    from superset import db,security_manager
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.connectors.sqla.models import SqlaTable
    from superset.common.query_context_factory import QueryContextFactory
    from superset.commands.chart.data.get_data_command import ChartDataCommand
    admin=security_manager.find_user(username='admin')
    login_user(admin)
    g.user=admin
    d=db.session.get(Dashboard,1)
    layout=json.loads(d.position_json)
    metadata=json.loads(d.json_metadata)
    Path('/tmp/before_range_table.json').write_text(json.dumps(dict(position_json=d.position_json,json_metadata=d.json_metadata),ensure_ascii=False))
    ds=db.session.query(SqlaTable).filter_by(schema='mart',table_name='dash_amount',database_id=1).one()
    for col in ds.columns:
        if col.column_name=='amount_range': col.verbose_name='Сумма одной покупки'
    title='Показатели покупок по диапазонам суммы'
    chart=db.session.query(Slice).filter_by(slice_name=title,datasource_id=ds.id).one_or_none()
    if chart is None:
        chart=Slice(slice_name=title,datasource_id=ds.id,datasource_type='table',viz_type='table',owners=[admin])
        db.session.add(chart)
        db.session.flush()
    p=json.loads(db.session.get(Slice,14).params)
    metrics=[metric('SUM(purchases)','Количество покупок'),
             metric('SUM(purchases)::numeric/NULLIF(SUM(SUM(purchases)) OVER (),0)','Доля покупок, %'),
             metric('SUM(purchase_amount)','Сумма покупок'),
             metric('SUM(purchase_amount)/NULLIF(SUM(SUM(purchase_amount)) OVER (),0)','Доля в общей сумме, %'),
             metric('SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек')]
    sort=metric("MIN(CASE WHEN amount_range LIKE '0%' THEN 1 WHEN amount_range LIKE '1%' THEN 2 WHEN amount_range LIKE '2%' THEN 3 WHEN amount_range LIKE '3%' THEN 4 ELSE 5 END)",'Порядок диапазона')
    p.update(datasource=f'{ds.id}__table',slice_id=chart.id,groupby=['amount_range'],metrics=metrics,
             timeseries_limit_metric=sort,order_desc=False,row_limit=10,page_length=10,
             include_search=False,show_cell_bars=True,column_config={
                 'Количество покупок':{'d3NumberFormat':',.0f'},
                 'Доля покупок, %':{'d3NumberFormat':'.2%'},
                 'Сумма покупок':{'d3NumberFormat':',.2f'},
                 'Доля в общей сумме, %':{'d3NumberFormat':'.2%'},
                 'Средний чек':{'d3NumberFormat':',.2f'}},adhoc_filters=[])
    qc=json.loads(db.session.get(Slice,14).query_context)
    qc.update(datasource=dict(id=ds.id,type='table'),form_data=p,force=True)
    q=qc['queries'][0]
    q.update(columns=['amount_range'],metrics=metrics,orderby=[[sort,True]],row_limit=10,series_columns=['amount_range'])
    for period,expected in [('Весь период',7344075),('2022',1834854)]:
        q['filters']=[dict(col='period',op='IN',val=[period])]
        result=ChartDataCommand(QueryContextFactory().create(**copy.deepcopy(qc))).run()
        data=result['queries'][0]['data']
        assert len(data)==5
        assert sum(r['Количество покупок'] for r in data)==expected
        for label in ['Доля покупок, %','Доля в общей сумме, %']:
            assert abs(sum(Decimal(str(r[label])) for r in data)-1)<Decimal('.00000001')
        assert [r['amount_range'][0] for r in data]==['0','1','2','3','5']
        print('CHECK',period,'5 rows; totals and both shares correct',flush=True)
    q['filters']=[dict(col='period',op='IN',val=['Весь период'])]
    qc['force']=False
    chart.params=json.dumps(p,ensure_ascii=False)
    chart.query_context=json.dumps(qc,ensure_ascii=False)
    chart.description='Точные значения и доли по сумме одной покупки. Доли рассчитаны внутри выбранного периода; итог каждой доли равен 100% до округления.'
    if chart not in d.slices:d.slices.append(chart)
    parent='TAB-coursework-size'
    row_id='ROW-range-summary-table'
    chart_id=f'CHART-range-summary-{chart.id}'
    ancestors=layout[parent]['parents']+[parent]
    layout[row_id]=dict(id=row_id,type='ROW',children=[chart_id],parents=ancestors,meta=dict(background='BACKGROUND_TRANSPARENT'))
    layout[chart_id]=dict(id=chart_id,type='CHART',children=[],parents=ancestors+[row_id],
                          meta=dict(chartId=chart.id,width=12,height=38,sliceName=title,uuid=str(chart.uuid)))
    if row_id not in layout[parent]['children']:layout[parent]['children'].append(row_id)
    for f in metadata.get('native_filter_configuration',[]):
        if f['id']=='NATIVE_FILTER-coursework-period' and chart.id not in f['chartsInScope']:
            f['chartsInScope'].append(chart.id)
    global_ids=metadata.get('global_chart_configuration',{}).get('chartsInScope',[])
    if chart.id not in global_ids:global_ids.append(chart.id)
    d.position_json=json.dumps(layout,ensure_ascii=False)
    d.json_metadata=json.dumps(metadata,ensure_ascii=False)
    db.session.commit()
    print('SAVED table chart',chart.id,'under two charts in',parent,flush=True)
