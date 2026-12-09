"""python app/manage.py import_recalls [--dry-run] [--data-dir DIR] [--backup] [--json]"""
import json

from django.core.management.base import BaseCommand, CommandError

from recalls.importer import (ERROR_CODES, FatalImportError, apply_plan, build_plan,
                              diff_against_db, record_failed_import)
from recalls.models import DatasetState

LABELS = {'read': 'đọc', 'valid': 'hợp lệ', 'duplicate': 'trùng', 'identity_error': 'định danh',
          'scope_error': 'phạm vi', 'source_error': 'nguồn', 'batch_error': 'mã lô',
          'date_error': 'ngày', 'derived_error': 'dẫn xuất'}


class Command(BaseCommand):
    help = 'Nhập ba tệp CSV đã xử lý (clean, review, supplement) vào DB, upsert theo record_id.'

    def add_arguments(self, parser):
        parser.add_argument('--data-dir', default=None,
                            help='Thư mục chứa 3 tệp CSV (mặc định RECALLLENS_DATA_DIR).')
        parser.add_argument('--dry-run', action='store_true', help='Chỉ kiểm tra và báo cáo, không ghi DB.')
        parser.add_argument('--backup', action='store_true', help='Sao lưu DB vào backups/ trước khi ghi.')
        parser.add_argument('--json', action='store_true', help='In kết quả dạng JSON.')
        parser.add_argument('--max-errors', type=int, default=20, help='Số lỗi tối đa in ra (mặc định 20).')

    def handle(self, *args, **opts):
        try:
            plan = build_plan(opts['data_dir'])
        except FatalImportError as exc:
            if not opts['dry_run']:
                record_failed_import(opts['data_dir'], str(exc))
            raise CommandError(str(exc)) from exc

        result = {'dry_run': opts['dry_run'], 'data_dir': str(plan.data_dir), 'files': plan.counts,
                  'errors': [e.as_dict() for e in plan.errors]}
        if opts['dry_run']:
            preview = diff_against_db(plan)
            state = DatasetState.current()
            result['preview'] = preview
            result['version_now'] = state.version if state else 0
            result['version_would_bump'] = preview['created'] + preview['updated'] > 0
        else:
            try:
                run = apply_plan(plan, backup=opts['backup'])
            except FatalImportError as exc:
                raise CommandError(str(exc)) from exc
            result.update(import_run_id=run.pk, totals=run.counts['totals'], errors=run.errors,
                          version_before=run.version_before, version_after=run.version_after,
                          backup_path=run.backup_path)

        if opts['json']:
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
            return
        self._print_human(result, opts['max_errors'])

    def _print_human(self, result, max_errors):
        mode = 'DRY-RUN (không ghi DB)' if result['dry_run'] else 'IMPORT'
        self.stdout.write(f'{mode} · {result["data_dir"]}')
        self.stdout.write('Số dòng theo tệp (các cột sau "trùng" là số dòng lỗi theo loại):')
        cols = ['read', 'valid', *ERROR_CODES]
        self.stdout.write('tệp'.ljust(28) + ''.join(LABELS[c].rjust(10) for c in cols))
        for name, counts in result['files'].items():
            self.stdout.write(name.ljust(28) + ''.join(str(counts[c]).rjust(10) for c in cols))
        if result['dry_run']:
            p = result['preview']
            self.stdout.write(f'So với DB: tạo mới {p["created"]}, cập nhật {p["updated"]}, '
                              f'không đổi {p["unchanged"]}, xung đột nhóm {p["group_conflict"]}. '
                              f'Version hiện tại {result["version_now"]}; '
                              f'{"sẽ tăng 1" if result["version_would_bump"] else "không đổi"}.')
        else:
            t = result['totals']
            self.stdout.write(f'Đã ghi: tạo mới {t["created"]}, cập nhật {t["updated"]}, không đổi {t["unchanged"]}, '
                              f'xung đột nhóm {t["group_conflict"]}. Version {result["version_before"]} → '
                              f'{result["version_after"]}. ImportRun #{result["import_run_id"]}.')
            if result['backup_path']:
                self.stdout.write(f'Sao lưu: {result["backup_path"]}')
        errors = result['errors']
        if errors:
            self.stdout.write(f'Lỗi mềm (dòng bị bỏ qua): {len(errors)}')
            for e in errors[:max_errors]:
                self.stdout.write(f'  {e["file"]}:{e["line"]} {e["record_id"]} [{e["code"]}] {e["message"]}')
            if len(errors) > max_errors:
                self.stdout.write(f'  ... còn {len(errors) - max_errors} lỗi (dùng --json để xem đủ)')
