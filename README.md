# Orthanc

**The Foundry CLI built for AI coding agents.**

Orthanc is one Rust binary for Palantir Foundry. Every command can return one structured JSON envelope (`--agent`), and every command that changes Foundry prints the exact request as a plan and sends nothing until you add `--apply`. That gives an agent, or the person supervising it, a safe loop: read, plan, review, apply, read back.

[orthanc.sh](https://orthanc.sh) · [Compare vs MCP & pltr-cli](https://orthanc.sh/vs/) · [Docs](https://orthanc.sh/docs/) · [Security & credentials](https://orthanc.sh/security/) · [Changelog](https://orthanc.sh/changelog/) · [claude-foundry](https://github.com/zaycruz/claude-foundry), the Claude Code plugin built on Orthanc

Orthanc is proprietary software distributed as compiled binaries. This repository does not contain or license the Rust source code.

## Quickstart

1. Install (macOS on Apple Silicon or Intel, Linux x86_64). The installer checks the archive against its SHA-256 and installs to `~/.local/bin`:

   ```bash
   curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | sh
   export PATH="$HOME/.local/bin:$PATH"
   ```

2. Connect to Foundry. `orthanc onboarding` asks for a profile name and your Foundry host, then stores the token once in the OS credential store. The installer runs it for you in an interactive terminal.

   ```bash
   orthanc onboarding
   orthanc verify
   ```

3. Try it. Reads run right away. A write prints a plan until you add `--apply`:

   ```bash
   orthanc ontology list                                   # reads: the ontologies you can see
   orthanc --agent search "flights" --type FOLDER          # one JSON envelope an agent can parse
   orthanc folder create q3-docs -p <PARENT_FOLDER_RID>    # prints the plan, changes nothing
   orthanc folder create q3-docs -p <PARENT_FOLDER_RID> --apply
   ```

`orthanc --help` lists every command, and `orthanc capabilities` lists each one with its mutation risk. For agents, `orthanc agent-manifest` prints the machine-readable command manifest. How the token is stored, what Orthanc connects to, and how to report a vulnerability are on the [security page](https://orthanc.sh/security/).

## Install

```bash
curl -fsSLo /tmp/orthanc-install.sh https://github.com/zaycruz/orthanc/releases/latest/download/install.sh
sh /tmp/orthanc-install.sh
export PATH="$HOME/.local/bin:$PATH"
orthanc --version
```

The installer starts the first-run onboarding guide when it has an interactive terminal. If it was skipped, run:

```bash
orthanc onboarding
```

The guide asks for a profile name, creates and activates that profile, and stores the bearer token once: in the Keychain on macOS, and in the Secret Service on Linux, or in a 0600 file (`~/.config/foundry/orthanc-credentials.json`) on a headless host. Switch later with `orthanc configure set-active PROFILE`. The installer supports macOS on Apple Silicon and Intel, plus Linux x86_64. It verifies the downloaded archive with its published SHA-256 checksum.

## Nightly channel

Nightly builds track `main` and are published as a prerelease. Install one beside the stable binary with:

```bash
curl -fsSL https://github.com/zaycruz/orthanc/releases/download/nightly/install.sh | \
  ORTHANC_CHANNEL=nightly ORTHANC_INSTALL_DIR="$HOME/.local/orthanc-nightly/bin" sh
"$HOME/.local/orthanc-nightly/bin/orthanc" --version
```

Nightly builds are for testing and may be less reliable than stable releases.

## License

You may download, install, and use official compiled Orthanc releases. You may not modify, redistribute, sublicense, sell, publish, reverse engineer, decompile, or create derivative works except where applicable law does not allow that restriction. The complete proprietary license is included in each release archive.
