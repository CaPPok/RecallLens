from django.apps import AppConfig
from django.db.models.signals import post_migrate

DATA_ADMIN_GROUP = 'DataAdmin'
DATA_ADMIN_CODENAMES = (
    'add_product', 'change_product', 'delete_product', 'view_product',
    'add_recallnotice', 'change_recallnotice', 'delete_recallnotice', 'view_recallnotice',
    'add_recallrecord', 'change_recallrecord', 'delete_recallrecord', 'view_recallrecord',
    'approve_recallrecord',
    'view_importrun',
    'view_datasetstate',
)


def ensure_data_admin_group(sender, **kwargs):
    """Ensure the `DataAdmin` permission group exists with recalls CRUD + approve rights (T3.05)."""
    from django.contrib.auth.models import Group, Permission

    group, _ = Group.objects.get_or_create(name=DATA_ADMIN_GROUP)
    perms = Permission.objects.filter(
        content_type__app_label='recalls',
        codename__in=DATA_ADMIN_CODENAMES,
    )
    if perms.exists():
        group.permissions.set(perms)


class RecallsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'recalls'
    verbose_name = 'Hồ sơ thu hồi'

    def ready(self):
        post_migrate.connect(ensure_data_admin_group, sender=self)
