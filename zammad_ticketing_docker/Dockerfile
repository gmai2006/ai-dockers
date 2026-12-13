# Local Zammad for the construction management app (help desk, todo A3.4).
#
# The official image, pinned, plus our idempotent seed (admin and agent users, API tokens,
# group access). Every Zammad service in docker-compose.yml runs this image; the command
# (zammad-init, zammad-railsserver, ...) picks the role.
#
# Keep ZAMMAD_VERSION in step with .env and with the tag pinned for AWS
# (infra/terraform/envs/prod/main.tf, zammad_image).
ARG ZAMMAD_VERSION=7.3.1-0033
FROM ghcr.io/zammad/zammad:${ZAMMAD_VERSION}

LABEL org.opencontainers.image.title="cmp-zammad-local" \
      org.opencontainers.image.description="Zammad with the CMP local seed (not for production)"

COPY --chown=zammad:zammad seed/cmp_seed.rb /opt/zammad/contrib/cmp/cmp_seed.rb
