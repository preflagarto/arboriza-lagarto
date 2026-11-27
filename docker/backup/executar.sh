#!/usr/bin/env bash
set -eu -o pipefail
umask 077
export PGDATABASE=arboriza PGHOST=db PGUSER=arboriza_owner
local_url=file:///copias
replica_url=file:///replica

case "${1:-copiar}" in
  copiar)
    exec 9>/copias/.trava
    flock -n 9 || { echo 'Já existe uma cópia em execução.' >&2; exit 1; }
    pg_dump -Fc -Z0 -f /origem/banco.dump
    mkdir -p /auditoria
    pg_dump --data-only --table=public.auditoria_logauditoria -f /auditoria/logs.sql
    for destino in "$local_url" "$replica_url"; do
      # Uma cadeia independente em cada destino permite restaurar só pela réplica.
      duplicity --full-if-older-than 7D /origem "$destino/inventario"
      duplicity --full-if-older-than 30D /auditoria "$destino/auditoria"
      duplicity remove-older-than 31D --force "$destino/inventario"
      duplicity remove-older-than 6Y --force "$destino/auditoria"
    done
    ;;
  restaurar)
    # O operador monta um diretório vazio. A restauração nunca escreve no banco.
    test -d /restauro && test -z "$(ls -A /restauro)" || {
      echo 'Monte um diretório vazio em /restauro.' >&2; exit 1;
    }
    duplicity restore --time "${2:-now}" "$replica_url/inventario" /restauro
    pg_restore --list /restauro/banco.dump >/dev/null
    ;;
  *) echo 'Use copiar ou restaurar [data].' >&2; exit 2 ;;
esac
