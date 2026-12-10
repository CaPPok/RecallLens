#!/usr/bin/env python
"""Django command-line utility. Run from the repository root: python app/manage.py <command>.

The web UI stays Vietnamese (LANGUAGE_CODE = 'vi'), but command-line prompts and messages
(createsuperuser, changepassword, migrate, ...) are shown in English. Set
DJANGO_CLI_LANGUAGE=vi to get them in Vietnamese again. Only this process's main thread is
affected; request threads of runserver keep LANGUAGE_CODE.
"""
import os
import sys


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    import django
    from django.core.management import execute_from_command_line
    from django.utils import translation

    django.setup()
    translation.activate(os.environ.get('DJANGO_CLI_LANGUAGE', 'en'))
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
