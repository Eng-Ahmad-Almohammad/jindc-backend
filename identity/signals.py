"""Signal handlers for identity app."""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from identity.models import RolePermission, UserRole
from identity.permissions import invalidate_user_permissions_cache


@receiver(post_save, sender=UserRole)
@receiver(post_delete, sender=UserRole)
def invalidate_user_permissions_on_role_change(
    sender: type[UserRole],
    instance: UserRole,
    **kwargs: dict,
) -> None:
    """Invalidate user permissions cache when user roles change.

    Args:
        sender: The model class
        instance: The UserRole instance
        kwargs: Additional signal arguments
    """
    invalidate_user_permissions_cache(instance.user)


@receiver(post_save, sender=RolePermission)
@receiver(post_delete, sender=RolePermission)
def invalidate_all_users_permissions_on_role_permission_change(
    sender: type[RolePermission],
    instance: RolePermission,
    **kwargs: dict,
) -> None:
    """Invalidate permissions cache for all users with this role.

    When a role's permissions change, we need to invalidate the cache
    for all users who have that role.

    Args:
        sender: The model class
        instance: The RolePermission instance
        kwargs: Additional signal arguments
    """
    # Get all users with this role
    role = instance.role
    user_roles = UserRole.objects.filter(role=role).select_related("user")

    # Invalidate cache for each user
    for user_role in user_roles:
        invalidate_user_permissions_cache(user_role.user)
