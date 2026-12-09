import copy
import hashlib
import json
from flask import g
from flask_login import login_user
from superset.app import create_app

def metric(sql,label):
    return dict(expressionType='SQL',sqlExpression=sql,hasCustomLabel=True,label=label,
                optionName='metric_'+hashlib.md5((sql+label).encode()).hexdigest()[:12],aggregate=None,column=None)

app=create_app()
with app.app_context(),app.test_request_context('/'):
    from superset import db,security_manager
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.models.core import Database
    from superset.connectors.sqla.models import SqlaTable
    from superset.common.query_context_factory import QueryContextFactory
    from superset.commands.chart.data.get_data_command import ChartDataCommand
    admin=security_manager.find_user(username='admin')
    login_user(admin)
    g.user=admin
    d=db.session.get(Dashboard,1)
    ds=db.session.query(SqlaTable).filter_by(database_id=1,schema='mart',table_name='dash_top_buyers').one_or_none()
    if ds is None:
        ds=SqlaTable(table_name='dash_top_buyers',schema='mart',database=db.session.get(Database,1),owners=[admin])
        db.session.add(ds)
        ds.fetch_metadata()
        db.session.flush()
    for c in ds.columns:
        if c.column_name=='customer_id':c.verbose_name='ID покупателя'
    title='Топ-10 покупателей по количеству покупок'
    table=db.session.query(Slice).filter_by(slice_name=title,datasource_id=ds.id).one_or_none()
    if table is None:
        table=Slice(slice_name=title,viz_type='table',datasource_id=ds.id,datasource_type='table',owners=[admin])
        db.session.add(table)
        db.session.flush()
    mets=[metric('MAX(purchase_orders)','Количество покупок'),
          metric('MAX(purchase_amount)','Сумма покупок'),
          metric('MAX(average_order_value)','Средний чек'),
          metric("MAX(TO_CHAR(last_purchase_date,'DD.MM.YYYY'))",'Дата последней покупки')]
    p=json.loads(db.session.get(Slice,44).params)
    ranking=metric('MAX(purchase_orders)*1000000000+MAX(purchase_amount)','Порядок рейтинга')
    p.update(datasource=f'{ds.id}__table',slice_id=table.id,groupby=['customer_id'],metrics=mets,
             timeseries_limit_metric=ranking,order_desc=True,row_limit=100,show_cell_bars=True,
             column_config={'Количество покупок':{'d3NumberFormat':',.0f'},
                            'Сумма покупок':{'d3NumberFormat':',.2f'},'Средний чек':{'d3NumberFormat':',.2f'}},
             adhoc_filters=[],extra_form_data={},include_search=False)
    qc=json.loads(db.session.get(Slice,44).query_context)
    qc.update(datasource=dict(id=ds.id,type='table'),form_data=p,force=True)
    qc['queries'][0].update(filters=[],columns=['customer_id'],metrics=mets,
                            orderby=[[ranking,False],['customer_id',True]],
                            row_limit=100,series_columns=['customer_id'])
    result=ChartDataCommand(QueryContextFactory().create(**copy.deepcopy(qc))).run()
    rows=result['queries'][0]['data']
    assert len(rows)==10 and len({r['customer_id'] for r in rows})==10
    assert rows[0]['Количество покупок']==16 and rows[0]['customer_id']=='986494'
    assert all(rows[i]['Количество покупок']>=rows[i+1]['Количество покупок'] for i in range(9))
    qc['force']=False
    table.params=json.dumps(p,ensure_ascii=False)
    table.query_context=json.dumps(qc,ensure_ascii=False)
    table.description='За всю историю до 31.08.2025. Сначала количество покупок по убыванию, при равенстве — сумма покупок, затем ID. Фильтр года не применяется.'
    card_title='Максимум покупок у одного покупателя'
    card=db.session.query(Slice).filter_by(slice_name=card_title,datasource_id=ds.id).one_or_none()
    if card is None:
        card=Slice(slice_name=card_title,viz_type='big_number_total',datasource_id=ds.id,datasource_type='table',owners=[admin])
        db.session.add(card)
        db.session.flush()
    cp=json.loads(db.session.get(Slice,15).params)
    cp.update(datasource=f'{ds.id}__table',slice_id=card.id,metric=metric('MAX(purchase_orders)',card_title),
              y_axis_format=',.0f',subheader='',header_font_size=.65,adhoc_filters=[])
    cq=json.loads(db.session.get(Slice,15).query_context)
    cq.update(datasource=dict(id=ds.id,type='table'),form_data=cp,force=True)
    cq['queries'][0].update(filters=[],columns=[],metrics=[cp['metric']],orderby=[[cp['metric'],False]])
    cr=ChartDataCommand(QueryContextFactory().create(**copy.deepcopy(cq))).run()
    assert cr['queries'][0]['data'][0][card_title]==16
    cq['force']=False
    card.params=json.dumps(cp,ensure_ascii=False)
    card.query_context=json.dumps(cq,ensure_ascii=False)
    for s in [table,card]:
        if s not in d.slices:d.slices.append(s)
    layout=json.loads(d.position_json)
    parent='TAB-coursework-behavior'
    ancestors=layout[parent]['parents']+[parent]
    rid='ROW-active-buyers-ranking'
    ids=[]
    for s,w,h in [(card,3,22),(table,9,47)]:
        ident=f'CHART-active-buyers-{s.id}'
        ids.append(ident)
        layout[ident]=dict(id=ident,type='CHART',children=[],parents=ancestors+[rid],
                           meta=dict(chartId=s.id,width=w,height=h,sliceName=s.slice_name,uuid=str(s.uuid)))
    layout[rid]=dict(id=rid,type='ROW',children=ids,parents=ancestors,meta=dict(background='BACKGROUND_TRANSPARENT'))
    if rid not in layout[parent]['children']:layout[parent]['children'].append(rid)
    nr='ROW-active-buyers-note'
    mid='MARKDOWN-active-buyers-note'
    layout[nr]=dict(id=nr,type='ROW',children=[mid],parents=ancestors,meta=dict(background='BACKGROUND_TRANSPARENT'))
    layout[mid]=dict(id=mid,type='MARKDOWN',children=[],parents=ancestors+[nr],meta=dict(width=12,height=8,
        code='**Топ-10 за всю историю:** сортировка по числу покупок, при равенстве — по общей сумме. Максимум — 16 покупок; его достигли несколько покупателей. Фильтр года не применяется.'))
    if nr not in layout[parent]['children']:layout[parent]['children'].append(nr)
    d.position_json=json.dumps(layout,ensure_ascii=False)
    md=json.loads(d.json_metadata)
    for f in md.get('native_filter_configuration',[]):
        excluded=f.setdefault('scope',{}).setdefault('excluded',[])
        for s in [table,card]:
            if s.id not in excluded:excluded.append(s.id)
            if s.id in f.get('chartsInScope',[]):f['chartsInScope'].remove(s.id)
    for s in [table,card]:
        global_ids=md['global_chart_configuration']['chartsInScope']
        if s.id not in global_ids:global_ids.append(s.id)
    d.json_metadata=json.dumps(md,ensure_ascii=False)
    css=d.css or ''
    for start,end in [('/* range-table-44-palette:start */','/* range-table-44-palette:end */'),
                      ('/* all-dashboard-tables-palette:start */','/* all-dashboard-tables-palette:end */')]:
        if start in css:
            left,rest=css.split(start,1)
            _,right=rest.split(end,1)
            css=left+right
    rules=['/* all-dashboard-tables-palette:start */']
    count=0
    for s in d.slices:
        if s.viz_type!='table':continue
        count+=1
        tp=json.loads(s.params)
        tp['show_cell_bars']=True
        s.params=json.dumps(tp,ensure_ascii=False)
        tq=json.loads(s.query_context)
        tq['form_data']=tp
        s.query_context=json.dumps(tq,ensure_ascii=False)
        scope=f':is(.dashboard-chart-id-{s.id}, #chart-id-{s.id}, #slice-container-{s.id})'
        labels=[x if isinstance(x,str) else x.get('label','') for x in tp.get('groupby',[])]+[m if isinstance(m,str) else m['label'] for m in tp.get('metrics',[])]
        for i,label in enumerate(labels,1):
            lower=label.lower()
            if 'дата' in lower or lower in tp.get('groupby',[]):continue
            color='#C263B2' if any(x in lower for x in ['сумм','чек']) and 'доля' not in lower else '#28C795' if any(x in lower for x in ['доля','%','на покупателя']) else '#515EB8'
            rules.append(f'{scope} tbody td:nth-child({i}) .cell-bar {{ background-color: {color} !important; opacity: .30; }}')
            rules.append(f'{scope} thead th:nth-child({i}) {{ color: {color} !important; }}')
        rules.append(f'{scope} tbody td {{ color: #E7EAF2 !important; }}')
        rules.append(f'{scope} thead th {{ background-color: #1B1D29 !important; padding-top: 12px; padding-bottom: 12px; }}')
    rules.append('/* all-dashboard-tables-palette:end */')
    d.css=css.rstrip()+'\n\n'+'\n'.join(rules)+'\n'
    db.session.commit()
    print('SAVED ranking',table.id,'maximum card',card.id,'colored tables',count,flush=True)
    print('CHECK 10 unique customers; max=16; leader=986494; colors scoped separately to each table',flush=True)
