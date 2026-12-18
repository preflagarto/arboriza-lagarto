from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("participacao", "0004_popular_configuracao_comentarios")]

    operations = [
        migrations.AlterField(
            model_name="comentario",
            name="pendente_moderacao",
            field=models.BooleanField(db_default=False, default=False),
        )
    ]
