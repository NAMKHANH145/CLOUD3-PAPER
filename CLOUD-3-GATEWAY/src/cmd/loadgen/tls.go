package main

import (
	"crypto/tls"
	"crypto/x509"
	"os"
)

func tlsConfig(caPath string) *tls.Config {
	pem, err := os.ReadFile(caPath)
	if err != nil {
		panic(err)
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(pem) {
		panic("bad CA bundle")
	}
	return &tls.Config{RootCAs: pool, MinVersion: tls.VersionTLS12}
}
