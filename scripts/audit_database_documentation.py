"""Read-only schema inspection. Never runs migrations, DDL, seeding or document writes."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect, CheckConstraint, UniqueConstraint
from app.database import engine
from app.models import Base
from app.nosql import mongo_db
from scripts.generate_database_docs import capture_mongo


def normalized(value):
    return re.sub(r'[\s`()]+','',str(value).lower().replace('octet_length','length'))


def main():
    inspector=inspect(engine); tables={}; differences=[]
    for name,table in sorted(Base.metadata.tables.items()):
        if name not in inspector.get_table_names():
            differences.append({'table':name,'missing_table':True});continue
        columns=inspector.get_columns(name); indexes=inspector.get_indexes(name)
        checks=inspector.get_check_constraints(name); fks=inspector.get_foreign_keys(name)
        uniques=inspector.get_unique_constraints(name)
        tables[name]={'columns':[{k:str(v) if k=='type' else v for k,v in c.items()} for c in columns],
                      'primary_key':inspector.get_pk_constraint(name),'indexes':indexes,
                      'checks':checks,'foreign_keys':fks,'unique_constraints':uniques}
        missing=set(table.columns.keys())-{c['name'] for c in columns}
        actual_fk={(tuple(f['constrained_columns']),f['referred_table'],tuple(f['referred_columns'])) for f in fks}
        expected_fk={((f.parent.name,),f.column.table.name,(f.column.name,)) for f in table.foreign_keys}
        actual_unique={tuple(u['column_names']) for u in uniques}
        expected_unique={tuple(u.columns.keys()) for u in table.constraints if isinstance(u,UniqueConstraint)}
        actual_checks={c['name']:normalized(c['sqltext']) for c in checks}
        different_checks=[c.name for c in table.constraints if isinstance(c,CheckConstraint)
                          and actual_checks.get(c.name)!=normalized(c.sqltext)]
        actual_indexes={tuple(i['column_names']) for i in indexes}
        missing_indexes=[i.name for i in table.indexes if tuple(i.columns.keys()) not in actual_indexes]
        nullability=[c['name'] for c in columns if c['name'] in table.c and c['nullable']!=table.c[c['name']].nullable]
        pk_mismatch=inspector.get_pk_constraint(name)['constrained_columns']!=list(table.primary_key.columns.keys())
        if missing or expected_fk-actual_fk or expected_unique-actual_unique or different_checks or missing_indexes or nullability or pk_mismatch:
            differences.append({'table':name,'missing_columns':sorted(missing),
                'missing_foreign_keys':sorted(expected_fk-actual_fk),'missing_unique_constraints':sorted(expected_unique-actual_unique),
                'missing_or_different_checks':sorted(different_checks),'missing_declared_indexes':missing_indexes,
                'different_nullability':nullability,'primary_key_mismatch':pk_mismatch})
    db=mongo_db();mongo={}
    for name,expected in capture_mongo().items():
        if name not in db.list_collection_names():mongo[name]={'missing_collection':True};continue
        actual_schema=db[name].options().get('validator',{}).get('$jsonSchema',{})
        actual_indexes=list(db[name].list_indexes())
        missing_indexes=[i for i in expected['indexes'] if not any(list(a['key'].items())==[tuple(k) for k in i['keys']]
                            and bool(a.get('unique',False))==bool(i.get('unique',False)) for a in actual_indexes)]
        expected_props=expected['schema'].get('properties',{})
        actual_props=actual_schema.get('properties',{})
        mongo[name]={'validator_matches':actual_schema==expected['schema'],
            'missing_or_different_properties':[k for k,v in expected_props.items() if actual_props.get(k)!=v],
            'missing_indexes':missing_indexes,'observed_indexes':actual_indexes,
            'validation_options':{k:db[name].options().get(k,'default') for k in ['validationLevel','validationAction']}}
    result={'checked_at':datetime.now(timezone.utc).isoformat(),'mode':'read-only metadata inspection',
            'tables':tables,'sql_differences':differences,'views':inspector.get_view_names(),'mongo':mongo,
            'limits':'Compares columns, nullability, PK, FK targets, declared unique/index keys and normalized checks. '
                     'Actual types/defaults are recorded for inspection, not automatically declared equivalent. '
                     'Engine-generated FK index names may differ across installations.'}
    path=Path(__file__).resolve().parents[1]/'database/documentation/live_schema_audit.json'
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2,default=str)+'\n',encoding='utf-8')
    lines=['# Observed relational indexes', '',
           'Read-only inspection on '+result['checked_at']+'. Model declarations are in the relational data dictionary. '
           'This table includes InnoDB-created FK indexes, whose names can vary across installations. '
           'It describes the inspected installation, not the expected result of applying pending migrations.', '',
           '| Table | Primary key | Observed non-primary indexes |','|---|---|---|']
    for name,table in tables.items():
        details=['`'+i['name']+'` ('+', '.join(i['column_names'])+')'+(' UNIQUE' if i.get('unique') else '') for i in table['indexes']]
        lines.append('| '+name+' | '+', '.join(table['primary_key']['constrained_columns'])+' | '+'; '.join(details)+' |')
    lines+=['', 'This is the inspected installation. See live_schema_audit.json for column, '
            'constraint and MongoDB validator differences; the audit does not apply migrations.']
    (path.parents[2]/'docs/RELATIONAL_INDEXES.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'sql_differences':differences,'mongo':{n:{k:v for k,v in r.items() if k!='observed_indexes'} for n,r in mongo.items()}},indent=2))


if __name__=='__main__':main()
