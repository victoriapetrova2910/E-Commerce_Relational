"""Build the coursework dashboard using Superset's own ORM and query commands."""
import copy
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

from flask import g
from flask_login import login_user
from superset.app import create_app

app = create_app()
REPORT = {'charts': [], 'queries': [], 'warnings': []}

def dump(value):
    return json.dumps(value, ensure_ascii=False)

def metric(sql, label):
    return dict(expressionType='SQL', sqlExpression=sql, column=None, aggregate=None,
                hasCustomLabel=True, label=label, optionName='metric_'+hashlib.md5((sql+label).encode()).hexdigest()[:12])

with app.app_context(), app.test_request_context('/'):
    from superset import db, security_manager
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.connectors.sqla.models import SqlaTable, TableColumn
    from superset.models.core import Database
    from superset.commands.chart.data.get_data_command import ChartDataCommand
    from superset.common.query_context_factory import QueryContextFactory
    from superset.examples import countries

    admin = security_manager.find_user(username='admin')
    login_user(admin)
    g.user = admin
    dashboard = db.session.get(Dashboard, 1)
    database = db.session.get(Database, 1)
    backup = json.loads(Path('/tmp/dashboard_backup_before_completion.json').read_text())
    templates = {c['id']: json.loads(c['params']) for c in backup['charts']}
    datasets = {}
    charts = {}
    period_charts = []

    table_names = ['dash_kpi','dash_year_dynamics','dash_quarter_dynamics','dash_weekday',
                   'dash_payment','dash_amount','dash_basket','dash_segments','dash_behavior_kpi',
                   'dash_frequency','dash_recency','dash_rf_matrix','dash_product',
                   'dash_product_kpi','dash_category_dynamics','dash_country','dash_shipping','dash_geo_kpi']
    for name in table_names:
        table = db.session.query(SqlaTable).filter_by(database_id=1, schema='mart', table_name=name).one_or_none()
        if table is None:
            table = SqlaTable(table_name=name, schema='mart', database=database,
                             owners=[admin], created_by=admin, changed_by=admin)
            db.session.add(table)
            table.fetch_metadata()
            db.session.flush()
        datasets[name] = table

    # Mapping uses Superset's bundled geographic dictionary; original names remain in tables.
    aliases = {
        'United States of America':'United States','Russian Federation':'Russia',
        'Korea':'South Korea','Kyrgyz Republic':'Kyrgyzstan','Czech Republic':'Czechia',
        'Slovakia (Slovak Republic)':'Slovakia','Libyan Arab Jamahiriya':'Libya',
        'Syrian Arab Republic':'Syria',"Lao People's Democratic Republic":'Laos',
        'Brunei Darussalam':'Brunei','Macedonia':'North Macedonia',
        'North Macedonia':'Macedonia', 'Swaziland':'Eswatini',
        "Cote d'Ivoire":'Ivory Coast','Cape Verde':'Cabo Verde',
        'Bolivia':'Bolivia','Iran':'Iran','Moldova':'Moldova',
        'Palestinian Territory':'Palestine','Taiwan':'Taiwan',
        'Holy See (Vatican City State)':'Vatican City',
        'Antarctica (the territory South of 60 deg S)':'Antarctica',
        'British Indian Ocean Territory (Chagos Archipelago)':'British Indian Ocean Territory',
        'Bouvet Island (Bouvetoya)':'Bouvet Island','Pitcairn Islands':'Pitcairn',
        'Svalbard & Jan Mayen Islands':'Svalbard and Jan Mayen',
    }
    with database.get_sqla_engine() as engine:
        from sqlalchemy import text
        names = [r[0] for r in engine.connect().execute(text("SELECT country FROM mart.dash_country WHERE period='Весь период'"))]
    country_cases = []
    unknown = []
    for name in names:
        entry = countries.get('name', name) or countries.get('name', aliases.get(name, name))
        if not entry:
            # Conservative alternate spellings present in the bundled reference.
            more = {'Czech Republic':'Czech Republic','Swaziland':'Swaziland',
                    'Holy See (Vatican City State)':'Vatican City State',
                    "Cote d'Ivoire":"Côte d'Ivoire",'United States of America':'United States of America'}
            entry = countries.get('name',more.get(name,name))
        if entry:
            country_cases.append("WHEN country='"+name.replace("'","''")+"' THEN '"+entry['cca3']+"'")
        else:
            unknown.append(name)
    geo = datasets['dash_country']
    iso = next((c for c in geo.columns if c.column_name=='country_iso3'),None)
    if iso is None:
        iso=TableColumn(column_name='country_iso3',type='VARCHAR',groupby=True,filterable=True,is_dttm=False)
        geo.columns.append(iso)
    iso.expression='CASE '+' '.join(country_cases)+" ELSE 'XXX' END"
    REPORT['unmapped_geographic_names'] = unknown

    base = dict(matrixify_enable=False, adhoc_filters=[], row_limit=1000, color_scheme='supersetColors',
                show_legend=True, legendType='scroll', legendOrientation='bottom',
                rich_tooltip=True, y_axis_format='SMART_NUMBER', x_axis_time_format='smart_date',
                x_axis_title_margin=28, y_axis_title_margin=38, y_axis_title_position='Left',
                minorSplitLine=False, truncateYAxis=False, truncateXAxis=True, logAxis=False,
                xAxisLabelRotation=0, xAxisLabelInterval='auto', zoomable=False,
                extra_form_data={}, time_range='No filter', time_grain_sqla='P1D',
                echart_options='{}', annotation_layers=[], dashboards=[1])

    def add(key, title, source, viz, params, existing=None, description=''):
        table=datasets[source]
        chart=db.session.get(Slice, existing) if existing else db.session.query(Slice).filter_by(slice_name=title).one_or_none()
        if chart is None:
            chart=Slice(slice_name=title, owners=[admin], created_by=admin)
            db.session.add(chart)
        p=copy.deepcopy(base)
        p.update(params)
        p.update(datasource=f'{table.id}__table', viz_type=viz)
        chart.slice_name=title
        chart.datasource_id=table.id
        chart.datasource_type='table'
        chart.datasource_name=table.table_name
        chart.viz_type=viz
        chart.description=description
        chart.cache_timeout=3600
        chart.changed_by=admin
        db.session.flush()
        p['slice_id']=chart.id
        chart.params=dump(p)
        charts[key]=chart
        if any(c.column_name=='period' for c in table.columns):
            period_charts.append(chart.id)
        REPORT['charts'].append(dict(id=chart.id,key=key,title=title,source=source,type=viz))
        return chart

    def kpi(key,title,source,sql,fmt='SMART_NUMBER',existing=None,sub=''):
        return add(key,title,source,'big_number_total',
            dict(metric=metric(sql,title),header_font_size=.52,subtitle_font_size=.14,
                 subheader=sub,show_metric_name=False,y_axis_format=fmt,
                 time_format='smart_date',conditional_formatting=[]),existing)

    def bar(key,title,source,x,sql,label,limit=100,sort=True,horizontal=False,existing=None):
        return add(key,title,source,'echarts_timeseries_bar',dict(
            x_axis=x,metrics=[metric(sql,label)],groupby=[],orientation='horizontal' if horizontal else 'vertical',
            order_desc=sort,row_limit=limit,show_value=True,show_legend=False,
            color_by_primary_axis=False,stack=None,opacity=1,
            x_axis_title='' if horizontal else '',y_axis_title='',
            timeseries_limit_metric=metric(sql,label) if sort else None,
            sort_series_type='sum',sort_series_ascending=not sort,
            x_axis_sort_series='name',x_axis_sort_series_ascending=True,
            showTooltipTotal=False,showTooltipPercentage=False),existing)

    def mixed(key,title,source,x,a,b,left,right,grain='P1D',existing=None,secondary_format='SMART_NUMBER',show=False):
        return add(key,title,source,'mixed_timeseries',dict(
            x_axis=x,time_grain_sqla=grain,metrics=[metric(sql,label) for sql,label in a],
            metrics_b=[metric(sql,label) for sql,label in b],groupby=[],groupby_b=[],
            adhoc_filters_b=[],row_limit_b=1000,order_desc=False,order_desc_b=False,
            comparison_type='values',comparison_type_b='values',
            seriesType='bar',seriesTypeB='line',yAxisIndex=0,yAxisIndexB=1,
            stack=False,stackB=False,area=False,areaB=False,opacity=1,opacityB=1,
            show_value=show,show_valueB=False,markerEnabled=False,markerEnabledB=True,markerSizeB=6,
            sort_series_type='name',sort_series_typeB='name',sort_series_ascending=True,sort_series_ascendingB=True,
            y_axis_title=left,yAxisTitleSecondary=right,y_axis_format_secondary=secondary_format,
            y_axis_bounds=[0,None],y_axis_bounds_secondary=[None,None],
            show_query_identifiers=False,showTooltipTotal=False,showTooltipPercentage=False,
            x_axis_title='Год' if grain=='P1Y' else 'Квартал' if grain=='P3M' else '',
            tooltipTimeFormat='%Y Q%q' if grain=='P3M' else 'smart_date',
            logAxisSecondary=False,minorTicks=False),existing)

    def pie(key,title,source,dim,sql,label,existing=None):
        p=copy.deepcopy(templates[6])
        for field in list(p):
            if field.startswith('matrixify_'):p.pop(field)
        p.update(groupby=[dim],metric=metric(sql,label),adhoc_filters=[],
                 color_scheme='supersetColors',label_type='key_percent',number_format='SMART_NUMBER',
                 show_labels=True,labels_outside=True,label_line=True,show_total=False,
                 show_labels_threshold=3,donut=True,innerRadius=45,outerRadius=78,
                 legendOrientation='bottom',row_limit=100)
        return add(key,title,source,'pie',p,existing)

    def table_chart(key,title,source,group,metrics,limit=100,order=None):
        return add(key,title,source,'table',dict(
            query_mode='aggregate',groupby=group,metrics=[metric(sql,label) for sql,label in metrics],
            all_columns=[],percent_metrics=[],order_by_cols=[],row_limit=limit,
            order_desc=True,server_pagination=False,page_length=10,
            include_search=True,table_timestamp_format='smart_date',
            number_format='SMART_NUMBER',show_cell_bars=True,
            timeseries_limit_metric=metric(*(order or metrics[0])),
            column_config={label:{'d3NumberFormat':'.1%' if '%' in label else ',.2f' if 'чек' in label.lower() else 'SMART_NUMBER'}
                           for _,label in metrics}))

    # Overview: preserve the chart identities the user already built.
    kpi('purchases','Количество покупок','dash_kpi','SUM(purchases)',existing=1)
    kpi('buyers','Количество покупателей','dash_kpi','SUM(buyers)',existing=2)
    kpi('amount','Сумма покупок','dash_kpi','SUM(purchase_amount)',existing=3)
    kpi('aov','Средний чек','dash_kpi','SUM(purchase_amount)/NULLIF(SUM(purchases),0)',existing=4)
    mixed('annual','Покупки, покупатели и сумма покупок по годам','dash_year_dynamics','period_date',
          [('SUM(purchases)','Покупки'),('SUM(buyers)','Покупатели')],
          [('SUM(purchase_amount)','Сумма покупок')],'Количество','Сумма покупок','P1Y',existing=5)
    mixed('quarter','Количество покупок и квартальное изменение','dash_quarter_dynamics','period_date',
          [('SUM(purchases)','Количество покупок')],[('MAX(purchase_change)','Изменение к прошлому кварталу, %')],
          'Количество покупок','Изменение, %','P3M',secondary_format='.1%')
    mixed('weekday','Покупки и средний чек по дням недели','dash_weekday','weekday_label',
          [('SUM(purchases)/NULLIF(SUM(covered_days),0)','Покупок в среднем за день')],
          [('SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек')],
          'Покупок за день','Средний чек',secondary_format=',.0f',show=True)
    mixed('amount_range','Количество и сумма покупок по диапазонам','dash_amount','amount_range',
          [('SUM(purchases)','Количество покупок')],[('SUM(purchase_amount)','Сумма покупок')],
          'Количество покупок','Сумма покупок',existing=8,show=True)
    mixed('basket','Размер корзины и средний чек','dash_basket','basket_range',
          [('SUM(purchases)','Количество покупок')],[('SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек')],
          'Количество покупок','Средний чек',secondary_format=',.0f',show=True)
    pie('payment','Доля покупок по способам оплаты','dash_payment','payment_method','SUM(purchases)','Количество покупок',existing=6)
    bar('payment_aov','Средний чек по способам оплаты','dash_payment','payment_method',
        'SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек',horizontal=True)
    table_chart('payment_table','Показатели по способам оплаты','dash_payment',['payment_method'],
                [('SUM(purchases)','Покупки'),('SUM(purchase_amount)','Сумма покупок'),
                 ('SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек')])

    # Behavior is a historical snapshot, deliberately outside the year filter.
    kpi('b_buyers','Покупатели за всю историю','dash_behavior_kpi','SUM(buyers)')
    kpi('b_repeat','Повторные покупатели, %','dash_behavior_kpi','SUM(repeat_buyers)/NULLIF(SUM(buyers),0)','.1%')
    kpi('b_frequency','Покупок на покупателя','dash_behavior_kpi','SUM(purchases)/NULLIF(SUM(buyers),0)',',.2f')
    kpi('b_recency','Медианная давность покупки, дней','dash_behavior_kpi','MAX(median_recency)',',.0f')
    pie('segment_pie','Состав покупателей по RFM-сегментам','dash_segments','customer_segment','SUM(buyers)','Покупатели')
    bar('segment_amount','Сумма покупок по RFM-сегментам','dash_segments','customer_segment',
        'SUM(purchase_amount)','Сумма покупок',horizontal=True)
    bar('frequency','Распределение покупателей по числу покупок','dash_frequency','frequency_group','SUM(buyers)','Покупатели',sort=False)
    bar('recency','Давность последней покупки','dash_recency','recency_group','SUM(buyers)','Покупатели',sort=False)
    add('rf','Матрица RFM: давность и частота','dash_rf_matrix','heatmap_v2',dict(
        x_axis='f_score',groupby='r_score',metric=metric('SUM(buyers)','Покупатели'),
        sort_x_axis='alpha_asc',sort_y_axis='alpha_asc',normalize_across='heatmap',
        linear_color_scheme='superset_seq_1',normalized=False,show_values=True,show_percentage=False,
        border_width=1,border_color={'r':38,'g':40,'b':48,'a':1},
        y_axis_format='SMART_NUMBER',legend_type='continuous',xscale_interval=1,yscale_interval=1,
        value_bounds=[0,None],left_margin='auto',bottom_margin='auto'))
    table_chart('segments_table','Показатели RFM-сегментов','dash_segments',['customer_segment'],
        [('SUM(buyers)','Покупатели'),('SUM(purchases)','Покупки'),('SUM(purchase_amount)','Сумма покупок'),
         ('SUM(purchases)/NULLIF(SUM(buyers),0)','Покупок на покупателя')])

    # Products: all money is item line_amount, never duplicated order totals.
    kpi('units','Продано единиц товара','dash_product_kpi','SUM(units)')
    kpi('products','Куплено разных товаров','dash_product_kpi','SUM(products)',',.0f')
    kpi('categories','Товарных категорий','dash_product_kpi','SUM(categories)',',.0f')
    kpi('basket_units','Товаров в одной покупке','dash_product_kpi','MAX(units_per_purchase)',',.2f')
    mixed('category','Количество товаров и сумма покупок по категориям','dash_product','category',
          [('SUM(units)','Единиц товара')],[('SUM(purchase_amount)','Сумма покупок')],
          'Единиц товара','Сумма покупок',show=True)
    pie('category_share','Доли категорий в сумме покупок','dash_product','category','SUM(purchase_amount)','Сумма покупок')
    bar('top_products','Топ-15 товаров по количеству единиц','dash_product','product_name','SUM(units)','Единиц товара',limit=15,horizontal=True)
    bar('brands','Сумма покупок по брендам','dash_product','brand','SUM(purchase_amount)','Сумма покупок',horizontal=True)
    add('category_dynamics','Сумма покупок по категориям и кварталам','dash_category_dynamics','echarts_timeseries_line',dict(
        x_axis='period_date',time_grain_sqla='P3M',metrics=[metric('SUM(purchase_amount)','Сумма покупок')],
        groupby=['category'],seriesType='line',area=True,stack='stack',opacity=.65,
        markerEnabled=False,show_value=False,order_desc=False,y_axis_title='Сумма покупок',
        x_axis_title='Квартал',show_legend=True,legendOrientation='bottom',
        sort_series_type='sum',sort_series_ascending=False,tooltipTimeFormat='%Y Q%q'))
    table_chart('products_table','Топ-20 товаров по сумме покупок','dash_product',['product_name','category','brand'],
                [('SUM(purchase_amount)','Сумма покупок'),('SUM(units)','Единиц товара')],limit=20)

    # Geography distinguishes customer location from shipping location.
    kpi('customer_countries','Стран покупателей','dash_geo_kpi','SUM(customer_countries)',',.0f')
    kpi('shipping_countries','Стран доставки','dash_geo_kpi','SUM(shipping_countries)',',.0f')
    kpi('geo_buyers','Покупатели выбранного периода','dash_geo_kpi','SUM(buyers)')
    kpi('different_country','Страна доставки отличается, %','dash_geo_kpi','MAX(different_country_share)','.1%')
    add('map','Сумма покупок на карте стран покупателей','dash_country','world_map',dict(
        entity='country_iso3',country_fieldtype='cca3',metric=metric('SUM(purchase_amount)','Сумма покупок'),
        secondary_metric=metric('SUM(buyers)','Покупатели'),groupby=['country_iso3'],
        show_bubbles=False,max_bubble_size=20,linear_color_scheme='superset_seq_1',
        number_format='SMART_NUMBER',color_scheme='supersetColors',row_limit=300,
        show_legend=True))
    bar('country_rank','Топ-15 стран покупателей по сумме покупок','dash_country','country','SUM(purchase_amount)','Сумма покупок',limit=15,horizontal=True)
    bar('shipping_rank','Топ-15 стран доставки по количеству покупок','dash_shipping','shipping_country','SUM(purchases)','Количество покупок',limit=15,horizontal=True)
    bar('country_aov','Средний чек: топ-10 стран по сумме покупок','dash_country','country',
        'SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек',limit=10,horizontal=True)
    # Select the largest countries by total amount, then display their average check.
    p=json.loads(charts['country_aov'].params)
    p['timeseries_limit_metric']=metric('SUM(purchase_amount)','Сумма покупок')
    charts['country_aov'].params=dump(p)
    table_chart('countries_table','Показатели по странам покупателей','dash_country',['country'],
                [('SUM(purchases)','Покупки'),('SUM(buyers)','Покупатели'),('SUM(purchase_amount)','Сумма покупок'),
                 ('SUM(purchase_amount)/NULLIF(SUM(purchases),0)','Средний чек')],limit=300,
                 order=('SUM(purchase_amount)','Сумма покупок'))

    db.session.flush()

    # Validate all chart SQL and store a normal Superset query_context.
    for key,chart in charts.items():
        p=json.loads(chart.params)
        ds=next(t for t in datasets.values() if t.id==chart.datasource_id)
        filters=[{'col':'period','op':'IN','val':['Весь период']}] if chart.id in period_charts else []
        viz=p['viz_type']
        groups=[]
        x=p.get('x_axis')
        temporal=x and next((c.is_dttm for c in ds.columns if c.column_name==x),False)
        if viz in ['pie','table','world_map']:
            groups=p.get('groupby',[])
            if viz=='world_map':groups=[p['entity']]
        elif viz=='heatmap_v2':groups=[x,p['groupby']]
        elif x:
            groups=[dict(timeGrain=p['time_grain_sqla'],columnType='BASE_AXIS',sqlExpression=x,
                         label=x,expressionType='SQL',isColumnReference=True)]
            groups+=p.get('groupby',[])
        qs=[]
        metric_groups=[p.get('metrics') or [p.get('metric')]]
        if viz=='world_map': metric_groups=[[p['metric'],p['secondary_metric']]]
        if viz=='mixed_timeseries':metric_groups.append(p['metrics_b'])
        for mets in metric_groups:
            q=dict(filters=filters,extras={'time_grain_sqla':p.get('time_grain_sqla','P1D'),'having':'','where':''},
                   columns=groups,metrics=mets,row_limit=p.get('row_limit',1000),
                   orderby=[(p.get('timeseries_limit_metric') or mets[0],not p.get('order_desc',True))],
                   annotation_layers=[],series_columns=p.get('groupby',[]) if isinstance(p.get('groupby'),list) else [],
                   series_limit=0,post_processing=[])
            if viz in ['mixed_timeseries','echarts_timeseries_bar','echarts_timeseries_line']:
                q['post_processing']=[{'operation':'pivot','options':{'index':[x],
                    'columns':p.get('groupby',[]),'aggregates':{m['label']:{'operator':'mean'} for m in mets},
                    'drop_missing_columns':True}}, {'operation':'flatten'}]
            if viz=='pie':q['post_processing']=[{'operation':'contribution','options':{
                'columns':[mets[0]['label']],'rename_columns':[mets[0]['label']+'__contribution']}}]
            qs.append(q)
        qc=dict(datasource={'id':ds.id,'type':'table'},force=False,queries=qs,form_data=p,
                result_format='json',result_type='full')
        chart.query_context=dump(qc)
        start=time.monotonic()
        try:
            context=QueryContextFactory().create(**qc)
            result=ChartDataCommand(context).run()
            payload=result.get('queries',[])
            REPORT['queries'].append(dict(key=key,status='passed',seconds=round(time.monotonic()-start,3),
                                        rows=[q.get('rowcount') for q in payload]))
            print('CHECK',key,REPORT['queries'][-1],flush=True)
        except Exception as exc:
            REPORT['queries'].append(dict(key=key,status='failed',error=str(exc)))
            print('CHECK FAILED',key,str(exc),flush=True)

    failures=[q for q in REPORT['queries'] if q['status']=='failed']
    Path('/tmp/dashboard_build_report.json').write_text(dump(REPORT),encoding='utf-8')
    if failures:
        db.session.rollback()
        raise RuntimeError('Chart validation failed; dashboard changes rolled back: '+dump(failures))

    # Rebuild a compact, editable layout with main tabs and the requested inner tabs.
    layout={'DASHBOARD_VERSION_KEY':'v2',
            'ROOT_ID':{'id':'ROOT_ID','type':'ROOT','children':['GRID_ID']},
            'GRID_ID':{'id':'GRID_ID','type':'GRID','parents':['ROOT_ID'],'children':[]},
            'HEADER_ID':{'id':'HEADER_ID','type':'HEADER','meta':{'text':dashboard.dashboard_title}}}
    serial=[0]
    def node(typ,parent,meta=None,ident=None):
        serial[0]+=1
        ident=ident or f'{typ}-coursework-{serial[0]}'
        parents=layout[parent].get('parents',[])+[parent]
        layout[ident]=dict(id=ident,type=typ,parents=parents,children=[],meta=meta or {})
        layout[parent]['children'].append(ident)
        return ident
    def tab(parent,title,ident=None):return node('TAB',parent,{'text':title,'defaultText':'Tab title','placeholder':'Tab title'},ident)
    def row(parent):return node('ROW',parent,{'background':'BACKGROUND_TRANSPARENT'})
    def chart_node(parent,key,width=6,height=43):
        c=charts[key]
        return node('CHART',parent,dict(chartId=c.id,width=width,height=height,sliceName=c.slice_name,uuid=str(c.uuid)),f'CHART-coursework-{c.id}')
    def line(parent,keys,widths=None,height=43):
        r=row(parent)
        for k,w in zip(keys,widths or [12//len(keys)]*len(keys)):chart_node(r,k,w,height)
    def note(parent,text,height=8):
        r=row(parent)
        node('MARKDOWN',r,{'code':text,'width':12,'height':height})
    main=node('TABS','GRID_ID',ident='TABS-coursework-main')
    overview=tab(main,'Обзор покупок','TAB-coursework-overview')
    note(overview,'**Обзор покупок** · Выберите период в фильтре слева. По умолчанию показана вся история: **31.08.2021–30.08.2025**. Денежная единица в источнике не указана.',7)
    line(overview,['purchases','buyers','amount','aov'],height=15)
    inner=node('TABS',overview,ident='TABS-coursework-overview-sections')
    dyn=tab(inner,'Динамика покупок','TAB-coursework-dynamics')
    line(dyn,['annual'],[12],42)
    note(dyn,'**По годам:** столбцы — покупки и уникальные покупатели года, линия — сумма покупок. **2021 и 2025 — неполные годы.** Число покупателей разных лет не складывается в число уникальных покупателей за всю историю.',7)
    line(dyn,['quarter','weekday'],[7,5],45)
    note(dyn,'**По кварталам:** линия показывает изменение количества покупок к предыдущему кварталу. Для первого квартала периода и сравнений с неполным кварталом изменение не выводится. III квартал 2021 и III квартал 2025 неполные. **По дням недели:** количество покупок делится на число календарных дней этого типа; линия — средний чек. Равномерность показателей — свойство синтетических данных.',10)
    size=tab(inner,'Сумма и размер покупки','TAB-coursework-size')
    line(size,['amount_range','basket'],[6,6],46)
    note(size,'**Диапазоны суммы:** столбцы — количество покупок, линия — общая сумма. Диапазоны имеют разную ширину; это сравнение групп, а не плотность распределения. **Размер корзины:** количество единиц товара в одном заказе, включая несколько единиц одного товара. Линия — средний чек; связь показателей не означает причинность.',10)
    payments=tab(inner,'Способы оплаты','TAB-coursework-payments')
    line(payments,['payment','payment_aov'],[5,7],39)
    line(payments,['payment_table'],[12],29)
    note(payments,'Кольцевая показывает доли **по количеству покупок**. Средний чек = сумма покупок / количество покупок. Способы оплаты в учебном наборе распределены почти равномерно.',7)

    behavior=tab(main,'Поведение покупателей','TAB-coursework-behavior')
    note(behavior,'**Снимок на 31.08.2025 · вся история покупок.** Фильтр периода на эту вкладку не действует. Повторный покупатель совершил не менее двух покупок за всю историю; это не показатель удержания за месяц или год.',8)
    line(behavior,['b_buyers','b_repeat','b_frequency','b_recency'],height=15)
    line(behavior,['segment_pie','segment_amount'],[5,7],46)
    note(behavior,'RFM-сегменты описывают давность, частоту и сумму покупок. «Давний» означает давно покупавшего клиента, а не подтверждённый отток. Правила сегментации и пороги приведены во вкладке «О данных».',7)
    line(behavior,['frequency','rf'],[6,6],41)
    note(behavior,'**Матрица R–F:** X — оценка частоты (1–5), Y — оценка давности (1–5), число и цвет — покупатели. Большая R-оценка означает более недавнюю покупку. Нулевые сочетания могут отсутствовать.',7)
    line(behavior,['recency','segments_table'],[5,7],37)

    products_tab=tab(main,'Товары и категории','TAB-coursework-products')
    note(products_tab,'**Товарная структура покупок.** Все суммы рассчитаны как количество × цена единицы в строке заказа. Фильтр периода действует на все графики этой вкладки.',7)
    line(products_tab,['units','products','categories','basket_units'],height=15)
    line(products_tab,['category','category_share'],[7,5],42)
    line(products_tab,['category_dynamics'],[12],40)
    note(products_tab,'Суммы категорий складываются в общую сумму покупок. Крайние кварталы неполные. Шесть категорий учебного набора имеют близкие объёмы; графики показывают фактическое распределение.',7)
    line(products_tab,['top_products','brands'],[7,5],48)
    line(products_tab,['products_table'],[12],35)

    geography=tab(main,'География покупок','TAB-coursework-geography')
    note(geography,'**Страна покупателя и страна доставки — разные признаки.** Они не взаимозаменяемы. Фильтр периода действует на всю вкладку. География синтетического набора не описывает реальный рынок.',7)
    line(geography,['customer_countries','shipping_countries','geo_buyers','different_country'],height=15)
    line(geography,['map','country_rank'],[7,5],48)
    note(geography,'Карта показывает сумму покупок по стране покупателя; территории, отсутствующие в географическом справочнике карты, могут не отображаться. **Полный список и итоги сохранены в таблице ниже.**',7)
    line(geography,['shipping_rank','country_aov'],[6,6],45)
    line(geography,['countries_table'],[12],42)
    note(geography,'Доля отличающейся страны доставки = покупки, у которых shipping_country ≠ customer_country, / все покупки. Это сравнение полей учебного набора; оно не доказывает фактическую международную доставку.',8)

    about=tab(main,'О данных','TAB-coursework-about')
    note(about,"""### Источник и охват
Учебный синтетический набор электронной коммерции (Kaggle, Nael Aqel). Исходные таблицы: **2 000 000 покупателей, 8 000 000 заказов, 20 000 товаров, 20 000 000 строк заказов, 4 000 000 отзывов** — всего 34 020 000 записей.

Период покупок: **31.08.2021–30.08.2025**. Полные календарные годы — 2022–2024. Годы 2021 и 2025, а также крайние кварталы и месяцы представлены частично. «Весь период» — вся эта история.

### Какие заказы считаются покупками
Флаг **is_purchase**: у заказа есть товарные позиции, сумма положительна и совпадает с суммой позиций. Это аналитическое определение, а не подтверждение оплаты или завершения доставки. В анализ включены **7 344 075 покупок**. **655 925** заказов с нулевой суммой и без товарных позиций исключены из метрик покупок.

### Формулы
- Покупки — число подходящих заказов. Покупатели — уникальные customer_id в выбранном периоде.
- Сумма покупок — SUM(total_amount); валюта в исходнике не указана.
- Средний чек — сумма покупок / число покупок, а не среднее из групповых средних.
- Количество товаров — SUM(quantity), включая несколько единиц одного товара.
- Покупок на покупателя — число покупок / уникальные покупатели.
- Квартальное изменение — покупки текущего квартала / покупки предыдущего − 1. Рассчитывается только между двумя полными кварталами.
- Покупок в среднем за день недели — покупки выбранного дня недели / число соответствующих календарных дней в периоде данных.
- Повторные покупатели — не менее двух покупок за всю историю; доля считается среди всех покупателей.

### Ограничения
Покупатели не аддитивны по годам, товарам и способам оплаты. Себестоимости, скидок, возвратов и планов нет: прибыль, рентабельность, выполнение плана не рассчитываются. Равномерность некоторых графиков отражает синтетическую генерацию данных.

Обнаружены **3 196 732 заказа до даты регистрации покупателя** и **1 599 341 отзыв до регистрации**. Исходные даты сохранены, добавлены флаги качества. Покупки с нарушенной хронологией не удалены из общих сумм. Анализ конверсии от регистрации и удержания здесь не выполняется. Отзывы в метрики дашборда не включены; связь отзыва с предшествующей покупкой не подтверждена.
""",78)
    note(about,"""### RFM: снимок на 31.08.2025
**R** — число дней от последней покупки до даты снимка: ≤87 → 5; ≤197 → 4; ≤351 → 3; ≤603 → 2; больше → 1.

**F** — число покупок: ≤2 → 1; ≤3 → 2; ≤4 → 3; ≤5 → 4; больше → 5.

**M** — сумма покупок: ≤3561,69 → 1; ≤5864,52 → 2; ≤8259,67 → 3; ≤11488,52 → 4; больше → 5.

Пороги взяты из дискретных квантилей 20/40/60/80%. Совпадающие значения получают одинаковую оценку, поэтому группы не обязаны быть равными.

Правила применяются по порядку:
1. R ≥ 4, F ≥ 4, M ≥ 4 — «Недавние, высокая частота и сумма».
2. Остальные с R ≥ 4 — «Другие недавние покупатели».
3. R = 3 — «Средняя давность покупки».
4. Среди оставшихся F ≥ 4 или M ≥ 4 — «Давние, высокая частота или сумма».
5. Остальные — «Другие давние покупатели».

### Фильтры и обновление
Фильтр «Период покупок» выбирает всю историю или один календарный год и действует на обзор, товары и географию. Поведение покупателей и RFM — отдельный снимок за всю историю, фильтр на них не действует. Квартальное изменение рассчитано до применения фильтра года и сохраняет сравнение с предыдущим полным кварталом.

Графики читают заранее рассчитанные витрины **mart.dash_***. Новые строки исходных таблиц появятся в дашборде после обновления материализованных витрин. Для текущего статического учебного набора автоматическое обновление не требуется. Исходные таблицы не изменялись.
""",65)

    metadata=json.loads(dashboard.json_metadata or '{}')
    colors=metadata.get('label_colors',{})
    colors.update({'Покупки':'#515EB8','Количество покупок':'#515EB8','Покупатели':'#28C795',
        'Сумма покупок':'#C263B2','Средний чек':'#C263B2','Изменение к прошлому кварталу, %':'#C263B2',
        'Покупок в среднем за день':'#515EB8','Единиц товара':'#515EB8',
        'Credit Card':'#515EB8','PayPal':'#28C795','Cash':'#C263B2','Bank Transfer':'#A1A9D8',
        'Clothing':'#515EB8','Books':'#28C795','Electronics':'#C263B2','Beauty':'#A1A9D8','Toys':'#87DFC2','Home':'#DAA0CF'})
    segment_colors=['#515EB8','#28C795','#C263B2','#A1A9D8','#87DFC2']
    with database.get_sqla_engine() as engine:
        segnames=[r[0] for r in engine.connect().execute(text('SELECT customer_segment FROM mart.dash_segments ORDER BY purchase_amount DESC'))]
    colors.update(dict(zip(segnames,segment_colors)))
    scope_ids=sorted(set(period_charts))
    targets=[{'datasetId':t.id,'column':{'name':'period'}} for t in datasets.values() if any(c.column_name=='period' for c in t.columns)]
    native=dict(id='NATIVE_FILTER-coursework-period',name='Период покупок',filterType='filter_select',
                description='Весь период или календарный год. Не действует на снимок RFM.',
                targets=targets,defaultDataMask={'extraFormData':{'filters':[{'col':'period','op':'IN','val':['Весь период']}]},
                'filterState':{'label':'Весь период','value':['Весь период']},'ownState':{}},
                controlValues={'enableEmptyFilter':False,'defaultToFirstItem':False,'multiSelect':False,
                               'searchAllOptions':False,'inverseSelection':False},
                cascadeParentIds=[],scope={'rootPath':['ROOT_ID'],'excluded':[c.id for c in charts.values() if c.id not in scope_ids]},
                type='NATIVE_FILTER',chartsInScope=scope_ids,tabsInScope=[overview,products_tab,geography])
    metadata.update(native_filter_configuration=[native],chart_configuration={},
                    global_chart_configuration={'scope':{'rootPath':['ROOT_ID'],'excluded':[]},'chartsInScope':[]},
                    cross_filters_enabled=False,color_scheme='',label_colors=colors,
                    map_label_colors={},shared_label_colors=[],color_scheme_domain=[],
                    show_chart_timestamps=False,refresh_frequency=0,expanded_slices={},
                    chart_customization_config=[],default_filters='{}')
    dashboard.position_json=dump(layout)
    dashboard.json_metadata=dump(metadata)
    dashboard.slices=list(charts.values())
    dashboard.changed_by=admin
    dashboard.published=False
    dashboard.css="""
.superset-legacy-chart-big-number .header-line { color: #28C795 !important; }
.dashboard-component-chart-holder { border-radius: 12px; }
.dashboard-markdown { color: #B7BDC8; line-height: 1.55; }
.dashboard-markdown strong { color: #DDE1EC; }
"""
    REPORT['dashboard_id']=dashboard.id
    REPORT['chart_count']=len(charts)
    REPORT['layout_node_count']=len(layout)
    REPORT['main_tabs']=['Обзор покупок','Поведение покупателей','Товары и категории','География покупок','О данных']
    db.session.commit()
    Path('/tmp/dashboard_build_report.json').write_text(json.dumps(REPORT,ensure_ascii=False,indent=2),encoding='utf-8')
    print('SAVED',REPORT['chart_count'],'charts; dashboard',dashboard.id,flush=True)
