from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection, transaction
from psycopg import sql

from auditoria.models import LogAuditoria


class Command(BaseCommand):
    help = (
        "Concede SELECT e INSERT na auditoria ao papel PostgreSQL usado pela aplicação."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "papel", help="Papel de execução, distinto do proprietário das tabelas."
        )
        parser.add_argument(
            "--verificar",
            action="store_true",
            help="Somente conferir os privilégios efetivos.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        papel = options["papel"]
        tabela = LogAuditoria._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT r.rolsuper OR pg_has_role(r.oid, t.relowner, 'SET'), n.nspname
                   FROM pg_roles r JOIN pg_class t ON t.oid = %s::regclass
                   JOIN pg_namespace n ON n.oid = t.relnamespace WHERE r.rolname = %s""",
                [tabela, papel],
            )
            registro = cursor.fetchone()
            if registro is None or registro[0]:
                raise CommandError(
                    "Informe um papel existente, sem privilégios de proprietário ou superusuário."
                )
            if not options["verificar"]:
                alvo = sql.Identifier(registro[1], tabela)
                role = sql.Identifier(papel)
                cursor.execute(
                    sql.SQL("REVOKE ALL PRIVILEGES ON TABLE {} FROM {}").format(
                        alvo, role
                    )
                )
                cursor.execute(
                    sql.SQL("GRANT SELECT, INSERT ON TABLE {} TO {}").format(alvo, role)
                )

            proibidos = "UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, SELECT WITH GRANT OPTION, INSERT WITH GRANT OPTION"
            if connection.get_database_version() >= (17,):
                proibidos += ", MAINTAIN"
            cursor.execute(
                """SELECT has_table_privilege(%s, %s, 'SELECT')
                      AND has_table_privilege(%s, %s, 'INSERT')
                      AND NOT has_table_privilege(%s, %s, %s)
                      AND NOT has_any_column_privilege(%s, %s, 'UPDATE, REFERENCES, INSERT WITH GRANT OPTION, SELECT WITH GRANT OPTION')""",
                [papel, tabela, papel, tabela, papel, tabela, proibidos, papel, tabela],
            )
            if not cursor.fetchone()[0]:
                raise CommandError(
                    "Privilégios efetivos incompatíveis. Confira concessões por coluna, herança e PUBLIC."
                )
        self.stdout.write(
            "Auditoria conferida. O papel possui apenas SELECT e INSERT na tabela."
        )
