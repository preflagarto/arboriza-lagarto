import factory
from django.utils import timezone

from catalogos.models import Bairro, Especie
from identidade.models import Cidadao, Servidor
from inventario.models import Arvore, Estado, Porte


class CidadaoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Cidadao

    cpf = "52998224725"
    telefone = "79900000000"
    aceite_lgpd_em = factory.LazyFunction(timezone.now)


class ServidorFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Servidor

    matricula = factory.Sequence(lambda n: f"T{n}")
    cargo = "Técnico ambiental"


class BairroFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Bairro

    nome = factory.Sequence(lambda n: f"Bairro {n}")


class EspecieFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Especie

    nome_popular = "Ipê"
    nome_cientifico = factory.Sequence(lambda n: f"Handroanthus sp. {n}")


class ArvoreFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Arvore

    codigo_identificador = factory.Sequence(lambda n: f"LAG-{n:06d}")
    slug_url = factory.LazyAttribute(lambda a: a.codigo_identificador.lower())
    especie = factory.SubFactory(EspecieFactory)
    bairro = factory.SubFactory(BairroFactory)
    servidor_cadastro = factory.SubFactory(ServidorFactory)
    porte_estimado = Porte.MEDIO
    estado_fitossanitario = Estado.SAUDAVEL
    endereco_referencia = "Praça"
    latitude = "-10.917000"
    longitude = factory.Sequence(lambda n: f"-37.{n:06d}")


class CategoriaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "catalogos.CategoriaDenuncia"

    nome = factory.Sequence(lambda n: f"Categoria {n}")


class DenunciaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "participacao.Denuncia"

    cidadao = factory.SubFactory(CidadaoFactory)
    categoria = factory.SubFactory(CategoriaFactory)
    bairro = factory.SubFactory(BairroFactory)
    protocolo = factory.Sequence(lambda n: f"DEN-{n:06d}")
    latitude = "-10.917000"
    longitude = "-37.660000"
    descricao = "Galho com risco de queda."


class FotoDenunciaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "participacao.FotoDenuncia"

    denuncia = factory.SubFactory(DenunciaFactory)
    origem = "EVIDENCIA_CIDADAO"
    url_arquivo = "vistoria/foto.webp"
    texto_alternativo = "Galho"
    tamanho_bytes = 5


class FotoArvoreFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "inventario.FotoArvore"

    arvore = factory.SubFactory(ArvoreFactory)
    servidor_upload = factory.SubFactory(ServidorFactory)
    texto_alternativo = "Copa"
    url_arquivo = "/fotos/copa.webp"
    tamanho_bytes = 5
