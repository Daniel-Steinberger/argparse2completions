#!/usr/bin/env python3
"""Generate bash/zsh/fish completions for an argparse-based Python script.

Usage: poetry run python gen_completions.py <path-to-script.py> [--out-dir DIR]
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


def default_bash_dir() -> Path:
    base = os.environ.get('XDG_DATA_HOME') or str(Path.home() / '.local' / 'share')
    return Path(base) / 'bash-completion' / 'completions'


def default_zsh_dir() -> Path:
    return Path.home() / '.zsh' / 'completions'


def default_fish_dir() -> Path:
    base = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(base) / 'fish' / 'completions'


def is_python_file(path: Path) -> bool:
    if path.suffix == '.py':
        return True
    try:
        with path.open('rb') as f:
            first = f.readline(256)
        return first.startswith(b'#!') and b'python' in first
    except OSError:
        return False


def uses_argparse(path: Path) -> bool:
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return bool(re.search(r'^\s*(import\s+argparse|from\s+argparse\s+import)', text, re.MULTILINE))


def run_help(path: Path) -> str:
    result = subprocess.run(
        [sys.executable, str(path), '--help'],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode != 0 and not result.stdout:
        raise RuntimeError(f'Script failed to produce --help output:\n{result.stderr}')
    return result.stdout


_OPTION_LINE = re.compile(r'^\s{2,}(-[^\s,]+(?:,\s*--[^\s=]+)?|--[^\s=]+)(?:[ =]\S+)?\s*(.*)$')


def parse_help(help_text: str) -> tuple[list[dict], list[str]]:
    """Return (options, subcommands).

    options: list of {flags: [...], help: str}
    subcommands: list of subcommand names
    """
    options: list[dict] = []
    subcommands: list[str] = []
    section = None
    in_subcommand_list = False

    for line in help_text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()

        if not stripped:
            in_subcommand_list = False
            continue

        if lower.endswith(':') and not line.startswith(' '):
            section = lower.rstrip(':')
            in_subcommand_list = section in ('subcommands', 'commands') or 'command' in section
            continue

        if line.startswith(' ') and ('-' in stripped[:3]):
            m = _OPTION_LINE.match(line)
            if m:
                flag_part = m.group(1)
                help_part = m.group(2).strip()
                flags = []
                for f in re.split(r',\s*', flag_part):
                    f = f.split('=')[0].split()[0]
                    if f.startswith('-'):
                        flags.append(f)
                if flags:
                    options.append({'flags': flags, 'help': help_part})
                continue

        if in_subcommand_list and line.startswith('  ') and not line.startswith('    '):
            parts = stripped.split(None, 1)
            if parts and re.match(r'^[A-Za-z][\w-]*$', parts[0]):
                subcommands.append(parts[0])

    seen = set()
    unique_options = []
    for opt in options:
        key = tuple(opt['flags'])
        if key in seen:
            continue
        seen.add(key)
        unique_options.append(opt)

    return unique_options, subcommands


def _shell_escape(s: str) -> str:
    return s.replace('\\', '\\\\').replace("'", "'\\''")


def gen_bash(prog: str, options: list[dict], subcommands: list[str]) -> str:
    flags = []
    for opt in options:
        flags.extend(opt['flags'])
    flags_str = ' '.join(flags)
    subs_str = ' '.join(subcommands)
    func = f'_{prog.replace("-", "_")}_completion'
    body = f'''# bash completion for {prog}
{func}() {{
    local cur prev opts subs
    COMPREPLY=()
    cur="${{COMP_WORDS[COMP_CWORD]}}"
    prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    opts="{flags_str}"
    subs="{subs_str}"

    if [[ ${{cur}} == -* ]]; then
        COMPREPLY=( $(compgen -W "${{opts}}" -- ${{cur}}) )
        return 0
    fi

    if [[ -n "${{subs}}" && ${{COMP_CWORD}} -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "${{subs}}" -- ${{cur}}) )
        return 0
    fi

    COMPREPLY=( $(compgen -f -- ${{cur}}) )
}}
complete -F {func} {prog}
'''
    return body


def gen_zsh(prog: str, options: list[dict], subcommands: list[str]) -> str:
    lines = [f'#compdef {prog}', '', f'_{prog.replace("-", "_")}() {{', '    local -a opts', '    opts=(']
    for opt in options:
        help_text = _shell_escape(opt['help']) or ''
        if len(opt['flags']) > 1:
            flag_group = '{' + ','.join(opt['flags']) + '}'
            lines.append(f"        '{flag_group}[{help_text}]'")
        else:
            lines.append(f"        '{opt['flags'][0]}[{help_text}]'")
    lines.append('    )')
    lines.append('    _arguments -s $opts \\')
    if subcommands:
        subs_zsh = ' '.join(f"'{s}'" for s in subcommands)
        lines.append(f'        "1: :({subs_zsh})" \\')
    lines.append("        '*::arg:_files'")
    lines.append('}')
    lines.append('')
    lines.append(f'_{prog.replace("-", "_")} "$@"')
    return '\n'.join(lines) + '\n'


def gen_fish(prog: str, options: list[dict], subcommands: list[str]) -> str:
    lines = [f'# fish completion for {prog}']
    if subcommands:
        subs_str = ' '.join(subcommands)
        lines.append(
            f"complete -c {prog} -n '__fish_use_subcommand' -a '{subs_str}'"
        )
    for opt in options:
        short = None
        long = None
        for f in opt['flags']:
            if f.startswith('--'):
                long = f[2:]
            elif f.startswith('-') and len(f) == 2:
                short = f[1:]
        parts = [f'complete -c {prog}']
        if short:
            parts.append(f'-s {short}')
        if long:
            parts.append(f'-l {long}')
        if opt['help']:
            parts.append(f"-d '{_shell_escape(opt['help'])}'")
        lines.append(' '.join(parts))
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path, help='Python script to inspect')
    parser.add_argument(
        '--out-dir', type=Path, default=None,
        help='If set, write all three completion files into this single directory '
             'instead of the per-shell defaults under $HOME.',
    )
    parser.add_argument('--bash-dir', type=Path, default=default_bash_dir())
    parser.add_argument('--zsh-dir', type=Path, default=default_zsh_dir())
    parser.add_argument('--fish-dir', type=Path, default=default_fish_dir())
    parser.add_argument(
        '--prog', default=None,
        help='Program name to use in completions (default: script filename, '
             'including extension — matches how the script is invoked)',
    )
    args = parser.parse_args()

    path: Path = args.script.resolve()
    if not path.exists():
        print(f'error: {path} does not exist', file=sys.stderr)
        return 2
    if not is_python_file(path):
        print(f'error: {path} is not a Python file', file=sys.stderr)
        return 2
    if not uses_argparse(path):
        print(f'error: {path} does not import argparse', file=sys.stderr)
        return 2

    help_text = run_help(path)
    options, subcommands = parse_help(help_text)
    if not options:
        print('warning: no options parsed from --help output', file=sys.stderr)

    prog = args.prog or path.name

    if args.out_dir is not None:
        bash_dir = zsh_dir = fish_dir = args.out_dir
        bash_name = f'{prog}.bash'
    else:
        bash_dir = args.bash_dir
        zsh_dir = args.zsh_dir
        fish_dir = args.fish_dir
        # bash-completion loader expects the file named exactly like the program.
        bash_name = prog

    for d in {bash_dir, zsh_dir, fish_dir}:
        d.mkdir(parents=True, exist_ok=True)

    bash_path = bash_dir / bash_name
    zsh_path = zsh_dir / f'_{prog}'
    fish_path = fish_dir / f'{prog}.fish'

    bash_path.write_text(gen_bash(prog, options, subcommands))
    zsh_path.write_text(gen_zsh(prog, options, subcommands))
    fish_path.write_text(gen_fish(prog, options, subcommands))

    print(f'wrote {bash_path}')
    print(f'wrote {zsh_path}')
    print(f'wrote {fish_path}')
    print(f'parsed {len(options)} option(s), {len(subcommands)} subcommand(s)')

    if args.out_dir is None and not any(
        str(zsh_dir) in fp for fp in os.environ.get('FPATH', '').split(':')
    ):
        print(
            f'\nhint: ensure {zsh_dir} is in your zsh $fpath, e.g. add to ~/.zshrc:\n'
            f'  fpath=({zsh_dir} $fpath)\n'
            '  autoload -Uz compinit && compinit',
            file=sys.stderr,
        )
    return 0


if __name__ == '__main__':
    sys.exit(main())
