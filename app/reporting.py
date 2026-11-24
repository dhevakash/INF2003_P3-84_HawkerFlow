"""Shared, bounded pagination and Singapore calendar-date filters."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from fastapi import HTTPException, Query

SG = timezone(timedelta(hours=8))


def date_bounds(start_date: date | None, end_date: date | None, *, aware=False):
    if (start_date and start_date.year < 1001) or (end_date and (end_date.year < 1001 or end_date == date.max)):
        raise HTTPException(422, 'Use calendar years from 1001 through 9998 for date filters.')
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, 'Start date must be on or before end date.')
    start = datetime.combine(start_date, time.min, SG).astimezone(timezone.utc) if start_date else None
    end = datetime.combine(end_date + timedelta(days=1), time.min, SG).astimezone(timezone.utc) if end_date else None
    return (start, end) if aware else tuple(value.replace(tzinfo=None) if value else None for value in (start, end))


def sql_filters(query, model, branch_id, start, end):
    if branch_id is not None:
        query = query.where(model.branch_id == branch_id)
    if start is not None:
        query = query.where(model.created_at >= start)
    if end is not None:
        query = query.where(model.created_at < end)
    return query


def mongo_filters(branch_id=None, start=None, end=None):
    query = {} if branch_id is None else {'branch_id': branch_id}
    if start or end:
        query['created_at'] = {**({'$gte': start} if start else {}), **({'$lt': end} if end else {})}
    return query


def page_result(items, total, offset, limit, paged):
    return {'items': items, 'total': total, 'offset': offset, 'limit': limit} if paged else items


def record_filters(branch_id: int | None = Query(default=None, gt=0), start_date: date | None = None,
                   end_date: date | None = None, offset: int = Query(default=0, ge=0),
                   limit: int = Query(default=100, ge=1, le=100), paged: bool = False,
                   sentiment: Literal['positive', 'neutral', 'negative', 'unanalysed'] | None = None):
    start, end = date_bounds(start_date, end_date)
    return dict(branch_id=branch_id, start=start, end=end, offset=offset, limit=limit, paged=paged, sentiment=sentiment)
