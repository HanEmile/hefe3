{ hefe, config, pkgs, lib, unstable, ... }:

let
  # OpenCode 2; shared with the code VM, see ops/pkgs/opencode2. Builds via
  # upstream's own nix recipe shipped in the release tarball (nixpkgs still
  # ships v1: 26.05 at 1.15.10, unstable at 1.18.28). V1 config in
  # ~/.config/opencode is read unchanged/migrated by the v2 client; see
  # https://opencode.ai/v2/docs/migrate-v1/
  opencode = unstable.callPackage hefe.ops.pkgs.opencode2 { };

  # mpv 0.42.0 fixes the macOS 27 CoreAudio initialization failure and stale
  # hotplug-listener crash. Keep this update and its newer libplacebo local to
  # mpv rather than changing the rest of the nixos-unstable package set.
  mpvPkgs = unstable.extend (final: prev: {
    libplacebo = prev.libplacebo.overrideAttrs (old: rec {
      version = "7.387.0";
      src = prev.fetchFromGitLab {
        domain = "code.videolan.org";
        owner = "videolan";
        repo = "libplacebo";
        tag = "v${version}";
        hash = "sha256-PYi21y7uAZUsbn9nqn4ZP8QB9iQ9pRvnIKdOtG0WeIw=";
      };
    });

    mpv-unwrapped = prev.mpv-unwrapped.overrideAttrs (old: rec {
      version = "0.42.0";
      src = prev.fetchFromGitHub {
        owner = "mpv-player";
        repo = "mpv";
        tag = "v${version}";
        hash = "sha256-kOVHFAuwGpV+Zz04FnzvjPq2tmEpvSDkHWUXoinEeSQ=";
      };

      # Keep in sync with the 0.42.0 expression in nixpkgs: the configuration
      # string format changed, and libcurl is now an explicit feature.
      postPatch = prev.lib.concatStringsSep "\n" [
        ''
          substituteInPlace meson.build \
            --replace-fail "conf_data.set_quoted('CONFIGURATION', meson.build_options().strip().replace('\\\\', '\\\\\\\\'))" \
                           "conf_data.set_quoted('CONFIGURATION', '<omitted>')"
        ''
        ''
          pushd TOOLS
          mv mpv_identify.sh mpv_identify
          patchShebangs *.py *.sh
          mv mpv_identify mpv_identify.sh
          popd
        ''
      ];
      mesonFlags = old.mesonFlags ++ [ (prev.lib.mesonEnable "libcurl" true) ];
      buildInputs = old.buildInputs ++ [ prev.curl ];
    });

    mpv = prev.mpv.override { mpv-unwrapped = final.mpv-unwrapped; };
  });
in
{
  home = {
    # The state version is required and should stay at the version you
    # originally installed.
    stateVersion = "22.11";
    username = "emile";
    homeDirectory = "/Users/emile";
  };

  # Spotlight (and thus Raycast/Launchpad) does not index symlinked .app
  # bundles, which is what linkApps (the HM default for stateVersion < 25.11)
  # puts in ~/Applications/Home Manager Apps. copyApps instead places real
  # APFS copies there, which get indexed -> `moonlight-qt` becomes findable.
  targets.darwin = {
    linkApps.enable = false;
    copyApps.enable = true;
  };

  programs = {
    # let home-manager install and manage itself
    home-manager.enable = true;

    direnv = {
      enable = true;
      nix-direnv.enable = true;
    };

    fzf = {
      enable = true;
      enableZshIntegration = true;
    };

    git = {
      signing.key = "${config.home.homeDirectory}/.ssh/ed25519.pub";
      signing.signByDefault = true;
      settings.gpg.format = "ssh";
    };

    htop = {
      enable = true;
      settings.show_program_with_path = true;
    };

    # tmux, managed through home-manager. Replaces the previous
    # hand-maintained ~/.tmux.conf (backed up to ~/.tmux.conf.pre-hm when
    # HM's config landed) and mostly exists to host irssi with its
    # left (adv_windowlist) / right (nicklist) sidebar panes, see
    # ~/.irssi/scripts/autorun.
    tmux = {
      enable = true;
      sensibleOnTop = true;

      baseIndex = 1; # 0 is too far from ` ;)
      historyLimit = 100000;
      keyMode = "vi";
      # prefix hjkl moves between panes, prefix HJKL resizes by 5
      customPaneNavigationAndResize = true;
      mouse = true;
      focusEvents = true;
      escapeTime = 0;
      # tmux-256color + RGB: sane scrolling/truecolor under kitty; the
      # terminfo ships with macOS' ncurses (checked with infocmp)
      terminal = "tmux-256color";

      extraConfig = ''
        # advertise truecolor when the outer terminal is kitty
        set -as terminal-features ',xterm-kitty:RGB'

        # sync copy-mode selections with the macOS clipboard (OSC 52)
        set -s set-clipboard on

        # window titles
        setw -g automatic-rename on
        set -g set-titles on
        set -g renumber-windows on

        # --- scrolling -------------------------------------------------
        # selecting with the mouse used to yank you out of copy-mode the
        # moment the button was released; now it just copies and stays
        unbind -T copy-mode-vi MouseDragEnd1Pane
        bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-selection-no-clear
        # scroll two lines per wheel tick instead of feeling jumpy
        bind -T copy-mode-vi WheelUpPane   send-keys -N2 -X scroll-up
        bind -T copy-mode-vi WheelDownPane send-keys -N2 -X scroll-down

        # splits open in the current pane's working directory
        bind v split-window -h -c "#{pane_current_path}"
        bind s split-window -v -c "#{pane_current_path}"

        # Alt-(h|j|k|l) with and without the prefix for pane navigation
        # (kitty only passes the right Option key as Meta on macOS)
        bind -r M-j resize-pane -D
        bind -r M-k resize-pane -U
        bind -r M-h resize-pane -L
        bind -r M-l resize-pane -R
        bind -n M-h select-pane -L
        bind -n M-j select-pane -D
        bind -n M-k select-pane -U
        bind -n M-l select-pane -R
        bind -n M-Left select-pane -L
        bind -n M-Right select-pane -R
        bind -n M-Up select-pane -U
        bind -n M-Down select-pane -D

        # shift-arrow to switch windows without the prefix
        bind -n S-Left  previous-window
        bind -n S-Right next-window

        # reload config
        bind r source-file ~/.config/tmux/tmux.conf
      '';
    };

    eza.enableZshIntegration = true;

    zsh = {
      enable = true;
      enableCompletion = true;
      autocd = true;
      autosuggestion.enable = true;
      history.append = true;
      # syntaxHighlighting.enable = true;
      shellAliases = import ./aliases.nix;
      # autosuggestions.enable = true;
      # enableAutosuggestions = true;

      oh-my-zsh = {
        enable = true;
        plugins = [
          "git"
          "web-search"
          "urltools"
          "fzf"
        ];
      };

      # defaultKeymap = "viins";

      # This has to be added, so we can ssh into the host using deploy-rs and
      # access the `nix-store` stuff
      envExtra = ''
        if [ -e '/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh' ]; then
          . '/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh'
        fi
      '';

      profileExtra = ''
        # Added by OrbStack: command-line tools and integration
        source ~/.orbstack/shell/init.zsh 2>/dev/null || :
      '';

      initContent = lib.mkOrder 550 ''
        ${builtins.readFile ./session_variables.zsh}

        eval "$(direnv hook zsh)"

        setopt autocd 		# cd without needing to use the cd command

        # history related
        setopt INC_APPEND_HISTORY # append history directly, not when closing the shell
        setopt SHARE_HISTORY
        setopt AUTO_PUSHD
      '';
    };

    kitty = {
      enable = true;

      font = {
        name = "'Berkeley Mono'";
        size = 13;
      };

      shellIntegration.enableZshIntegration = true;

      settings = {
        disable_ligatures = "never";
        close_on_child_death = "yes";

        tab_bar_edge = "top";
        tab_bar_style = "slant";
        tab_bar_min_tabs = 1;
        tab_title_template = "{index} {title.replace('emile', 'e')}";

        editor = "/Users/emile/.nix-profile/bin/hx";

        macos_option_as_alt = "right";
        # macos_option_as_alt = "none";
        
        macos_quit_when_last_window_closed = "yes";

        kitty_mod = "ctrl+shift";

        allow_remote_control = "yes";
      };

      keybindings = {
        "cmd+enter" = "launch --cwd=current --location=split";
        "cmd+shift+enter" = "launch --cwd=current --location=hsplit";

        "cmd+shift+h" = "move_window left";
        "cmd+shift+j" = "move_window down";
        "cmd+shift+k" = "move_window up";
        "cmd+shift+l" = "move_window right";

        "command+j" = "kitten pass_keys.py neighboring_window bottom command+j";
        "command+k" = "kitten pass_keys.py neighboring_window top    command+k";
        "command+h" = "kitten pass_keys.py neighboring_window left   command+h";
        "command+l" = "kitten pass_keys.py neighboring_window right  command+l";
        "command+b" = "combine : clear_terminal scroll active : send_text normal,application \x0c";
      };

      environment = { };
    };
  };

  home.packages = with pkgs; [

    # terminal
    coreutils
    mktemp
    rlwrap

    # filesystem
    fd
    eza
    tree
    ripgrep
    entr

    # filesystem size analysis
    # broot
    dust

    # viewing stuff
    jq
    bat
    graphviz
    fzf

    # system resource analysis
    htop

    # getting stuff from a to b
    rsync
    lftp
    aria2

    # unpacking stuff
    p7zip
    binwalk

    # file manipulation
    imagemagick
    ffmpeg
    exiftool
    mpvPkgs.mpv
    # Moonlight game-streaming client (pairs with Sunshine on lernaeus).
    # Declarative replacement for the former `brew install --cask moonlight`.
    unstable.moonlight-qt

    # photo (darktable fork)
    (pkgs.callPackage hefe.ops.pkgs.ansel { })

    # VCS
    tig

    # nix related tools
    nixos-rebuild
    ragenix # agenix
    npins

    # Now clue why this isn't working, when rebuilding and switching to caladan, I'm still on version 0.3.1
    #
    # ; nix-build -A ops.darwin.caladan.switch && ./result/bin/switch
    # ; npins -V
    # npins 0.3.1
    # 
    # (pkgs.npins.overrideAttrs (finalAttrs: prevAttrs:
    #   let
    #     version = "0.5.0";
    #   in {
    #     inherit version;
    #     src = fetchFromGitHub {
    #       owner = "andir";
    #       repo = "npins";
    #       tag = version;
    #       sha256 = "sha256-PPk9Ve1pM3X7NfGeGb8Jiq4YDEwAjErP4xzGwLaakTU=";
    #     };
    #   }
    # ))

    # editor
    helix

    ## formatter
    # nixfmt-rfc-style # official formatter for nix code
    nixfmt

    ## language server
    # nodePackages_latest.typescript-language-server # js / typescript
    nil # nix
    nixd # nix
    # nodePackages.yaml-language-server # yaml
    python313Packages.python-lsp-server # python
    marksman # markdown lsp

    # binary

    # network
    curl
    wireguard-tools
    tailscale
    lulu

    # rss
    # yarr

    # go
    go
    gotools
    gopls
    golangci-lint
    golangci-lint-langserver # golang

    # c
    cmake
    pkg-config

    # ocaml
    ocaml
    ocamlPackages.utop
    ocamlPackages.odoc
    ocamlPackages.fmt
    ocamlPackages.ocaml-lsp

    # iot hack
    minicom

    # SDL2

    # qemu tooling
    qemu
    # sphinx # docs
    # virt-manager

    # lisp
    sbcl

    # infrastructure as code
    # terraform

    portmidi

    tiny # irc

    # python313 (yes, I use requests a lot and can't bother creating a new nix-shell for each time
    # I need it), btw.: a minimal shell would look like this:
    #
    # { pkgs ? import <nixpkgs> {} }:
    # pkgs.mkShell {
    #   buildInputs = [
    #     (pkgs.python3.withPackages (p: with p; [ requests]))
    #   ];
    # }
    (pkgs.python313.withPackages (
      ps: with ps; [
        requests
        z3-solver
      ]
    ))

    # z3 # theorem prover

    # taskwarrior3

    # rust
    cargo
    rust-analyzer

    # vms
    # utm

    # discovery tools
    nmap
    ffuf

    # typesetting
    # typst

    # crypto
    age
    # gnupg

    # java
    # jre_minimal

    # getting out of networks
    # iodine

    # reversing
    ghidra
    # local build with the full plugin set (nixpkgs' meson build lacks the
    # uxn arch plugin, see //ops/pkgs/radare2/package.nix)
    hefe.ops.pkgs.radare2
    (pkgs.callPackage hefe.ops.pkgs.gef { })

    # file sync
    syncthing
    # git-annex

    # irc
    # senpai config in /Users/emile/Library/Application Support/senpai
    (pkgs.callPackage hefe.ops.pkgs.senpai { })

    # nntp
    (pkgs.callPackage hefe.ops.pkgs.slrn { })
    (pkgs.callPackage hefe.ops.pkgs.nntpc { })
    (pkgs.callPackage hefe.ops.pkgs.nntpd { })

    # games
    # Official Mojang launcher. Its core self-updates under
    # ~/Library/Application Support/minecraft, outside the app bundle.
    (pkgs.callPackage (hefe.path + "/ops/pkgs/minecraft-client/package.nix") { })
    # irssi config in ~/.irssi/config (kept out of the repo: it carries the
    # soju bouncer password)
    irssi
    # weechat config in ~/.config/weechat (kept out of the repo: it carries
    # the soju bouncer password)
    weechat

    # zed-editor # editor
    # (zed-editor.overrideAttrs (oldAttrs: {
    #   dontStrip = true;
    #   noAuditTmpdir = true;
    # }))

    # ai
    # gemini-cli
    # codex
    claude-code
    opencode

    package-version-server

    hefe.ops.pkgs.uxn2

    # (uxn.overrideAttrs (oldAtrrs: {
    #   version = "main";
    #   src = /Users/emile/src/sr.ht/rabbits/uxn2;
    #   outputs = [ "out" ];
    #   postPatch = "";
    #   buildPhase = ''
    #     mkdir -p $out
    #     make PREFIX="$out" install

    #     echo "==="

    #     echo "# Creating drifblim rom from source"
    #     ls -l $out/bin
    #     cat etc/utils/drifblim.rom.txt \
    #       | $out/bin/uxn2 etc/utils/xh.rom \
    #       > $out/bin/drifblim.rom
    #   '';
    #   installPhase = ''
    #     echo ">>> INSTALL <<<"
    #   '';
    #   fixupPhase = "";
    # }))

    # Logseq ships with a deprecated Electron version by default
    # logseq

    # custom
    # libc-database

    # blender

    # rustdesk

    # ] ++ lib.optionals stdenv.isDarwin [
  ];
}
