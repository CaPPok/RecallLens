"""python app/manage.py restore_recalls <backup.sqlite3> --yes [--backup-dir DIR]

Restore the SQLite database from a backup made by `backup_recalls` or `import_recalls --backup`
(ADM-20). Steps, all or nothing for the data part:

1. Check the backup: readable, `PRAGMA integrity_check` = ok, same applied migrations as the live DB.
2. Make a safety backup of the live DB (never skipped), so the restore itself can be undone.
3. Copy the backup into the live DB with SQLite's online backup API.
4. Check the live DB integrity, then set `DatasetState.version` above both the old live and the
   restored version, so every in-process dataset cache reloads (cache key = label + version).
5. Write an `AuditEntry(action='restore')` and print the restored counts per group.

The whole DB is restored, including accounts, sessions and the audit trail: entries made after
the backup exist only in the safety backup.
"""
import sqlite3
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from recalls.audit import log_change
from recalls.importer import backup_database
from recalls.models import AuditEntry, DatasetState, RecallRecord
from recalls.repository import clear_dataset_cache, load_recall_dataset


def _open_source(source: Path):
    """Read-only connection to the backup file."""
    return sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)


def _migrations(conn) -> set:
    return set(conn.execute('SELECT app, name FROM django_migrations').fetchall())


class Command(BaseCommand):
    help = 'Khôi phục CSDL SQLite từ bản sao lưu (có kiểm tra toàn vẹn và sao lưu an toàn trước khi ghi).'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path, help='Tệp sao lưu .sqlite3 cần khôi phục.')
        parser.add_argument('--yes', action='store_true',
                            help='Xác nhận ghi đè toàn bộ CSDL hiện tại bằng bản sao lưu.')
        parser.add_argument('--backup-dir', default=None,
                            help='Nơi ghi bản sao lưu an toàn (mặc định RECALLLENS_BACKUP_DIR).')

    def handle(self, *args, **opts):
        if connection.vendor != 'sqlite':
            raise CommandError('restore_recalls chỉ hỗ trợ SQLite.')
        source = opts['source'].resolve()
        if not source.is_file():
            raise CommandError(f'Không thấy tệp sao lưu: {source}')
        if not opts['yes']:
            raise CommandError('Khôi phục ghi đè toàn bộ CSDL hiện tại (cả tài khoản và nhật ký). '
                               'Chạy lại với --yes để xác nhận.')

        try:
            src = _open_source(source)
        except sqlite3.Error as exc:
            raise CommandError(f'Không mở được bản sao lưu: {exc}') from exc
        try:
            try:
                if src.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise CommandError('Bản sao lưu không qua PRAGMA integrity_check.')
                source_migrations = _migrations(src)
            except sqlite3.DatabaseError as exc:
                raise CommandError(f'Tệp không phải CSDL RecallLens hợp lệ: {exc}') from exc
            connection.ensure_connection()
            live = connection.connection
            if source_migrations != _migrations(live):
                raise CommandError('Bản sao lưu có danh sách migration khác CSDL hiện tại. '
                                   'Chạy cùng phiên bản mã với lúc sao lưu, hoặc migrate trước.')

            state = DatasetState.current()
            live_version = state.version if state else 0
            safety = backup_database(opts['backup_dir'])
            self.stdout.write(f'Sao lưu an toàn trước khi khôi phục: {safety}')

            try:
                src.backup(live)
            except sqlite3.Error as exc:
                raise CommandError(f'Khôi phục thất bại giữa chừng ({exc}). CSDL trước khi khôi phục '
                                   f'nằm ở {safety}; chạy lại restore_recalls với tệp đó.') from exc
        finally:
            src.close()

        with connection.cursor() as cursor:
            cursor.execute('PRAGMA integrity_check')
            if cursor.fetchone()[0] != 'ok':
                raise CommandError(f'CSDL sau khôi phục không qua integrity_check; khôi phục lại từ {safety}.')

        with transaction.atomic():
            restored = DatasetState.objects.select_for_update().filter(pk=DatasetState.SINGLETON_PK).first()
            restored_version = restored.version if restored else 0
            if restored is None:
                restored = DatasetState(pk=DatasetState.SINGLETON_PK)
            restored.version = max(live_version, restored_version) + 1
            restored.save()
            log_change(None, AuditEntry.RESTORE, restored, actor_username='cli',
                       reason=f'Khôi phục từ {source}',
                       before={'version': live_version, 'safety_backup': str(safety)},
                       after={'restored_version': restored_version, 'version': restored.version,
                              'records': RecallRecord.objects.count()})
        clear_dataset_cache()

        dataset = load_recall_dataset()
        self.stdout.write(self.style.SUCCESS(
            f'Đã khôi phục từ {source}. Hồ sơ hiển thị cho đối sánh: clean {len(dataset["clean"])}, '
            f'review {len(dataset["review"])}, supplement {len(dataset["supplement"])}. '
            f'Phiên bản dữ liệu {live_version} → {restored.version} '
            f'(bản sao lưu ở phiên bản {restored_version}).'))
        self.stdout.write('Khởi động lại máy chủ web nếu đang chạy để đóng các phiên đăng nhập cũ.')
