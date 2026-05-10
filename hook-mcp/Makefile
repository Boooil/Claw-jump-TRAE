.PHONY: all build test clean cross-compile

all: build

build:
	go build -ldflags="-s -w" -o bin/hook-mcp-server ./cmd/server/

build-race:
	go build -race -o bin/hook-mcp-server ./cmd/server/

test:
	go test -v -count=1 ./internal/...

test-race:
	go test -race -v -count=1 ./internal/...

bench:
	go test -bench=. -benchmem ./internal/...

cross-compile:
	GOOS=windows GOARCH=amd64 go build -ldflags="-s -w" -o bin/hook-mcp-server-windows-amd64.exe ./cmd/server/
	GOOS=darwin  GOARCH=amd64 go build -ldflags="-s -w" -o bin/hook-mcp-server-darwin-amd64      ./cmd/server/
	GOOS=darwin  GOARCH=arm64 go build -ldflags="-s -w" -o bin/hook-mcp-server-darwin-arm64       ./cmd/server/
	GOOS=linux   GOARCH=amd64 go build -ldflags="-s -w" -o bin/hook-mcp-server-linux-amd64        ./cmd/server/
	GOOS=linux   GOARCH=arm64 go build -ldflags="-s -w" -o bin/hook-mcp-server-linux-arm64         ./cmd/server/

clean:
	rm -rf bin/

size:
	ls -lh bin/

coverage:
	go test -coverprofile=coverage.out ./internal/...
	go tool cover -func=coverage.out
