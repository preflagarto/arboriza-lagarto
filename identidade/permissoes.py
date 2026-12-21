from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest
from rest_framework.permissions import BasePermission

from .models import Perfil, Servidor, Usuario


class ContaAtiva(BasePermission):
    def has_permission(self, request, view) -> bool:
        return request.user.is_authenticated and request.user.is_active


class EquipeTecnica(ContaAtiva):
    def has_permission(self, request, view) -> bool:
        return super().has_permission(request, view) and request.user.is_staff


def servidor_responsavel(
    autor: Usuario | AnonymousUser,
    *,
    administrador: bool = False,
    using: str = "default",
) -> Servidor:
    """Confirma o papel no banco e impede sua revogação durante a escrita."""
    if autor.is_authenticated:
        contas = (
            Usuario.objects.using(using)
            .select_for_update(of=("self",))
            .select_related("servidor")
        )
        papeis = (
            [Perfil.ADMINISTRADOR]
            if administrador
            else [Perfil.TECNICO, Perfil.ADMINISTRADOR]
        )
        conta = contas.filter(pk=autor.pk, is_active=True, perfil__in=papeis).first()
        if conta is not None and conta.servidor is not None:
            return conta.servidor
    raise PermissionDenied("Seu perfil não pode realizar esta operação.")


class Administrador(ContaAtiva):
    def has_permission(self, request, view) -> bool:
        return super().has_permission(request, view) and request.user.is_superuser


def administrador_requerido(view):
    @login_required
    @wraps(view)
    def autorizada(request: HttpRequest, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return autorizada


class CidadaoAtivo(ContaAtiva):
    def has_permission(self, request, view) -> bool:
        return (
            super().has_permission(request, view)
            and request.user.perfil == Perfil.PUBLICO
        )
