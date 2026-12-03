"""Copy only a selected public starting project into an empty destination.

The private manifest and sibling projects are never materialized. This helper is
not a sandbox: callers must separately restrict candidate processes to their
materialized directory and control their environment and network access.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parent
PUBLIC_FILES = (
    'README.md', 'case_spec.json', 'pyproject.toml',
    'finproj/__init__.py', 'finproj/__main__.py', 'finproj/core.py',
    'finproj/models.py', 'finproj/conventions.py', 'tests/test_examples.py',
)

def project_ids():
    return sorted(p.name for p in (ROOT / 'workspaces').iterdir() if p.is_dir())

def materialize(project_id, destination):
    if project_id not in project_ids():
        raise ValueError('Unknown project identifier')
    destination = Path(destination).absolute()
    if destination.exists():
        raise FileExistsError('Destination must not already exist')
    source = ROOT / 'workspaces' / project_id
    # Validate the full copy before creating a destination.
    for relative in PUBLIC_FILES:
        original = source / relative
        if original.is_symlink() or not original.is_file():
            raise ValueError('Public project contains an invalid source entry')
    destination.mkdir(parents=True)
    for relative in PUBLIC_FILES:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    return destination

def fingerprints(project_id):
    if project_id not in project_ids():
        raise ValueError('Unknown project identifier')
    source = ROOT / 'workspaces' / project_id
    return {relative: hashlib.sha256((source / relative).read_bytes()).hexdigest()
            for relative in PUBLIC_FILES}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project_id', choices=project_ids())
    parser.add_argument('destination')
    args = parser.parse_args()
    result = materialize(args.project_id, args.destination)
    print(json.dumps({'project_id': args.project_id, 'destination': str(result),
                      'files': fingerprints(args.project_id)}, sort_keys=True))

if __name__ == '__main__':
    main()
