import random
import string
from datetime import datetime
from typing import Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models import ShortLink, User
from app.schemas import LinkCreate, LinkUpdate


def generate_short_code(length: int = 8) -> str:
    """Генерация случайного короткого кода."""
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length))


def create_user(db: Session, username: str, email: str, hashed_password: str) -> User:
    """Создание нового пользователя."""
    db_user = User(
        username=username,
        email=email,
        hashed_password=hashed_password,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    """Получение пользователя по username."""
    return db.query(User).filter(User.username == username).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Получение пользователя по email."""
    return db.query(User).filter(User.email == email).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """Получение пользователя по ID."""
    return db.query(User).filter(User.id == user_id).first()


def get_link_by_short_code(db: Session, short_code: str) -> Optional[ShortLink]:
    """Получение ссылки по короткому коду."""
    return db.query(ShortLink).filter(
        ShortLink.short_code == short_code,
        ShortLink.is_deleted == False
    ).first()


def get_link_by_custom_alias(db: Session, custom_alias: str) -> Optional[ShortLink]:
    """Получение ссылки по кастомному алиасу."""
    return db.query(ShortLink).filter(
        ShortLink.custom_alias == custom_alias,
        ShortLink.is_deleted == False
    ).first()


def get_link_by_original_url(db: Session, original_url: str, owner_id: Optional[int] = None) -> Optional[ShortLink]:
    """Поиск ссылки по оригинальному URL."""
    query = db.query(ShortLink).filter(
        func.lower(ShortLink.original_url) == func.lower(original_url),
        ShortLink.is_deleted == False
    )
    if owner_id:
        query = query.filter(ShortLink.owner_id == owner_id)
    return query.first()


def create_short_link(
    db: Session,
    link_data: LinkCreate,
    owner_id: Optional[int] = None,
    is_anonymous: bool = True
) -> ShortLink:
    """Создание короткой ссылки."""
    # Используем custom_alias если предоставлен, иначе генерируем код
    if link_data.custom_alias:
        short_code = link_data.custom_alias
    else:
        short_code = generate_short_code()
        # Проверяем уникальность
        while db.query(ShortLink).filter(ShortLink.short_code == short_code).first():
            short_code = generate_short_code()

    db_link = ShortLink(
        short_code=short_code,
        original_url=str(link_data.original_url),
        custom_alias=link_data.custom_alias,
        owner_id=owner_id,
        is_anonymous=is_anonymous,
        expires_at=link_data.expires_at,
    )
    db.add(db_link)
    db.commit()
    db.refresh(db_link)
    return db_link


def update_short_link(
    db: Session,
    link: ShortLink,
    link_data: LinkUpdate
) -> ShortLink:
    """Обновление короткой ссылки."""
    update_data = link_data.model_dump(exclude_unset=True)
    
    for field, value in update_data.items():
        if field == "original_url" and value is not None:
            setattr(link, field, str(value))
        else:
            setattr(link, field, value)

    db.commit()
    db.refresh(link)
    return link


def delete_short_link(db: Session, link: ShortLink) -> bool:
    """Мягкое удаление ссылки (помечаем как удаленную)."""
    link.is_deleted = True
    db.commit()
    return True


def hard_delete_short_link(db: Session, link: ShortLink) -> bool:
    """Полное удаление ссылки из БД."""
    db.delete(link)
    db.commit()
    return True


def increment_click_count(db: Session, link: ShortLink) -> ShortLink:
    """Увеличение счетчика переходов."""
    link.click_count += 1
    link.last_accessed_at = datetime.utcnow()
    db.commit()
    db.refresh(link)
    return link


def get_user_links(db: Session, user_id: int, skip: int = 0, limit: int = 100) -> list[ShortLink]:
    """Получение всех ссылок пользователя."""
    return db.query(ShortLink).filter(
        ShortLink.owner_id == user_id,
        ShortLink.is_deleted == False
    ).offset(skip).limit(limit).all()


def search_links_by_original_url(
    db: Session,
    original_url: str,
    owner_id: Optional[int] = None
) -> list[ShortLink]:
    """Поиск ссылок по оригинальному URL (частичное совпадение)."""
    query = db.query(ShortLink).filter(
        ShortLink.original_url.ilike(f"%{original_url}%"),
        ShortLink.is_deleted == False
    )
    if owner_id:
        query = query.filter(ShortLink.owner_id == owner_id)
    return query.all()


def get_expired_links(db: Session, limit: int = 100) -> list[ShortLink]:
    """Получение истекших ссылок."""
    return db.query(ShortLink).filter(
        ShortLink.expires_at < datetime.utcnow(),
        ShortLink.is_deleted == False
    ).limit(limit).all()


def cleanup_expired_links(db: Session) -> int:
    """Удаление истекших ссылок."""
    result = db.query(ShortLink).filter(
        ShortLink.expires_at < datetime.utcnow(),
        ShortLink.is_deleted == False
    ).update({"is_deleted": True}, synchronize_session=False)
    db.commit()
    return result


def get_unused_links(db: Session, days: int) -> list[ShortLink]:
    """Получение неиспользуемых ссылок (не было переходов N дней)."""
    from datetime import timedelta
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    return db.query(ShortLink).filter(
        or_(
            ShortLink.last_accessed_at < cutoff_date,
            and_(
                ShortLink.last_accessed_at == None,
                ShortLink.created_at < cutoff_date
            )
        ),
        ShortLink.is_deleted == False
    ).all()


def cleanup_unused_links(db: Session, days: int) -> int:
    """Удаление неиспользуемых ссылок."""
    from datetime import timedelta
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    result = db.query(ShortLink).filter(
        or_(
            ShortLink.last_accessed_at < cutoff_date,
            and_(
                ShortLink.last_accessed_at == None,
                ShortLink.created_at < cutoff_date
            )
        ),
        ShortLink.is_deleted == False
    ).update({"is_deleted": True}, synchronize_session=False)
    db.commit()
    return result


def get_all_expired_links_info(db: Session, skip: int = 0, limit: int = 100) -> tuple[list[ShortLink], int]:
    """Получение информации обо всех истекших ссылках с пагинацией."""
    query = db.query(ShortLink).filter(
        ShortLink.expires_at < datetime.utcnow(),
        ShortLink.is_deleted == True
    )
    total = query.count()
    links = query.order_by(ShortLink.expires_at.desc()).offset(skip).limit(limit).all()
    return links, total
