# Author: Venkat Yamparala <vyamparala@levo.ai>
FROM alpine:latest
LABEL MAINTAINER="vyamparala@levo.ai"

ARG SQUID_VERSION=
ARG SQUID_PROXY_PORT=3128
ARG SQUID_PROXY_SSLBUMP_PORT=4128

#set enviromental values for certificate CA generation
ENV CERT_CN=squid.local \
    CERT_ORG=squid \
    CERT_OU=squid \
    CERT_COUNTRY=US \
    SQUID_PROXY_PORT=3128 \
    SQUID_PROXY_SSLBUMP_PORT=4128

# Install build dependencies for compiling Squid with ICAP support
RUN apk add --no-cache \
    build-base \
    gcc \
    g++ \
    make \
    libc-dev \
    openssl-dev \
    linux-headers \
    perl \
    gettext \
    ca-certificates \
    wget \
    tar \
    && update-ca-certificates

# Download and compile Squid from source with ICAP support
WORKDIR /tmp
ARG SQUID_SOURCE_VERSION=7.3
RUN wget --no-check-certificate -O squid-${SQUID_SOURCE_VERSION}.tar.gz https://github.com/squid-cache/squid/releases/download/SQUID_${SQUID_SOURCE_VERSION//./_}/squid-${SQUID_SOURCE_VERSION}.tar.gz || \
    wget --no-check-certificate -O squid-${SQUID_SOURCE_VERSION}.tar.gz http://www.squid-cache.org/Versions/v7/squid-${SQUID_SOURCE_VERSION}.tar.gz && \
    test -f squid-${SQUID_SOURCE_VERSION}.tar.gz && \
    test -s squid-${SQUID_SOURCE_VERSION}.tar.gz && \
    tar -xzf squid-${SQUID_SOURCE_VERSION}.tar.gz && \
    test -d squid-${SQUID_SOURCE_VERSION} && \
    cd squid-${SQUID_SOURCE_VERSION} && \
    ./configure \
        --prefix=/usr \
        --datadir=/usr/share/squid \
        --sysconfdir=/etc/squid \
        --libexecdir=/usr/lib/squid \
        --localstatedir=/var \
        --with-logdir=/var/log/squid \
        --enable-icap-client \
        --enable-ssl \
        --enable-ssl-crtd \
        --enable-linux-netfilter \
        --enable-removal-policies=lru,heap \
        --enable-storeio=aufs,ufs,diskd,rock \
        --enable-auth-basic \
        --enable-auth-digest \
        --enable-delay-pools \
        --enable-openssl \
        --with-default-user=squid \
        --with-openssl \
        --disable-strict-error-checking && \
    make -j$(nproc) && \
    make install && \
    cd / && \
    rm -rf /tmp/squid-${SQUID_SOURCE_VERSION}* && \
    # Create squid user if it doesn't exist
    addgroup -S squid 2>/dev/null || true && \
    adduser -S -D -H -s /bin/false -G squid squid 2>/dev/null || true && \
    # Ensure /etc/squid directory exists (make install should create it, but ensure it exists)
    mkdir -p /etc/squid

# Remove build dependencies and keep only runtime dependencies
# Note: Keep shadow package for user management
RUN apk del build-base gcc g++ make libc-dev linux-headers perl wget tar && \
    apk add --no-cache \
    openssl \
    gettext \
    ca-certificates \
    libgcc \
    libstdc++ \
    shadow && \
    # Ensure /etc/squid directory exists (make install should create it, but be safe)
    mkdir -p /etc/squid && \
    rm -f /etc/squid/squid.conf

# Add config file
ADD conf/squid.sample.conf /templates/squid.sample.conf
ADD conf/openssl.extra.cnf /etc/ssl

# Add scripts and make them executable
ADD scripts/entrypoint.sh /entrypoint
RUN chmod u+x /entrypoint && \
    # Ensure squid user exists (it should from make install, but verify)
    id squid >/dev/null 2>&1 || (addgroup -S squid && adduser -S -D -H -s /bin/false -G squid squid) && \
    mkdir -p /etc/squid-cert /var/cache/squid/ /var/log/squid/ /var/lib/ssl_db && \
    chown -R squid:squid /etc/squid-cert /var/cache/squid/ /var/log/squid/ /var/lib/ssl_db && \
    cat /etc/ssl/openssl.extra.cnf >> /etc/ssl/openssl.cnf

EXPOSE 3128
EXPOSE 4128

# Healthcheck
HEALTHCHECK CMD netstat -an | grep ${SQUID_PROXY_PORT} > /dev/null; if [ 0 != $? ]; then exit 1; fi;

# Run the command on container startup
ENTRYPOINT ["/entrypoint"]
CMD ["squid", "-NYCd", "1", "-f", "/etc/squid/squid.conf"]
