FROM alpine:latest

RUN apk add lighttpd libstdc++ libgcc libcrypto3

CMD chown lighttpd:www-data /opt/ && lighttpd -D -f /etc/lighttpd/lighttpd.conf
