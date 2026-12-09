"""Evaluation-only candidate: preserve duplicate-ID semantics using a targeted upsert.
No application modifications. SQLite executed; PostgreSQL statement compilation only.
"""
from probe import *


def create_if_absent(session, model, fact_entry, parse_datetime):
    # The same field mapping as the inspected repository + writer, with the
    # primary-key conflict as the ONLY conflict that is ignored.
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    dialect = session.get_bind().dialect.name
    insert = {'sqlite': sqlite_insert, 'postgresql': pg_insert}.get(dialect)
    if insert is None:
        raise NotImplementedError(f'unsupported dialect: {dialect}')
    statement = fact_entry.get('statement', '')
    source_url = fact_entry.get('source_url', '')
    table = model.__table__
    values = dict(
        id=fact_entry.get('id') or f'{source_url}{statement}',
        statement=statement, source_url=source_url or '',
        source_title=fact_entry.get('source_title') or '',
        extracted_at=parse_datetime(fact_entry.get('extracted_at')) or datetime.now(UTC),
        entities=fact_entry.get('entities') or [], tags=fact_entry.get('tags') or [],
        confidence=fact_entry.get('confidence', 'medium'),
        extraction_method=fact_entry.get('extraction_method', 'spacy_nlp'),
        primary_category=fact_entry.get('primary_category') or '',
        primary_ssi_component=fact_entry.get('primary_ssi_component') or '',
    )
    stmt = insert(table).values(**values).on_conflict_do_nothing(index_elements=[table.c.id]).returning(table.c.id)
    return session.execute(stmt).scalar_one_or_none() is not None


def candidate_write(session, model, facts, parse_datetime):
    count = 0
    try:
        for f in facts:
            count += create_if_absent(session, model, f, parse_datetime)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return count


def main():
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.dialects.postgresql import dialect as pg_dialect, insert as pg_insert
    Base = declarative_base()
    ns = dict(Base=Base, Column=Column, String=String, Text=Text, TIMESTAMP=TIMESTAMP,
              JSONType=JSON, func=func)
    run_source('db_model', ns)
    M = ns['ExtractedFact']
    parse_ns = dict(datetime=datetime, Any=Any, Dict=Dict, Session=Session, logger=logging.getLogger('db'))
    run_source('db', parse_ns)
    parse = parse_ns['_parse_datetime']
    observed = []
    def fact(x): return {'id': x, 'statement': x}
    def run(name, seed, facts, expected, expect_error=False):
        engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        with Session(engine) as s:
            candidate_write(s, M, [fact(x) for x in seed], parse)
            try:
                count = candidate_write(s, M, facts, parse)
                error = None
            except IntegrityError:
                count = None
                error = 'IntegrityError'
            actual = sorted(s.scalars(select(M.id)).all())
            assert (error is not None) == expect_error, name
            assert (count, actual) == expected, (name, count, actual, expected)
            observed.append(dict(case=name, reported_new=count, durable_ids=actual, error=error))
        engine.dispose()
    run('unique',[],[fact('A'),fact('B')],(2,['A','B']))
    run('duplicate first',['D'],[fact('D'),fact('A')],(1,['A','D']))
    run('duplicate middle',['D'],[fact('A'),fact('D'),fact('B')],(2,['A','B','D']))
    run('within batch',[],[fact('A'),fact('A'),fact('B')],(2,['A','B']))
    run('duplicate last',['D'],[fact('A'),fact('B'),fact('D')],(2,['A','B','D']))
    run('all duplicate',['D'],[fact('D'),fact('D')],(0,['D']))
    run('empty',['D'],[],(0,['D']))
    run('nonduplicate integrity failure rolls back entire new batch',['D'],[fact('A'),{'id':'X','statement':None},fact('B')],(None,['D']),True)
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        data = {'id':'metadata', 'statement':'original', 'source_url':'https://example.invalid/source',
                'source_title':'source', 'tags':['tag'], 'entities':['entity'],
                'extracted_at':'2026-12-08T12:00:00Z', 'confidence':'high',
                'extraction_method':'fixture', 'primary_category':'test', 'primary_ssi_component':'test'}
        assert candidate_write(s,M,[data],parse)==1
        f=s.get(M,'metadata'); assert (f.statement,f.source_url,f.source_title,f.tags,f.entities,f.confidence,f.extraction_method,f.primary_category,f.primary_ssi_component)==('original','https://example.invalid/source','source',['tag'],['entity'],'high','fixture','test','test')
        assert f.extracted_at.isoformat()=='2026-12-08T12:00:00'
        observed.append(dict(case='metadata and ISO timestamp preserved',reported_new=1,durable_ids=['metadata'],error=None))
        assert candidate_write(s,M,[dict(data,statement='conflicting same identity')],parse)==0
        assert s.get(M,'metadata').statement=='original'
        observed.append(dict(case='existing ID first-wins (conflicting content retained as open policy)',reported_new=0,durable_ids=['metadata'],error=None))
    engine.dispose()
    # PostgreSQL dialect compilation is not database execution.
    t=M.__table__
    stmt=pg_insert(t).values(id='fixture',statement='fixture',source_url='',extracted_at=datetime(2026,12,8)).on_conflict_do_nothing(index_elements=[t.c.id]).returning(t.c.id)
    sql=str(stmt.compile(dialect=pg_dialect()))
    assert 'ON CONFLICT (id) DO NOTHING' in sql and 'RETURNING extracted_facts.id' in sql
    print(json.dumps(dict(sqlite_cases=len(observed),observations=observed,postgresql_compilation=sql,postgresql_execution=False,scope='evaluation-only candidate; no production patch'),indent=2,sort_keys=True))


if __name__=='__main__': main()
