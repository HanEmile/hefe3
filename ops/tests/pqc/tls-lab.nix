{ hefe, ... }:

let
  pkgs = hefe.ops.nixos.naraj.config.nixpkgs.pkgs;
  inherit (pkgs) lib;
  nginxOpenssl = (lib.head (builtins.filter (package: (package.pname or "") == "openssl") pkgs.nginx.buildInputs)).bin;

  # Synthetic-only CA and RSA leaves. Their private components are deliberately
  # expendable lab fixtures and never come from the fleet's trust stores.
  certs = pkgs.runCommand "pqc-tls-synthetic-trust" {
    nativeBuildInputs = [ pkgs.openssl ];
  } ''
    mkdir -p "$out"
    ca_dir=$(mktemp -d)
    for prefix in /CN=pqc-test-ca /CN=pqc-test-wrong-ca; do
      openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
        -keyout "$ca_dir/$prefix.key" -out "$ca_dir/$prefix.crt" -subj "$prefix"
    done
    cp "$ca_dir//CN=pqc-test-ca.crt" "$out/ca.crt"
    cp "$ca_dir//CN=pqc-test-wrong-ca.crt" "$out/wrong-ca.crt"

    issue() {
      name=$1
      names=$2
      openssl req -newkey rsa:2048 -nodes \
        -keyout "$out/$name.key" -out "$out/$name.csr" \
        -subj /CN="$name" -addext "subjectAltName=$names"
      openssl x509 -req -days 1 -in "$out/$name.csr" \
        -CA "$ca_dir//CN=pqc-test-ca.crt" -CAkey "$ca_dir//CN=pqc-test-ca.key" \
        -CAcreateserial -out "$out/$name.crt" \
        -extfile <(printf 'subjectAltName=%s\n' "$names")
    }

    issue one.test 'DNS:one.test,DNS:stream.test'
    cp "$out/one.test.key" "$out/renew.key"
    cp "$out/one.test.csr" "$out/renew.csr"
    openssl x509 -req -days 1 -in "$out/renew.csr" \
      -CA "$ca_dir//CN=pqc-test-ca.crt" -CAkey "$ca_dir//CN=pqc-test-ca.key" \
      -CAcreateserial -out "$out/renew.crt" \
      -extfile <(printf 'subjectAltName=DNS:one.test,DNS:stream.test\n')
    issue sibling.test 'DNS:sibling.test'
  '';

  common = { pkgs, ... }: {
    virtualisation.vlans = [ 1 ];
    virtualisation.memorySize = 1024;
    virtualisation.cores = 2;
    documentation.nixos.enable = false;
    networking.firewall.enable = false;
    environment.systemPackages = with pkgs; [
      curl
      gawk
      gnugrep
      nginxOpenssl
      time
      netcat-gnu
    ];
  };
in
pkgs.testers.nixosTest {
  name = "pqc-nginx-openssl-http-and-stream";

  nodes = {
    server = { ... }: {
      imports = [
        common
        ../../modules/crypto-policy.nix
      ];
      networking.interfaces.eth1.ipv4.addresses = [{
        address = "192.168.1.2";
        prefixLength = 24;
      }];
      environment.systemPackages = [ pkgs.nginx ];

      services.nginx = {
        enable = true;
        recommendedTlsSettings = true;
        appendHttpConfig = ''
          log_format pqc '$ssl_curve|$ssl_session_reused|$ssl_sigalg|$ssl_protocol|$server_name';
          access_log /var/log/nginx/pqc.log pqc;
        '';
        virtualHosts = {
          "one.test" = {
            addSSL = true;
            sslCertificate = "/var/lib/pqc-tls/one.crt";
            sslCertificateKey = "/var/lib/pqc-tls/one.key";
            locations."/".return = "200 one";
          };
          "sibling.test" = {
            addSSL = true;
            sslCertificate = "/var/lib/pqc-tls/sibling.test.crt";
            sslCertificateKey = "/var/lib/pqc-tls/sibling.test.key";
            locations."/".return = "200 sibling";
          };
        };
        streamConfig = ''
          log_format pqc_stream '$ssl_curve|$ssl_session_reused|$ssl_protocol';
          access_log /var/log/nginx/pqc-stream.log pqc_stream;
          upstream synthetic_stream {
            server 127.0.0.1:18080;
          }
          server {
            listen 6697 ssl;
            ssl_certificate /var/lib/pqc-tls/one.crt;
            ssl_certificate_key /var/lib/pqc-tls/one.key;
            proxy_pass synthetic_stream;
          }
        '';
      };

      systemd.services.pqc-stream-upstream = {
        description = "synthetic loopback HTTP upstream for stream tests";
        wantedBy = [ "nginx.service" ];
        before = [ "nginx.service" ];
        serviceConfig.ExecStart = "${pkgs.python3}/bin/python3 -m http.server 18080 --bind 127.0.0.1";
      };

      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.http = {
        enable = true;
        virtualHost = "one.test";
      };
      cryptoPolicy.nginx.stream.enable = true;

      systemd.services.pqc-synthetic-certificates = {
        description = "install only disposable TLS fixtures before nginx";
        requiredBy = [ "nginx.service" ];
        before = [ "nginx.service" ];
        serviceConfig.Type = "oneshot";
        script = ''
          mkdir -p /var/lib/pqc-tls
          install -o root -g nginx -m 0640 ${certs}/one.test.key /var/lib/pqc-tls/one.key
          install -m 0644 ${certs}/one.test.crt /var/lib/pqc-tls/one.crt
          install -o root -g nginx -m 0640 ${certs}/sibling.test.key /var/lib/pqc-tls/sibling.test.key
          install -m 0644 ${certs}/sibling.test.crt /var/lib/pqc-tls/sibling.test.crt
          chown root:nginx /var/lib/pqc-tls
          chmod 0750 /var/lib/pqc-tls
          touch /run/pqc-tls-installed
        '';
      };
    };

    client = { ... }: {
      imports = [ common ];
      networking.interfaces.eth1.ipv4.addresses = [{
        address = "192.168.1.1";
        prefixLength = 24;
      }];
      networking.hosts = {
        "192.168.1.2" = [ "one.test" "sibling.test" "stream.test" ];
      };
    };
  };

  testScript = ''
    import re

    server.wait_for_file("/run/pqc-tls-installed")
    server.wait_for_unit("nginx.service")
    for hostname in ("one.test", "sibling.test", "stream.test"):
        client.wait_for_unit("network-addresses-eth1.service")
    server.succeed("nginx -t")

    ca = "${certs}/ca.crt"
    wrong_ca = "${certs}/wrong-ca.crt"
    curl_base = "curl --fail --silent --show-error --cacert " + ca

    response = client.succeed(curl_base + " https://one.test/")
    assert response.strip() == "one", response
    line = server.succeed("tail -n 1 /var/log/nginx/pqc.log")
    parts = line.strip().split("|")
    assert parts[0] == "X25519MLKEM768", line
    assert parts[1] == ".", "first curl must be fresh: " + line
    assert parts[3] == "TLSv1.3", line
    print("HTTP-FRESH-HYBRID " + line)

    sibling = client.succeed(curl_base + " https://sibling.test/")
    assert sibling.strip() == "sibling", sibling
    sibling_line = server.succeed("tail -n 1 /var/log/nginx/pqc.log")
    assert "sibling.test" in sibling_line, sibling_line
    assert sibling_line.startswith("X25519MLKEM768|"), sibling_line

    bad_ca = client.execute("curl --fail --silent --show-error --cacert "
        + wrong_ca + " https://one.test/")
    assert bad_ca[0] != 0, "wrong CA must fail authentication"

    bad_host = client.execute(curl_base + " --resolve wrong.test:443:192.168.1.2 https://wrong.test/")
    assert bad_host[0] != 0, "wrong hostname must fail authentication"

    bad_group = client.execute(curl_base + " --curves P-521 https://one.test/")
    assert bad_group[0] != 0, "unsupported group must fail without silent fallback"

    classical = client.execute(curl_base + " --curves P-256 https://one.test/")
    if classical[0] != 0:
        print(server.succeed("tail -n 40 /var/log/nginx/error.log"))
    assert classical[0] == 0, classical[1]
    classical_line = server.succeed("tail -n 1 /var/log/nginx/pqc.log")
    assert classical_line.startswith(("P-256|", "prime256v1|")), classical_line
    print("ALLOWED-CLASSICAL-GROUP-EXCEPTION " + classical_line)

    stream_common = (
        "openssl s_client -connect stream.test:6697 -servername stream.test "
        "-CAfile " + ca + " -verify_hostname stream.test -verify_return_error "
    )
    stream = client.succeed(stream_common + "-groups X25519MLKEM768 </dev/null 2>&1")
    stream_line = server.succeed("tail -n 1 /var/log/nginx/pqc-stream.log")
    assert stream_line.startswith("X25519MLKEM768|."), stream_line
    negotiated = [line for line in stream.splitlines() if line.startswith("Negotiated TLS1.3 group:")]
    print("STREAM-FRESH-HYBRID " + stream_line + "\n" + "\n".join(negotiated))

    stream_bad_group = client.execute(stream_common + "-groups P-521 </dev/null 2>&1")
    assert stream_bad_group[0] != 0, "unsupported stream group must fail"
    stream_bad_name = client.execute(
        "openssl s_client -connect stream.test:6697 -servername stream.test "
        "-CAfile " + ca + " -verify_hostname wrong.test -verify_return_error </dev/null 2>&1"
    )
    assert stream_bad_name[0] != 0, "stream wrong hostname must fail"

    resumed = client.succeed(stream_common + "-groups X25519MLKEM768 -reconnect </dev/null 2>&1")
    assert "New, TLSv1.3" in resumed, resumed
    assert "Reused, TLSv1.3" not in resumed, resumed
    stream_lines = server.succeed("cat /var/log/nginx/pqc-stream.log")
    assert "|r|" not in stream_lines, "unexpected resumed stream session record"
    print("STREAM-RESUMPTION-NOT-USED new_full_handshakes="
        + str(resumed.count("New, TLSv1.3")) + " reused=0")

    server.succeed(
        "${nginxOpenssl}/bin/openssl s_server -accept 8443 -trace -tls1_3 "
        "-serverpref -groups X25519MLKEM768/X25519 "
        "-cert /var/lib/pqc-tls/one.crt -key /var/lib/pqc-tls/one.key "
        "-www -naccept 1 >/tmp/pqc-hrr-server.log 2>&1 &"
    )
    server.succeed("sleep 1")
    baseline = client.execute(
        "openssl s_client -connect 192.168.1.2:8443 -servername one.test "
        "-CAfile " + ca + " -verify_hostname one.test -verify_return_error "
        "-tls1_3 -groups X25519MLKEM768 -trace -state </dev/null 2>&1"
    )
    if baseline[0] != 0:
        print(server.succeed("cat /tmp/pqc-hrr-server.log"))
    assert baseline[0] == 0, baseline[1]
    print("TLS-SERVER-BASIC-HYBRID-HANDSHAKE-PASS")

    # The one-shot baseline listener has exited; start a fresh one for the
    # independent HRR case instead of sharing a connection or session state.
    server.succeed(
        "${nginxOpenssl}/bin/openssl s_server -accept 8443 -trace -tls1_3 "
        "-serverpref -groups X25519MLKEM768/X25519 "
        "-cert /var/lib/pqc-tls/one.crt -key /var/lib/pqc-tls/one.key "
        "-www -naccept 1 >/tmp/pqc-hrr-retry-server.log 2>&1 &"
    )
    server.succeed("sleep 1")
    hrr = client.execute(
        "openssl s_client -connect 192.168.1.2:8443 -servername one.test "
        "-CAfile " + ca + " -verify_hostname one.test -verify_return_error "
        "-tls1_3 -groups '*X25519:X25519MLKEM768' -trace -state </dev/null 2>&1"
    )
    retry_server_log = server.succeed("cat /tmp/pqc-hrr-retry-server.log")
    message_types = lambda output: re.findall(r"(?m)^\s{4}([A-Za-z]+), Length=", output)
    print("HRR-CLIENT-MESSAGE-TYPES " + repr(message_types(hrr[1])))
    print("HRR-SERVER-MESSAGE-TYPES " + repr(message_types(retry_server_log)))
    print("HRR-FINAL-STATE " + repr([
        line for line in hrr[1].splitlines()
        if "Negotiated TLS1.3 group:" in line or "Verify return code:" in line
    ]))
    hrr_randoms = re.findall(r"gmt_unix_time=0x[0-9A-Fa-f]+", hrr[1])
    print("HRR-SERVER-RANDOMS " + repr(hrr_randoms))
    print("HRR-RANDOM-SENTINEL-PRESENT " + repr("0xcf21ad74" in hrr[1].lower()))
    if hrr[0] != 0:
        print(retry_server_log)
    assert hrr[0] == 0, "HRR handshake must complete: " + hrr[1]
    assert hrr[1].count("ClientHello, Length=") == 2, "expected two ClientHello messages"
    # This OpenSSL trace renders HRR as ServerHello. Authenticate it by the
    # RFC 8446 sentinel and hybrid selection rather than a formatter label.
    first_server_response = hrr[1].split("Sent TLS Record", 2)[1]
    assert "gmt_unix_time=0xCF21AD74" in first_server_response, "missing HRR sentinel prefix"
    assert ("random_bytes (len=28): E59A6111BE1D8C021E65B891C2A211167ABB8C5E079E09E2C8A8339C"
        in first_server_response), "missing complete RFC 8446 HRR random"
    assert "NamedGroup: X25519MLKEM768" in first_server_response, "HRR did not select hybrid"
    assert "Negotiated TLS1.3 group: X25519MLKEM768" in hrr[1], "final group must be hybrid"
    assert "Verify return code: 0 (ok)" in hrr[1], "certificate authentication must pass"
    print("TLS-HRR-OBSERVED two_client_hellos=2 final_group=X25519MLKEM768 certificate_auth=pass")

    # Capture handshake-message sizes and CPU/wall time without printing keys.
    timing = client.succeed(
        "${pkgs.time}/bin/time -f 'elapsed_seconds=%e user_cpu=%U system_cpu=%S max_rss_kib=%M' "
        + stream_common + "-groups X25519MLKEM768 -msg -state </dev/null 2>&1"
    )
    sent = sum(
        int(size, 16)
        for size in re.findall(r">>>[^\n]*Handshake \[length\s+([0-9a-fA-F]+)\]", timing)
    )
    received = sum(
        int(size, 16)
        for size in re.findall(r"<<<[^\n]*Handshake \[length\s+([0-9a-fA-F]+)\]", timing)
    )
    assert sent > 0 and received > 0, "expected parsed TLS handshake-message lengths"
    timing_metrics = re.search(
        r"elapsed_seconds=.*user_cpu=.*system_cpu=.*max_rss_kib=.*", timing
    )
    assert timing_metrics, timing
    chain_bytes = int(client.succeed("cat ${certs}/ca.crt ${certs}/one.test.crt | wc -c"))
    print(f"TLS-LAB-PERF {timing_metrics.group(0)}")
    print(f"TLS-LAB-HANDSHAKE sent_message_bytes={sent} received_message_bytes={received} chain_text_bytes={chain_bytes}")

    # Renewal/reload: same synthetic CA, a separately issued leaf, hybrid KEX
    # untouched. The CA/public authentication path is independently verified.
    before = server.succeed(
        "openssl x509 -fingerprint -sha256 -noout -in /var/lib/pqc-tls/one.crt"
    )
    server.succeed(
        "install -o root -g nginx -m 0640 ${certs}/renew.key /var/lib/pqc-tls/one.key",
        "install -m 0644 ${certs}/renew.crt /var/lib/pqc-tls/one.crt",
        "systemctl reload nginx.service",
    )
    after = server.succeed(
        "openssl x509 -fingerprint -sha256 -noout -in /var/lib/pqc-tls/one.crt"
    )
    assert before != after, "test certificate renewal did not change the leaf"
    renewed = client.succeed(curl_base + " https://one.test/")
    assert renewed.strip() == "one", renewed
    print("TLS-RENEWAL-RELOAD-PASS")

    # Force a real invalid-config reload failure, then restore and prove fresh
    # hybrid service afterwards. This must never be hidden behind `|| true`.
    server.succeed(
        "cp /var/lib/pqc-tls/one.key /var/lib/pqc-tls/one.key.good",
        "cp /var/lib/pqc-tls/one.crt /var/lib/pqc-tls/one.crt.good",
    )
    try:
        failed = server.execute(
            "printf 'not-a-private-key\\n' > /var/lib/pqc-tls/one.key; "
            "systemctl reload nginx.service"
        )
        assert failed[0] != 0, "invalid renewal content must make reload fail visibly"
        print("TLS-RELOAD-FAILURE-VISIBLE")
    finally:
        server.succeed(
            "cp /var/lib/pqc-tls/one.key.good /var/lib/pqc-tls/one.key",
            "cp /var/lib/pqc-tls/one.crt.good /var/lib/pqc-tls/one.crt",
            "systemctl reload nginx.service",
        )
    restored = client.succeed(curl_base + " https://one.test/")
    assert restored.strip() == "one", restored
    final_line = server.succeed("tail -n 1 /var/log/nginx/pqc.log")
    assert final_line.startswith("X25519MLKEM768|."), final_line
    print("TLS-LAB-RESTORE-PASS")
    print("TLS-LAB-EVIDENCE-COMPLETE")
  '';
}
