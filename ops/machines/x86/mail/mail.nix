{ config, ... }:

let
  release = "nixos-26.11";
in {
  imports = [
    (builtins.fetchTarball {
      url = "https://gitlab.com/simple-nixos-mailserver/nixos-mailserver/-/archive/${release}/nixos-mailserver-${release}.tar.gz";
      sha256 = "00h7crk5c651ih2vhvbp8kbil05akkkp2jg33ddykciagli97nxf";
    })
  ];

  # nixos-mailserver 26.11 no longer provisions its own resolver. Keep the
  # existing local recursive, caching and DNSSEC-validating kresd setup.
  networking.nameservers = [ "127.0.0.1" ];
  services.kresd.enable = true;

  mailserver = {
    enable = true;
    fqdn = "mail.emile.space";
    domains = [ "emile.space" ];

    # A list of all login accounts. To create the password hashes, use
    # nix run nixpkgs.apacheHttpd -c htpasswd -nbB "" "super secret password" | cut -d: -f2
    accounts = {
        "mail@emile.space" = {
            # nix-shell -p mkpasswd --run 'mkpasswd -sm bcrypt'
            hashedPassword = "$2b$05$PlAPjtM6u6f/VKRDiQTnceJusqbEM9pjuRN34eEcw.nvBaZSa/yxa";

            aliases = ["@emile.space"];
        };
    };

    # The local kresd resolver above avoids public/DHCP-provided resolvers,
    # which are blocked by Spamhaus/URIBL/DNSWL and impair rspamd blocklists.

    # Cert comes from the ACME cert declared in ./default.nix
    # (security.acme.certs."mail.emile.space"); nginx on this host serves
    # the http-01 challenges.
    x509.useACMEHost = "mail.emile.space";

    # Enable IMAP, POP3, submission and ManageSieve, including their
    # implicit-TLS listeners.
    listeners = {
      imap.enable = true;
      imaps.enable = true;
      pop3.enable = true;
      pop3s.enable = true;
      submission.enable = true;
      submissions.enable = true;
      manageSieve.enable = true;
    };

    virusScanning = false;

    # reporting
    dmarcReporting.enable = true;
    tlsrpt.enable = true;

    # abuse
    systemContact = "postmaster@emile.space";

    # https://nixos-mailserver.readthedocs.io/en/latest/migrations.html
    # stateVersion 5 directly: the 26.05 sieve migration (migration-05,
    # moving ManageSieve scripts from /var/sieve into the mail homes)
    # is vacuous here - /var/sieve on mail is empty (verified 2026-10-15),
    # so there is nothing to move. Migrations #2/#4 are LDAP-only.
    stateVersion = 5;
  };
}
