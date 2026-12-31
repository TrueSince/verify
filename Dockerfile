FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS base
ENV PATH="/opt/lean/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/verify

FROM base AS builder
RUN apt-get update && apt-get install -y --no-install-recommends curl zstd
COPY lean-toolchain ./
ARG TARGETARCH
RUN set -eu; version="$(sed -n 's/^leanprover\/lean4:v//p' lean-toolchain)"; \
    case "$TARGETARCH" in \
      amd64) platform=linux; digest=dd354d8f12414de3ca9c53290c70c38f4272bd6d6c9b659da24fd3438873bea1 ;; \
      arm64) platform=linux_aarch64; digest=58a922df91f3ffb084639f0cacc2cf370716c520a41d26c2a4da7e22fc31078f ;; \
      *) exit 1 ;; \
    esac; \
    curl -fsSL --retry 3 "https://github.com/leanprover/lean4/releases/download/v$version/lean-$version-$platform.tar.zst" -o /tmp/lean.tar.zst; \
    echo "$digest  /tmp/lean.tar.zst" | sha256sum --check; \
    mkdir /opt/lean; \
    tar --zstd -xf /tmp/lean.tar.zst --strip-components=1 -C /opt/lean; \
    rm /tmp/lean.tar.zst
COPY lakefile.toml lake-manifest.json FormalPia.lean ./
COPY FormalPia ./FormalPia
RUN lake build FormalPia

FROM base AS verifier
LABEL org.opencontainers.image.source="https://github.com/TrueSince/verify"
# The verifier imports Init and FormalPia. It never links native programs.
COPY --from=builder /opt/lean/LICENSE* /opt/lean/
COPY --from=builder /opt/lean/bin/lean /opt/lean/bin/lean
COPY --from=builder /opt/lean/lib/lean/Init.* /opt/lean/lib/lean/libInit_shared.so /opt/lean/lib/lean/libleanshared*.so /opt/lean/lib/lean/
COPY --from=builder /opt/lean/lib/lean/Init /opt/lean/lib/lean/Init
COPY --from=builder /opt/verify/.lake/build/lib/lean /opt/verify/lib
ENV LEAN_PATH=/opt/verify/lib TRUESINCE_PREBUILT=1
COPY truesince LICENSE ./
COPY verifier ./verifier
COPY examples/returns ./examples/returns
WORKDIR /work
USER 10001:10001
ENTRYPOINT ["/opt/verify/truesince"]
