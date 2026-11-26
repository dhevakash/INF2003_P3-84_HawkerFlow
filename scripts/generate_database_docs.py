"""Generate documentation from models/validators; no DB connections or writes.

Run with the app's Python dependencies. --check compares checked-in artifacts.
"""
import argparse
import inspect
import json
import re
import sys
import tempfile
from hashlib import sha256
from html import escape
from pathlib import Path
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable, CreateIndex

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.models import Base
from app import nosql, analytics
from app.services.forecast import USAGE_SQL
from app.services.external_sentiment import yelp_pipeline
from app.services.feedback_insights import external_pipeline, operational_theme_pipeline

ROOT = Path(__file__).resolve().parents[1]
DIALECT = mysql.dialect()
PURPOSE = {
    'branches': 'Fictional operational branches, with reference addresses sourced from NEA.',
    'customers': 'Customer identity and authoritative current points balance; separate from login accounts.',
    'users': 'Login identities, roles and revocable sessions; optional unique customer association.',
    'menu_items': 'Current menu prices and availability. Historical sale prices remain in order_lines.',
    'ingredients': 'Ingredient master records and quantity unit.',
    'recipe_components': 'Menu-to-ingredient association with required quantity per sold unit.',
    'branch_stock': 'Current ingredient balance and reorder threshold for each branch.',
    'orders': 'Completed cash-sale headers with request identity and historical totals.',
    'order_lines': 'Distinct menu items within an order, quantity and historical unit-price snapshot.',
    'stock_receipts': 'Positive deliveries; nullable retry metadata preserves compatibility with legacy receipts.',
    'stock_adjustments': 'Admin inventory corrections with previous/new balances, actor and reason.',
    'stock_movements': 'Signed inventory ledger linked to exactly one sale, receipt or adjustment.',
    'loyalty_transactions': 'Order-linked earn/redeem ledger; at most one entry of each kind per order.',
    'loyalty_adjustments': 'Account-wide Admin points corrections, separate from order-linked points entries.',
}
COMMON = {
    'id': 'Surrogate row identifier; MariaDB AUTO_INCREMENT primary key.',
    'name': 'Human-readable name.', 'email': 'Identity email; unique within this table.',
    'address': 'Stored branch address; copied from the reference dataset by seeding.',
    'source_label': 'Provenance label for the fictional branch.',
    'birthday': 'Optional customer date of birth.',
    'points': 'Current points balance.', 'active': 'Availability/activation flag.',
    'password_hash': 'Salted PBKDF2 password verifier; never plaintext and never included in report data.',
    'role': 'Application role: admin, staff or customer.',
    'session_version': 'Token revocation counter, checked against signed session claims.',
    'price': 'Current price in SGD.', 'unit': 'Quantity unit; seed uses grams.',
    'quantity': 'Stored quantity; interpretation depends on this table.',
    'reorder_level': 'Nonnegative reorder warning threshold in ingredient units.',
    'request_key': 'Unique client retry identity (nullable for legacy receipts).',
    'request_hash': 'Digest of request content, checked to reject mismatched retries.',
    'subtotal': 'Historical gross sale amount before points discount, SGD.',
    'discount': 'Historical points redemption discount, SGD.',
    'total': 'Historical net sale amount, SGD; subtotal minus discount.',
    'unit_price': 'Historical paid unit-price snapshot, SGD, unaffected by later menu edits.',
    'note': 'Delivery annotation.', 'reference': 'Delivery reference supplied by the operator.',
    'balance_after': 'Saved resulting balance for delivery retry responses; nullable for old receipts.',
    'created_at': 'Event timestamp, stored as naive UTC in SQL; API emits UTC.',
    'previous_quantity': 'Balance immediately before the correction.',
    'reason': 'Operator explanation retained in the audit record.',
    'delta': 'Signed change recorded by this ledger entry.',
    'kind': 'Order points operation: earn or redeem.',
    'action': 'Admin points correction operation: edit or remove.',
    'previous_points': 'Customer points immediately before the correction.',
}
OVERRIDES = {
    ('customers','active'): 'Operational customer availability, separate from users.active.',
    ('users','active'): 'Login enabled flag; disabling revokes access via session_version.',
    ('recipe_components','quantity'): 'Ingredient quantity required per one menu-item unit.',
    ('branch_stock','quantity'): 'Current stock balance in ingredient units.',
    ('order_lines','quantity'): 'Positive integer count of the menu item sold.',
    ('stock_receipts','quantity'): 'Positive quantity delivered in ingredient units.',
    ('stock_adjustments','quantity'): 'New absolute stock balance after correction.',
    ('loyalty_adjustments','points'): 'New absolute customer points balance.',
    ('stock_movements','delta'): 'Signed ingredient change: negative sale, positive receipt, either sign correction.',
}


def describe(table, column):
    if (table.name, column.name) in OVERRIDES:
        return OVERRIDES[table.name, column.name]
    if column.foreign_keys:
        target = next(iter(column.foreign_keys)).target_fullname
        return f'Reference to {target}.' + (' Optional.' if column.nullable else ' Required.')
    return COMMON[column.name]


def capture_mongo():
    """Run index declarations ONLY against an in-memory recording adapter."""
    captured = {}
    class Collection:
        def __init__(self, name): self.name = name
        def create_index(self, keys, **kwargs):
            keys = [(keys, 1)] if isinstance(keys, str) else keys
            captured[self.name]['indexes'].append({'keys': keys, **kwargs})
    class Recorder:
        def list_collection_names(self): return []
        def create_collection(self, name, **kwargs):
            captured[name] = {'schema': kwargs['validator']['$jsonSchema'], 'indexes': [],
                              'validationLevel': kwargs.get('validationLevel', 'strict'),
                              'validationAction': kwargs.get('validationAction', 'error')}
        def __getattr__(self, name): return Collection(name)
    original = nosql.mongo_db
    try:
        nosql.mongo_db = lambda: Recorder()
        nosql.initialize_mongo()
    finally:
        nosql.mongo_db = original
    return captured


def inventory():
    tables = {}
    for t in Base.metadata.sorted_tables:
        unique = sorted([{'name': c.name, 'columns': list(c.columns.keys())}
                         for c in t.constraints if isinstance(c, UniqueConstraint)], key=lambda x: str(x['columns']))
        tables[t.name] = {'description': PURPOSE[t.name], 'primary_key': list(t.primary_key.columns.keys()),
                         'unique': unique,
                         'checks': sorted([{'name': c.name, 'sql': str(c.sqltext)} for c in t.constraints
                                           if isinstance(c, CheckConstraint)], key=lambda x:x['name']),
                         'indexes': [{'name': i.name, 'columns': list(i.columns.keys()), 'unique': i.unique}
                                     for i in sorted(t.indexes,key=lambda i:i.name)], 'columns': []}
        for c in t.columns:
            default = None
            if c.default is not None:
                default = c.default.arg.__name__+'()' if c.default.is_callable else repr(c.default.arg)
            tables[t.name]['columns'].append({'name': c.name, 'type': str(c.type.compile(dialect=DIALECT)),
                'nullable': c.nullable, 'primary_key': c.primary_key,
                'foreign_keys': [{'target': f.target_fullname, 'ondelete': f.ondelete, 'onupdate': f.onupdate}
                                 for f in sorted(c.foreign_keys,key=lambda f:f.target_fullname)],
                'application_default': default, 'server_default': str(c.server_default.arg) if c.server_default else None,
                'description': describe(t,c)})
    return {'tables': tables, 'mongo': capture_mongo()}


def graph(title, rank='LR'):
    return ['digraph G {', f'graph [rankdir={rank}, bgcolor="white", pad="0.35", nodesep="0.45", ranksep="1.2", '
            f'fontname="Arial", fontsize=22, labelloc=t, label={json.dumps(title)}, splines=polyline];',
            'node [shape=plain, fontname="Arial", fontsize=12];',
            'edge [fontname="Arial", fontsize=10, color="#75869a", arrowsize=0.7];']


def box(name, title, lines, color='#173b57'):
    rows = ''.join(f'<TR><TD ALIGN="LEFT" PORT="{escape(port)}">{escape(line)}</TD></TR>' for port,line in lines)
    return f'{name} [label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="7" COLOR="#d4dfe7">' \
           f'<TR><TD BGCOLOR="{color}"><FONT COLOR="white"><B>{escape(title)}</B></FONT></TD></TR>{rows}</TABLE>>];'


def relation_rows(data):
    result = []
    for name,t in data['tables'].items():
        for c in t['columns']:
            for fk in c['foreign_keys']:
                parent,pk = fk['target'].split('.')
                unique = any(u['columns']==[c['name']] for u in t['unique'])
                result.append((name,c['name'],parent,pk,'0..1' if unique else '0..N','0..1' if c['nullable'] else '1'))
    return result


def generate(out):
    data=inventory(); outputs=[]
    def write(name, text):
        target=out/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(text.rstrip()+'\n',encoding='utf-8');outputs.append(name)
    write('database/documentation/schema_inventory.json',json.dumps(data,indent=2))
    dictionary=['# Relational data dictionary', '',
        'Generated from `app/models.py`; all 14 InnoDB tables, 88 columns and 25 SQL foreign keys. '
        'This is the declared implementation, not a claim that every installation is migrated.', '',
        'SQL types use the MariaDB/MySQL dialect. `BOOL` is the DDL spelling; MariaDB stores it as TINYINT(1). '
        'ORM defaults execute in Python and are NOT database DEFAULT clauses. Nullable UNIQUE columns allow multiple NULLs. '
        'No FK declares ON DELETE CASCADE or ON UPDATE CASCADE; referenced rows are protected by default. '
        'PK/UNIQUE constraints create indexes. InnoDB may add supporting FK indexes; actual observed indexes and drift '
        'are documented separately in `database/documentation/live_schema_audit.json`.', '']
    for name,t in data['tables'].items():
        dictionary += [f'## {name}', '',t['description'],'',
            '| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |',
            '|---|---|---|---|---|---|---|']
        for c in t['columns']:
            keys=(['PK'] if c['primary_key'] else [])+['FK → '+f['target'] for f in c['foreign_keys']]
            keys += ['UNIQUE' if len(u['columns'])==1 else 'UNIQUE('+','.join(u['columns'])+')'
                     for u in t['unique'] if c['name'] in u['columns']]
            dictionary.append('| '+' | '.join([c['name'],c['type'],'yes' if c['nullable'] else 'no',
                '; '.join(keys) or '—',c['application_default'] or '—',c['server_default'] or '—',c['description']])+' |')
        dictionary += ['', '**Constraints and indexes**', '', '- PRIMARY KEY ('+', '.join(t['primary_key'])+').']
        dictionary += ['- '+(u['name'] or '(unnamed)')+': UNIQUE ('+', '.join(u['columns'])+').' for u in t['unique']]
        dictionary += ['- '+c['name']+': `'+c['sql']+'`.' for c in t['checks']]
        dictionary += ['- '+i['name']+': '+('UNIQUE ' if i['unique'] else '')+'INDEX ('+', '.join(i['columns'])+').' for i in t['indexes']]
        dictionary += ['', '**Foreign-key cardinalities**', '']
        matches=[r for r in relation_rows(data) if r[0]==name]
        dictionary += [f'- `{child}.{col}` → `{parent}.{pk}`: {parents} parent per child; {children} children per parent.'
                       for child,col,parent,pk,children,parents in matches] or ['- None.']
        dictionary.append('')
    write('docs/RELATIONAL_DATA_DICTIONARY.md','\n'.join(dictionary))
    mmd=['%% Generated from SQLAlchemy metadata. Cardinalities reflect SQL, not stronger service rules.',
         'erDiagram','    direction LR']
    for child,col,parent,pk,children,parents in relation_rows(data):
        p='o|' if parents=='0..1' else '||'; c='o|' if children=='0..1' else 'o{'
        identifying=col in data['tables'][child]['primary_key']
        mmd.append(f'    {parent.upper()} {p}{"--" if identifying else ".."}{c} {child.upper()} : {col}')
    for name,t in data['tables'].items():
        mmd.append(f'    {name.upper()} {{')
        for c in t['columns']:
            flags=(['PK'] if c['primary_key'] else [])+(['FK'] if c['foreign_keys'] else [])
            if any(c['name'] in u['columns'] for u in t['unique']):flags.append('UK')
            typ=c['type'].split('(')[0]
            mmd.append(f'        {typ} {c["name"]} '+','.join(flags)+f' "{c["type"]}; {"nullable" if c["nullable"] else "required"}"')
        mmd.append('    }')
    write('database/er_diagram.mmd','\n'.join(mmd))
    for stem,subset in [('relational-erd',set(data['tables'])),
        ('relational-stock',{'branches','ingredients','branch_stock','stock_receipts','stock_adjustments','stock_movements','orders','users'}),
        ('relational-sales-points',{'customers','users','orders','order_lines','menu_items','loyalty_transactions','loyalty_adjustments'})]:
        dot=graph('HawkerFlow | '+stem.replace('-',' ').title())
        for name,t in data['tables'].items():
            if name not in subset:continue
            lines=[]
            for c in t['columns']:
                flags=(['PK'] if c['primary_key'] else [])+(['FK'] if c['foreign_keys'] else [])
                if any(c['name'] in u['columns'] for u in t['unique']):flags.append('UQ')
                lines.append((c['name'],f'{c["name"]} : {c["type"]}'+(' ['+','.join(flags)+']' if flags else '')+(' ?' if c['nullable'] else '')))
            dot.append(box(name,name,lines))
        for child,col,parent,pk,children,parents in relation_rows(data):
            if child in subset and parent in subset:
                dot.append(f'{child}:{col} -> {parent}:{pk} [taillabel="{children}", headlabel="{parents}", labeldistance=2.2];')
        dot.append(box('legend','Read this diagram',[
            ('a','Arrow: child FK -> parent PK; endpoint labels show SQL cardinality.'),
            ('b','PK primary key | FK foreign key | UQ unique constraint member | ? nullable'),
            ('c','Composite PK/UQ membership and exact checks: see data dictionary.'),
            ('d','SQL permits an order with zero lines; checkout requires a non-empty cart.'),
            ('e','Movement origin: exactly one of order_id, receipt_id, adjustment_id.')], '#5c6774'))
        dot.append('}');write('docs/diagrams/'+stem+'.dot','\n'.join(dot))
    mongo_doc=['# MongoDB document dictionary','',
        'Generated from `app/nosql.py`. Required means present in that containing object. '
        'Optional does not mean null is permitted. Nested fields become required only when their parent object exists. '
        'MongoDB adds `_id`; the application normally uses ObjectId, but validators do not constrain its BSON type. '
        'Top-level additional properties are allowed. Only category_ratings rejects unknown properties. '
        'Foreign-looking IDs are integer values, not database-enforced SQL references.','']
    for name,info in data['mongo'].items():
        dot=graph('HawkerFlow | MongoDB '+name, 'LR'); nodes=[]; links=[]
        mongo_doc += ['## '+name,'','| Field path | Required in parent? | Validation |','|---|---|---|']
        def walk(schema,path,node):
            lines=[]
            if not path:lines.append(('_id','_id : server-generated identity (usually ObjectId)'))
            for field,spec in schema.get('properties',{}).items():
                full=path+'.'+field if path else field
                required=field in schema.get('required',[])
                simple={k:v for k,v in spec.items() if k not in {'properties','items','required'}}
                if 'items' in spec and spec['items'].get('bsonType')!='object':simple['items']=spec['items']
                detail=json.dumps(simple,ensure_ascii=False)
                mongo_doc.append(f'| `{full}` | {"yes" if required else "no"} | `{detail}` |')
                typ=spec.get('bsonType','enum')
                if isinstance(typ,list):typ='/'.join(typ)
                display=field+' : '+typ+(' [required]' if required else ' [optional]')
                if 'enum' in spec:display+=' {'+', '.join(map(str,spec['enum']))+'}'
                if 'maxItems' in spec:display+=f' (0..{spec["maxItems"]})'
                lines.append((field,display))
                nested=spec if 'properties' in spec else spec.get('items',{})
                if 'properties' in nested:
                    nested_node=node+'_'+field; walk(nested,full+('[]' if spec.get('bsonType')=='array' else ''),nested_node)
                    links.append(f'{node}:{field} -> {nested_node} [label="embedded; {"0..20" if field=="replies" else "0..1"}"];')
            nodes.append(box(node,path or name,lines,'#14665e'))
        walk(info['schema'],'',name)
        dot+=list(reversed(nodes))+links
        indexlines=[('_id','_id unique index (MongoDB default)')]
        for n,i in enumerate(info['indexes']):
            text=('UNIQUE ' if i.get('unique') else '')+', '.join(f'{k} {v:+d}' for k,v in i['keys'])
            indexlines.append((f'i{n}',text))
        indexlines += [('note','Required markers apply within each object; full constraints: document dictionary.'),
                       ('fk','Shared SQL identifiers are application-validated; no cross-database FKs.')]
        if name=='external_examples':indexlines.append(('truth','sentiment = ground truth; prediction = derived VADER result. No purchase links.'))
        dot.append(box('indexes','Indexes and interpretation',indexlines,'#5c6774'));dot.append('}')
        write('docs/diagrams/mongo-'+name+'.dot','\n'.join(dot))
        mongo_doc += ['','Indexes:','', '- `_id`: unique (MongoDB default).']
        mongo_doc += ['- `'+json.dumps(i)+'`' for i in info['indexes']]
        mongo_doc += ['', 'Validation: `'+info['validationLevel']+'` / `'+info['validationAction']+'`.','']
        write('database/nosql/'+name+'.schema.json',json.dumps({'$jsonSchema':info['schema']},indent=2))
    write('docs/MONGODB_DOCUMENT_DICTIONARY.md','\n'.join(mongo_doc))
    schema=('-- Generated from app/models.py. Do not hand-edit; regenerate instead.\n\n'+
        '\n\n'.join(str(CreateTable(t).compile(dialect=DIALECT))+';' for t in Base.metadata.sorted_tables)+'\n\n'+
        '\n'.join(str(CreateIndex(i).compile(dialect=DIALECT))+';' for t in Base.metadata.sorted_tables for i in sorted(t.indexes,key=lambda i:i.name)))
    write('database/sql/schema.generated.sql','\n'.join(line.rstrip() for line in schema.splitlines()))
    queries=['-- Generated from app/analytics.py and app/services/forecast.py; bind parameters, never interpolate values.']
    queries += ['CREATE VIEW '+name+' AS '+sql+';' for name,sql in analytics.VIEWS.items()]
    queries += ['-- Unfiltered branch ranking\n'+analytics.RANKED_SALES+';',
                '-- Unfiltered nested customer spending\n'+analytics.ABOVE_AVERAGE_CUSTOMERS+';']
    class Session:
        def execute(self,sql,params):
            queries.append('-- Filtered report; :branch, :start, :end are bound parameters\n'+str(sql)+';')
            return self
        def mappings(self):return []
    analytics.sales_report(Session(),branch_id=1)
    queries.append('-- Ingredient consumption forecast; :start, :end, :branch_id\n'+USAGE_SQL+';')
    write('database/sql/queries.sql','\n\n'.join(queries))
    pipelines={'complaint_tags':nosql.complaint_pipeline(), 'monthly_ratings':nosql.monthly_pipeline(),
               'feedback_report':nosql.feedback_pipeline({}), 'yelp_evaluation':yelp_pipeline(),
               'yelp_dashboard':external_pipeline(), 'operational_themes':operational_theme_pipeline({})}
    write('database/nosql/aggregation-pipelines.json',json.dumps(pipelines,indent=2))
    write('database/documentation/generated-files.json',json.dumps(outputs,indent=2))
    return outputs,data


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as temp:
            files,data=generate(Path(temp))
            differences=[name for name in files if not (ROOT/name).exists() or (ROOT/name).read_text(encoding='utf-8')!=(Path(temp)/name).read_text(encoding='utf-8')]
            if differences:raise SystemExit('Documentation drift: '+', '.join(differences))
    else:files,data=generate(ROOT)
    columns=sum(len(t['columns']) for t in data['tables'].values())
    print(json.dumps({'mode':'check' if args.check else 'generate','tables':len(data['tables']),
                      'columns':columns,'foreign_keys':len(relation_rows(data)),'collections':len(data['mongo']),
                      'generated_files':len(files),'database_access':'none'}))


if __name__=='__main__':main()
