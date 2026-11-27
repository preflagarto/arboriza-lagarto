FROM postgres:16-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends duplicity gnupg util-linux \
    && rm -rf /var/lib/apt/lists/*
COPY executar.sh /usr/local/bin/backup-arboriza
ENTRYPOINT ["/bin/bash", "/usr/local/bin/backup-arboriza"]
CMD ["copiar"]
