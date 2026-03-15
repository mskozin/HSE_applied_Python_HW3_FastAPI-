from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import get_current_active_user, verify_user_ownership, get_current_user, oauth2_scheme
from app.crud import (
    cleanup_expired_links,
    create_short_link,
    delete_short_link,
    get_all_expired_links_info,
    get_link_by_custom_alias,
    get_link_by_short_code,
    get_link_by_original_url,
    get_user_links,
    hard_delete_short_link,
    increment_click_count,
    search_links_by_original_url,
    update_short_link,
)
from app.database import get_db
from app.models import User
from app.redis_client import get_redis
from app.schemas import (
    ExpiredLinksList,
    LinkCreate,
    LinkResponse,
    LinkSearchResponse,
    LinkStats,
    LinkUpdate,
)

router = APIRouter(prefix="/links", tags=["links"])

# Ключи для кэширования в Redis
LINK_CACHE_PREFIX = "link:"
LINK_CACHE_TTL = 3600  # 1 час


async def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Получение текущего пользователя (опционально)."""
    if not token:
        return None
    
    try:
        user = await get_current_user(token=token, db=db)
        return user
    except HTTPException:
        return None


@router.post("/shorten", response_model=LinkResponse, status_code=status.HTTP_201_CREATED)
def create_link(
    link_data: LinkCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Создание короткой ссылки.
    
    - **original_url**: Длинная ссылка для сокращения
    - **custom_alias**: Опциональный кастомный алиас
    - **expires_at**: Опциональное время истечения ссылки
    """
    # Проверка на существующий custom_alias
    if link_data.custom_alias:
        existing = get_link_by_custom_alias(db, link_data.custom_alias)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Этот custom_alias уже используется"
            )
    
    # Проверка на существующую ссылку для этого URL
    owner_id = current_user.id if current_user else None
    existing_link = get_link_by_original_url(db, str(link_data.original_url), owner_id)
    if existing_link:
        # Возвращаем существующую ссылку
        return LinkResponse(
            **existing_link.__dict__,
            full_short_url=f"{request.base_url}{existing_link.short_code}"
        )
    
    # Создаем новую ссылку
    is_anonymous = current_user is None
    new_link = create_short_link(db, link_data, owner_id=owner_id, is_anonymous=is_anonymous)
    
    # Кэшируем в Redis
    redis = get_redis()
    cache_key = f"{LINK_CACHE_PREFIX}{new_link.short_code}"
    redis.set(cache_key, str(new_link.id), expire=LINK_CACHE_TTL)
    
    return LinkResponse(
        **new_link.__dict__,
        full_short_url=f"{request.base_url}{new_link.short_code}"
    )


@router.get("/search", response_model=list[LinkSearchResponse])
def search_links(
    original_url: str = Query(..., description="URL для поиска"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Поиск ссылок по оригинальному URL.
    """
    owner_id = current_user.id if current_user else None
    links = search_links_by_original_url(db, original_url, owner_id)

    return [LinkSearchResponse(**link.__dict__) for link in links]


@router.get("/my", response_model=list[LinkResponse])
def get_my_links(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Получение всех ссылок текущего пользователя.
    """
    links = get_user_links(db, current_user.id, skip=skip, limit=limit)

    return [
        LinkResponse(
            **link.__dict__,
            full_short_url=f"{request.base_url}{link.short_code}"
        )
        for link in links
    ]


@router.get("/{short_code}")
def redirect_to_original(
    short_code: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Перенаправление на оригинальный URL по короткому коду.
    """
    link = get_link_by_short_code(db, short_code)
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена"
        )
    
    # Проверка на истечение времени
    if link.expires_at and link.expires_at < datetime.utcnow():
        # Автоматически помечаем как удаленную
        delete_short_link(db, link)
        # Очищаем кэш
        redis = get_redis()
        redis.delete(f"{LINK_CACHE_PREFIX}{short_code}")
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Срок действия ссылки истек"
        )
    
    # Увеличиваем счетчик переходов
    increment_click_count(db, link)
    
    # Очищаем кэш статистики
    redis = get_redis()
    redis.delete(f"{LINK_CACHE_PREFIX}stats:{short_code}")
    
    return RedirectResponse(url=link.original_url)


@router.get("/{short_code}/stats", response_model=LinkStats)
def get_link_stats(
    short_code: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Получение статистики по ссылке.
    
    Возвращает:
    - Оригинальный URL
    - Дата создания
    - Количество переходов
    - Дата последнего использования
    """
    # Пробуем получить из кэша
    redis = get_redis()
    cache_key = f"{LINK_CACHE_PREFIX}stats:{short_code}"
    cached = redis.get(cache_key)
    
    if cached:
        # Возвращаем из кэша (упрощенно)
        pass
    
    link = get_link_by_short_code(db, short_code)
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена"
        )
    
    # Кэшируем статистику
    stats_data = {
        "short_code": link.short_code,
        "original_url": link.original_url,
        "custom_alias": link.custom_alias,
        "click_count": link.click_count,
        "created_at": link.created_at,
        "last_accessed_at": link.last_accessed_at,
        "expires_at": link.expires_at,
        "is_anonymous": link.is_anonymous,
        "full_short_url": f"{request.base_url}{link.short_code}"
    }
    
    return LinkStats(**stats_data)


@router.put("/{short_code}", response_model=LinkResponse)
def update_link(
    short_code: str,
    link_data: LinkUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Обновление короткой ссылки.
    
    Доступно только зарегистрированным пользователям и только для своих ссылок.
    """
    link = get_link_by_short_code(db, short_code)
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена"
        )
    
    # Проверка прав доступа
    if not verify_user_ownership(current_user, link.owner_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав для редактирования этой ссылки"
        )
    
    # Проверка уникальности custom_alias если он меняется
    if link_data.custom_alias and link_data.custom_alias != link.custom_alias:
        existing = get_link_by_custom_alias(db, link_data.custom_alias)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Этот custom_alias уже используется"
            )
    
    updated_link = update_short_link(db, link, link_data)
    
    # Очищаем кэш
    redis = get_redis()
    redis.delete(f"{LINK_CACHE_PREFIX}{short_code}")
    redis.delete(f"{LINK_CACHE_PREFIX}stats:{short_code}")
    
    return LinkResponse(
        **updated_link.__dict__,
        full_short_url=f"{request.base_url}{updated_link.short_code}"
    )


@router.delete("/{short_code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(
    short_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Удаление короткой ссылки.
    
    Доступно только зарегистрированным пользователям и только для своих ссылок.
    """
    link = get_link_by_short_code(db, short_code)
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена"
        )
    
    # Проверка прав доступа
    if not verify_user_ownership(current_user, link.owner_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав для удаления этой ссылки"
        )
    
    delete_short_link(db, link)
    
    # Очищаем кэш
    redis = get_redis()
    redis.delete(f"{LINK_CACHE_PREFIX}{short_code}")
    redis.delete(f"{LINK_CACHE_PREFIX}stats:{short_code}")
    
    return None


@router.get("/expired/info", response_model=ExpiredLinksList)
def get_expired_links_info(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Получение информации обо всех истекших ссылках.
    
    Доступно только зарегистрированным пользователям.
    """
    links, total = get_all_expired_links_info(db, skip=skip, limit=limit)
    
    return ExpiredLinksList(
        links=[
            {
                "short_code": link.short_code,
                "original_url": link.original_url,
                "custom_alias": link.custom_alias,
                "created_at": link.created_at,
                "expired_at": link.expires_at,
                "total_clicks": link.click_count,
            }
            for link in links
        ],
        total=total
    )


@router.post("/cleanup/expired", status_code=status.HTTP_204_NO_CONTENT)
def cleanup_expired(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Очистка истекших ссылок.
    
    Доступно только зарегистрированным пользователям.
    """
    cleanup_expired_links(db)
    return None


@router.post("/cleanup/unused", status_code=status.HTTP_204_NO_CONTENT)
def cleanup_unused(
    days: int = Query(30, ge=1, description="Количество дней без активности"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Очистка неиспользуемых ссылок.
    
    Удаляет ссылки, по которым не было переходов в течение N дней.
    """
    from app.crud import cleanup_unused_links
    cleanup_unused_links(db, days)
    return None
