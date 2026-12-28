# Resmî imajın yayımından sonra çıkan güvenlik yamalarını ekler
ARG BASE
FROM ${BASE}
RUN apk upgrade --no-cache
