from django.db import migrations


def inicializar_politica(apps, schema_editor):
    alias = schema_editor.connection.alias
    configuracao = apps.get_model("participacao", "ConfiguracaoComentarios")
    configuracao.objects.using(alias).get_or_create(pk=1)
    comentario = apps.get_model("participacao", "Comentario")
    comentario.objects.using(alias).filter(pendente_moderacao__isnull=True).update(
        pendente_moderacao=False
    )


class Migration(migrations.Migration):
    dependencies = [("participacao", "0003_comentario_pendente_moderacao_and_more")]

    operations = [migrations.RunPython(inicializar_politica, migrations.RunPython.noop)]
