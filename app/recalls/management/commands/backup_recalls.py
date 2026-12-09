import sqlite3
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Create and integrity-check a consistent SQLite backup; never overwrite a file.'

    def add_arguments(self, parser):
        parser.add_argument('destination', type=Path)

    def handle(self, *args, **options):
        source = Path(settings.DATABASES['default']['NAME']).resolve()
        target = options['destination'].resolve()
        if not source.is_file():
            raise CommandError('Database does not exist; migrate first.')
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open('xb'):
                pass
        except FileExistsError as exc:
            raise CommandError('Destination exists; choose a new backup name.') from exc
        with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as original:
            with sqlite3.connect(target) as backup:
                original.backup(backup)
                if backup.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise CommandError('Backup integrity check failed.')
        self.stdout.write(f'Backup verified: {target}')
