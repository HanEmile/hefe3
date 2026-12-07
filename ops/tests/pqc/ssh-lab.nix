{ hefe, ... }:

let
  pkgs = hefe.ops.nixos.demo01.config.nixpkgs.pkgs;
  inherit (pkgs) lib;

  # Dedicated expendable lab keys live in the store ONLY because this isolated
  # NixOS test can never contain production identities or secrets. No private
  # value is logged or reused by any host outside this synthetic topology.
  keys = pkgs.runCommand "pqc-ssh-synthetic-identities" {
    nativeBuildInputs = [ pkgs.openssh ];
  } ''
    mkdir -p "$out"
    for name in host wrong-host user wrong-user; do
      ${pkgs.openssh}/bin/ssh-keygen -q -t ed25519 -N "" \
        -C "pqc-synthetic-$name" -f "$out/$name"
    done
  '';

  common = { pkgs, lib, ... }: {
    virtualisation.vlans = [ 1 ];
    virtualisation.memorySize = 1024;
    virtualisation.cores = 2;
    documentation.nixos.enable = false;
    networking.firewall.enable = false;
    environment.systemPackages = with pkgs; [
      openssh
      gawk
      gnugrep
      tcpdump
      time
      procps
    ];
  };

  sshServer = { pkgs, lib, ... }: {
    imports = [ common ];
    services.openssh = {
      enable = true;
      hostKeys = [{
        type = "ed25519";
        path = "/etc/ssh/ssh_host_ed25519_key";
      }];
      settings = {
        PasswordAuthentication = false;
        KbdInteractiveAuthentication = false;
      };
    };
    users.users.root.openssh.authorizedKeys.keyFiles = [ "${keys}/user.pub" ];
    systemd.services.pqc-synthetic-host-key = {
      description = "install disposable lab host key before sshd";
      requiredBy = [ "sshd-keygen.service" ];
      before = [ "sshd-keygen.service" "sshd.service" ];
      serviceConfig.Type = "oneshot";
      script = ''
        install -m 0600 ${keys}/host /etc/ssh/ssh_host_ed25519_key
        install -m 0644 ${keys}/host.pub /etc/ssh/ssh_host_ed25519_key.pub
        touch /run/pqc-host-key-installed
      '';
    };
  };
in
pkgs.testers.nixosTest {
  name = "pqc-ssh-direct-and-proxyjump";

  nodes = {
    server = { pkgs, lib, ... }: {
      imports = [
        sshServer
        ../../modules/crypto-policy.nix
      ];
      networking.interfaces.eth1.ipv4.addresses = [{
        address = "192.168.1.2";
        prefixLength = 24;
      }];
      # Explicit candidate only. Host/user auth, host keys, and user keys are
      # independent of this KEX selection and stay unchanged.
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "ssh-kex-hybrid-v1";
    };

    jump = { ... }: {
      imports = [ sshServer ];
      networking.interfaces.eth1.ipv4.addresses = [{
        address = "192.168.1.3";
        prefixLength = 24;
      }];
    };

    client = { ... }: {
      imports = [ common ];
      networking.interfaces.eth1.ipv4.addresses = [{
        address = "192.168.1.1";
        prefixLength = 24;
      }];
      networking.hosts = {
        "192.168.1.2" = [ "server" ];
        "192.168.1.3" = [ "jump" ];
      };
    };
  };

  testScript = ''
    import re

    server.wait_for_file("/run/pqc-host-key-installed")
    jump.wait_for_file("/run/pqc-host-key-installed")
    server.wait_for_unit("sshd.service")
    jump.wait_for_unit("sshd.service")
    expected_host = server.succeed("cat ${keys}/host.pub")
    assert server.succeed("cat /etc/ssh/ssh_host_ed25519_key.pub") == expected_host, "server host identity differs from fixture"
    assert jump.succeed("cat /etc/ssh/ssh_host_ed25519_key.pub") == expected_host, "jump host identity differs from fixture"

    client.succeed(
        "mkdir -p /root/.ssh",
        "chmod 700 /root/.ssh",
        "cp ${keys}/user /root/.ssh/id_ed25519",
        "chmod 600 /root/.ssh/id_ed25519",
        "echo 'server,jump '$(cat ${keys}/host.pub) > /root/.ssh/known_hosts",
        "cp ${keys}/wrong-user /root/.ssh/wrong-user",
        "chmod 600 /root/.ssh/wrong-user",
    )

    opts = " ".join([
        "-vv",
        "-i /root/.ssh/id_ed25519",
        "-o IdentitiesOnly=yes",
        "-o BatchMode=yes",
        "-o StrictHostKeyChecking=yes",
        "-o UserKnownHostsFile=/root/.ssh/known_hosts",
        "-o ConnectTimeout=10",
    ])

    def selected(output):
        # Only sanitized algorithm evidence is printed, never key material.
        return "\n".join(
            line for line in output.splitlines()
            if "kex: algorithm:" in line
            or "kex: host key algorithm:" in line
            or "kex: cipher:" in line
            or "kex: MAC:" in line
            or "Authentications that can continue" in line
        )

    direct = client.succeed(f"ssh {opts} root@server true 2>&1")
    assert direct.count("kex: algorithm: mlkem768x25519-sha256") == 1, selected(direct)
    assert "kex: host key algorithm: ssh-ed25519" in direct, selected(direct)
    print("DIRECT-HYBRID\n" + selected(direct))

    proxy = client.succeed(f"ssh {opts} -J root@jump root@server true 2>&1")
    assert proxy.count("kex: algorithm: mlkem768x25519-sha256") == 2, selected(proxy)
    assert proxy.count("kex: host key algorithm: ssh-ed25519") == 2, selected(proxy)
    print("TWO-HOP-HYBRID\n" + selected(proxy))

    compatible = client.succeed(
        f"ssh {opts} -o KexAlgorithms=sntrup761x25519-sha512@openssh.com root@server true 2>&1"
    )
    assert "kex: algorithm: sntrup761x25519-sha512@openssh.com" in compatible, selected(compatible)

    classical = client.succeed(
        f"ssh {opts} -o KexAlgorithms=curve25519-sha256 root@server true 2>&1"
    )
    assert "kex: algorithm: curve25519-sha256" in classical, selected(classical)
    print("ALLOWED-CLASSICAL-EXCEPTION\n" + selected(classical))

    forbidden = client.execute(
        f"ssh {opts} -o KexAlgorithms=diffie-hellman-group-exchange-sha256 root@server true 2>&1"
    )
    assert forbidden[0] != 0, "forbidden finite-field-only client must not fall back"
    print("FORBIDDEN-KEX-REJECTED")

    client.succeed("cp /root/.ssh/known_hosts /root/.ssh/known_hosts.good")
    client.succeed(
        "echo 'server,jump '$(cat ${keys}/wrong-host.pub) > /root/.ssh/known_hosts"
    )
    wrong_host = client.execute(f"ssh {opts} root@server true 2>&1")
    assert wrong_host[0] != 0, "incorrect host key must fail independently"
    client.succeed("cp /root/.ssh/known_hosts.good /root/.ssh/known_hosts")

    wrong_user = client.execute(
        "ssh -vv -i /root/.ssh/wrong-user -o IdentitiesOnly=yes -o BatchMode=yes "
        "-o StrictHostKeyChecking=yes -o UserKnownHostsFile=/root/.ssh/known_hosts "
        "-o ConnectTimeout=10 root@server true 2>&1"
    )
    assert wrong_user[0] != 0, "wrong user key must fail independently"
    print("HOST-AND-USER-NEGATIVE-AUTH-PASSED")

    version = client.succeed("ssh -V 2>&1")
    assert "10.6" in version, version

    # Basic controlled-operation performance evidence. Captured TCP payload
    # byte counts are not claimed to be a cryptographic-message breakdown.
    client.succeed("tcpdump -i eth1 -w /tmp/pqc-hybrid.pcap 'tcp port 22' >/tmp/pqc-tcpdump.log 2>&1 &")
    client.succeed("sleep 1")
    client.succeed(
        "${pkgs.time}/bin/time -f 'elapsed_seconds=%e user_cpu=%U system_cpu=%S max_rss_kib=%M' "
        f"-o /tmp/pqc-hybrid.time ssh {opts} root@server true 2>&1"
    )
    client.succeed("sleep 1")
    client.succeed("pkill -INT -f '^tcpdump -i eth1 -w /tmp/pqc-hybrid.pcap'")
    client.succeed("sleep 1")
    timing = client.succeed("cat /tmp/pqc-hybrid.time")
    packets = client.succeed("tcpdump -nn -r /tmp/pqc-hybrid.pcap 2>/dev/null")
    lengths = [int(match.group(1)) for match in re.finditer(r"length\s+(\d+)", packets)]
    assert lengths, "expected captured SSH frames for evidence"
    print("SSH-LAB-FUNCTIONAL-PASS")
    print("SSH-LAB-PERF " + timing.strip())
    print(f"SSH-LAB-CAPTURE frames={len(lengths)} tcp_payload_bytes={sum(lengths)}")

    print("SSH-LAB-EVIDENCE-COMPLETE")
  '';
}
