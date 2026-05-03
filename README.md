# argparse2completions

Generate **bash**, **zsh**, and **fish** tab-completion files for any
`argparse`-based Python script — no imports, no decorators, no source
modifications. The tool runs your script with `--help` and parses the output.

## Why

Most shell-completion generators (`shtab`, `argcomplete`, …) require importing
your script's parser or modifying the source. `argparse2completions` works on
any Python CLI you can run, including third-party scripts you don't own.

## Requirements

- Python 3.8+
- The target script must:
  - be a Python file (`.py` suffix or `python` shebang),
  - import `argparse`,
  - print its help text on `--help` (the default `argparse` behavior).

## Installation

```bash
git clone https://github.com/<you>/argparse2completions.git
cd argparse2completions
chmod +x argparse2completions.py
```

No dependencies beyond the Python standard library.

## Usage

```bash
./argparse2completions.py path/to/your_script.py
```

By default, completion files are written into the standard per-shell
locations:

| Shell | Path                                                                 | Filename      |
|-------|----------------------------------------------------------------------|---------------|
| bash  | `$XDG_DATA_HOME/bash-completion/completions/` (`~/.local/share/...`) | `<prog>`      |
| zsh   | `~/.zsh/completions/`                                                | `_<prog>`     |
| fish  | `$XDG_CONFIG_HOME/fish/completions/` (`~/.config/...`)               | `<prog>.fish` |

`<prog>` defaults to the script's filename **including the extension**
(e.g. `pdfdruck.py`), matching how the script is actually invoked. Override
with `--prog`.

### Options

| Flag             | Description                                                                        |
|------------------|------------------------------------------------------------------------------------|
| `--out-dir DIR`  | Write all three completion files into one directory instead of per-shell defaults. |
| `--bash-dir DIR` | Override the bash output directory.                                                |
| `--zsh-dir DIR`  | Override the zsh output directory.                                                 |
| `--fish-dir DIR` | Override the fish output directory.                                                |
| `--prog NAME`    | Program name to use in completions (default: script filename).                     |

### Example

```bash
$ ./argparse2completions.py ~/bin/pdfdruck.py
wrote /home/you/.local/share/bash-completion/completions/pdfdruck.py
wrote /home/you/.zsh/completions/_pdfdruck.py
wrote /home/you/.config/fish/completions/pdfdruck.py.fish
parsed 8 option(s), 2 subcommand(s)
```

## Activating completions

### bash

`bash-completion` auto-loads files from the standard directory. If it isn't
installed, source the file manually from `~/.bashrc`:

```bash
source ~/.local/share/bash-completion/completions/<prog>
```

### zsh

Add `~/.zsh/completions` to `$fpath` once in `~/.zshrc`:

```zsh
fpath=(~/.zsh/completions $fpath)
autoload -Uz compinit && compinit
```

### fish

Fish picks up `~/.config/fish/completions/` automatically. To reload without
restarting the shell:

```fish
exec fish
```

## What gets generated

Parsed from the `--help` output:

- **Top-level options** (short + long flags, with help text).
- **Subcommand names** (from a `subcommands:` / `commands:` section, if present).

Limitations (because we parse text, not the parser object):

- Subcommand-specific options are not captured — only their names.
- Argument-level `choices=[...]` are not captured.
- Custom help formatters that don't follow the default
  `  -x, --xxx  description` indentation may not parse cleanly.

For deeper completions (per-subcommand args, `choices`), use
[`shtab`](https://github.com/iterative/shtab), which imports the parser
directly. `argparse2completions` is the right tool when importing isn't
possible or desirable.

## License

MIT
