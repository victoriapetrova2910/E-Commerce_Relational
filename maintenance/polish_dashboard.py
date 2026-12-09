import json
from pathlib import Path
from superset.app import create_app

app = create_app()
with app.app_context():
    from superset import db
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.connectors.sqla.models import SqlaTable
    report = json.loads(Path('/tmp/dashboard_build_report.json').read_text())
    for spec in report['charts']:
        chart = db.session.get(Slice, spec['id'])
        p = json.loads(chart.params)
        if spec['type'] == 'big_number_total':
            p['header_font_size'] = .65
            p['subtitle_font_size'] = .15
        if spec['type'] == 'heatmap_v2':
            p['legendType'] = 'continuous'
            p['legend_type'] = 'continuous'
            p['left_margin'] = 35
            p['bottom_margin'] = 35
        if spec['key'] == 'weekday':
            p['show_value'] = False
        if spec['type'] == 'mixed_timeseries':
            p['truncateXAxis'] = False
        chart.params = json.dumps(p, ensure_ascii=False)
        q = json.loads(chart.query_context)
        q['form_data'] = p
        chart.query_context = json.dumps(q, ensure_ascii=False)
    names = {'customer_segment':'Сегмент покупателей','payment_method':'Способ оплаты',
             'country':'Страна покупателя','shipping_country':'Страна доставки',
             'product_name':'Товар','category':'Категория','brand':'Бренд'}
    for t in db.session.query(SqlaTable).filter(SqlaTable.table_name.like('dash_%')):
        for col in t.columns:
            if col.column_name in names:
                col.verbose_name = names[col.column_name]
    dashboard = db.session.get(Dashboard,1)
    layout = json.loads(dashboard.position_json)
    for item in layout.values():
        if not isinstance(item, dict):
            continue
        if item.get('type') == 'CHART' and item['meta'].get('height') == 15:
            item['meta']['height'] = 22
        if item.get('type') == 'MARKDOWN' and item['meta'].get('height',100) < 10:
            item['meta']['height'] = 10
    dashboard.position_json = json.dumps(layout, ensure_ascii=False)
    db.session.commit()
    print('Polished 41 charts; KPI size, heatmap legend, notes and column labels saved.')
