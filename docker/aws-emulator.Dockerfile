# AWS Emulator (oficial, CC0) para o backend `[sandbox] kind = "aws-emulator"`.
# Não há imagem publicada: o guia manda instalar o pacote Linux numa imagem Amazon Linux. Aqui o
# RPM tem versão fixada e a assinatura GPG conferida no build (como a AWS CLI na toolchain).
# Build: docker build -f docker/aws-emulator.Dockerfile -t iac-harness-aws-emulator:1.0.1213 .
FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal@sha256:61651abb4788ccd16a5b9425e6f0827798b9750ec9d038b2e8c23181972edcfa

ARG EMULATOR_VERSION=1.0.1213
# Fingerprint da chave "SSM Publishing <ssm-publishing@amazon.com>" (docker/aws-publishing.asc,
# de https://downloads.aws.com/keys/gpg/current.asc), a que o guia do emulador manda conferir.
ARG AWS_PUBLISHING_FINGERPRINT=98BCF336A3BE53B734E967C52E5BF49BD940F624
ARG TARGETARCH

COPY docker/aws-publishing.asc /tmp/aws-publishing.asc
# O URL versionado usa o sufixo de release "-1" (o versions.json lista "<versão>.1", que dá 403).
RUN set -eux; \
    case "${TARGETARCH}" in \
      amd64) arch=x86_64 ;; \
      arm64) arch=aarch64 ;; \
      *) echo "arquitetura sem pacote do AWS Emulator: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    rpm_file="aws-emulator-${EMULATOR_VERSION}-1-${arch}.rpm"; \
    base="https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS"; \
    cd /tmp; \
    export GNUPGHOME=/tmp/gnupg; mkdir -m 700 "${GNUPGHOME}"; \
    # O gnupg2-minimal não traz gpg-agent: keyring em arquivo e --no-autostart (sem agente).
    gpg_k="gpg --batch --no-autostart --no-default-keyring --keyring /tmp/aws-publishing.gpg"; \
    gpg --batch --dearmor -o /tmp/aws-publishing.gpg /tmp/aws-publishing.asc; \
    ${gpg_k} --with-colons --show-keys /tmp/aws-publishing.gpg \
      | grep -q "^fpr:::::::::${AWS_PUBLISHING_FINGERPRINT}:"; \
    curl -fsSLO "${base}/${rpm_file}"; \
    curl -fsSLO "${base}/${rpm_file}.sig"; \
    # A assinatura precisa ser boa E da chave fixada (o último campo do VALIDSIG é a chave primária do signatário).
    ${gpg_k} --status-fd 1 --verify "${rpm_file}.sig" "${rpm_file}" \
      | grep -q "^\[GNUPG:\] VALIDSIG .* ${AWS_PUBLISHING_FINGERPRINT}$"; \
    rpm -i "${rpm_file}"; \
    rm -rf /tmp/*.rpm /tmp/*.sig /tmp/aws-publishing.* "${GNUPGHOME}"; \
    mkdir -p /home/emulator && chown 1000 /home/emulator; \
    aws-emulator -v | grep -qx "Version: ${EMULATOR_VERSION}"

USER 1000
# O executor (executors/aws_emulator.py) troca o bind pelo IP do container, para o certificado
# cobri-lo; 0.0.0.0 fica como padrão do guia para uso manual.
ENV HOME=/home/emulator EMULATOR_BIND_ADDRESS=0.0.0.0 EMULATOR_TELEMETRY=off
ENTRYPOINT ["aws-emulator"]
