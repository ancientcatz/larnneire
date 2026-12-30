FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt go mod download && go mod verify
COPY cmd/larnneire/*.go ./cmd/larnneire/
COPY LICENSE notices/pflag.txt /usr/local/share/doc/larnneire/
ARG JOBS=3
RUN go test -p "$JOBS" ./... && go build -p "$JOBS" -trimpath -o /usr/local/bin/larnneire ./cmd/larnneire
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/larnneire"]
CMD ["doctor"]
