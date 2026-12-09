import argparse
import json
import sqlite3
import sys

from .laboratory import Laboratory
from .protocol import frames, parse
from .vault.service import ArchiveError, Vault, explain


def serve(archive,incoming,outgoing):
    terminal = Laboratory(archive)
    for line,payload in frames(incoming):
        try:
            result = terminal.operations(parse(payload))
            response = {'line':line,'ok':True,**result}
        except (ValueError,ArchiveError) as failure:
            response = {'line':line,'ok':False,'reason':str(failure)}
        except sqlite3.DatabaseError as failure:
            response = {'line':line,'ok':False,'reason':explain(failure)}
        print(json.dumps(response,separators=(',',':')),file=outgoing,flush=True)


def main():
    options = argparse.ArgumentParser(description='Thermal strain comparison ledger')
    options.add_argument('--archive',default=':memory:')
    args = options.parse_args()
    try:
        with Vault(args.archive) as archive:
            serve(archive,sys.stdin.buffer,sys.stdout)
    except sqlite3.DatabaseError as failure:
        options.exit(2,explain(failure)+'\n')


if __name__=='__main__':
    main()
