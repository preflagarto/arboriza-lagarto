from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("inventario", "0002_fotoarvore_conteudo_fotointervencao_conteudo")]
    operations = [
        migrations.RunSQL(
            """
            UPDATE inventario_arvore SET
                qr_code_svg_url = '/arvores/' || uuid::text || '/qr.svg',
                qr_code_png_url = '/arvores/' || uuid::text || '/qr.png';
            CREATE FUNCTION impedir_exclusao_arvore() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Registre a supressão no histórico da árvore.'
                    USING ERRCODE = '23514';
            END;
            $$;
            CREATE TRIGGER preservar_arvore BEFORE DELETE ON inventario_arvore
                FOR EACH ROW EXECUTE FUNCTION impedir_exclusao_arvore();
            """,
            """
            DROP TRIGGER preservar_arvore ON inventario_arvore;
            DROP FUNCTION impedir_exclusao_arvore();
            """,
        )
    ]
