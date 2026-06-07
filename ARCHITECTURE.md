import logging
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.security import Notification, NotificationType
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)


async def create_notification(
    db: AsyncSession,
    user_id: int,
    notification_type: NotificationType,
    title: str,
    message: str,
    resource_type: str | None = None,
    resource_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    db.add(notif)
    await db.flush()
    return notif


async def notify_admins_and_analysts(
    db: AsyncSession,
    notification_type: NotificationType,
    title: str,
    message: str,
    resource_type: str | None = None,
    resource_id: int | None = None,
) -> None:
    result = await db.execute(
        select(User).where(
            User.role.in_([UserRole.ADMIN, UserRole.ANALYST]),
            User.is_active == True,
        )
    )
    users = result.scalars().all()
    for user in users:
        await create_notification(
            db=db,
            user_id=user.id,
            notification_type=notification_type,
            title=title,
            message=message,
            resource_type=resource_type,
            resource_id=resource_id,
        )
