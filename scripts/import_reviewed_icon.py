"""Offline import of an operator-reviewed, permission-cleared exact icon.
Run on a staged catalog copy; always validate before publication."""
from argparse import ArgumentParser
from pathlib import Path
from manual_catalog_apply import install_supplied_icon

if __name__ == '__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True)
    p.add_argument('--dex',type=int,required=True)
    p.add_argument('--name',required=True)
    p.add_argument('--formation',required=True)
    p.add_argument('--image',type=Path,required=True)
    p.add_argument('--confirmed',action='store_true',required=True,
                   help='Operator independently checked identity and permission for reuse')
    a=p.parse_args()
    print(install_supplied_icon(a.catalog,a.dex,a.name,a.formation,a.image))
