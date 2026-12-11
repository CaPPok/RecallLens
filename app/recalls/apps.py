from django.apps import AppConfig
from django.db.models.signals import post_migrate

# Roles (ADM-02, ADM-17, ADM-21). Hard delete is superuser-only, so no group holds
# a delete_* permission. Superusers manage accounts and groups.
DATA_ADMIN_GROUP = 'DataAdmin'
DATA_EDITOR_GROUP = 'DataEditor'
DATA_REVIEWER_GROUP = 'DataReviewer'

VIEW_CODENAMES = (
    'view_product', 'view_recallnotice', 'view_recallrecord',
    'view_importrun', 'view_datasetstate', 'view_auditentry',
)
EDIT_CODENAMES = (
    'add_product', 'change_product',
    'add_recallnotice', 'change_recallnotice',
    'add_recallrecord', 'change_recallrecord',
)
APPROVE_CODENAMES = ('approve_recallrecord',)
IMPORT_CODENAMES = ('import_via_web',)

GROUP_CODENAMES = {
    DATA_EDITOR_GROUP: VIEW_CODENAMES + EDIT_CODENAMES,
    DATA_REVIEWER_GROUP: VIEW_CODENAMES + APPROVE_CODENAMES,
    DATA_ADMIN_GROUP: VIEW_CODENAMES + EDIT_CODENAMES + APPROVE_CODENAMES + IMPORT_CODENAMES,
}
DATA_ADMIN_CODENAMES = GROUP_CODENAMES[DATA_ADMIN_GROUP]


def ensure_data_groups(sender, **kwargs):
    """Create or reset the three data groups with exactly their permissions."""
    from django.contrib.auth.models import Group, Permission

    for name, codenames in GROUP_CODENAMES.items():
        group, _ = Group.objects.get_or_create(name=name)
        perms = Permission.objects.filter(content_type__app_label='recalls', codename__in=codenames)
        if perms.exists():
            group.permissions.set(perms)


# Kept for callers of the T3.05 name.
ensure_data_admin_group = ensure_data_groups


class RecallsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'recalls'
    verbose_name = 'Hồ sơ thu hồi'

    def ready(self):
        post_migrate.connect(ensure_data_groups, sender=self)
