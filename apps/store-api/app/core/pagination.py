from fastapi import Request

from app.core.schemas import PaginationLinks, PaginationMeta


def _page_url(request: Request, page: int, per_page: int) -> str:
    return str(
        request.url.include_query_params(
            page=page,
            per_page=per_page,
        )
    )


def build_pagination(
    request: Request,
    *,
    page: int,
    per_page: int,
    total: int,
) -> tuple[PaginationMeta, PaginationLinks]:
    total_pages = (total + per_page - 1) // per_page if total else 0
    meta = PaginationMeta(
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
    )
    links = PaginationLinks(
        self=_page_url(request, page, per_page),
        first=_page_url(request, 1, per_page),
        last=_page_url(request, max(total_pages, 1), per_page),
        prev=_page_url(request, page - 1, per_page) if page > 1 else None,
        next=(_page_url(request, page + 1, per_page) if page < total_pages else None),
    )
    return meta, links
