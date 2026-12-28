"""The first account, and a forgotten password. Only for who is on the server itself:

    python -m app.owner NAME                 makes the owner, and copies private/kitchen.db to this account. Once
    python -m app.owner --password NAME      another password for somebody, and signs out all their devices

It asks for the password. Nothing is ever deleted: the old kitchen file stays where it is.
"""
import getpass
import secrets
import sys

from .logic.accounts import Accounts, Refused, good_name, good_password
from .logic.kitchen import PRIVATE
from .logic.kitchens import Kitchens


def make(name, password, folder=PRIVATE):
    """-> what it did"""
    accounts, kitchens = Accounts(folder), Kitchens(folder)
    if accounts.ready:
        raise Refused('There is an owner already, so nothing was changed.')
    good_name(name), good_password(password)
    id, old = secrets.token_hex(16), folder/'kitchen.db'
    rows = kitchens.adopt(old, id) if old.exists() else None                # first the copy: when that fails there is no owner, and you can try again
    accounts.make_owner(id, name, password)
    return f'{name} is the owner. ' + ('There was no kitchen yet, so it starts empty.' if rows is None else f'The kitchen is copied and checked, {rows} rows. The old file is still there: {old}')


def main(args):
    forgotten = args[:1] == ['--password']
    if len(args) != 1 + forgotten or args[-1].startswith('-'):
        print(__doc__)
        return 2
    try:
        accounts = Accounts()
        if forgotten and not accounts.id_of(args[-1]) or not forgotten and accounts.ready:
            raise Refused('We do not know that name.' if forgotten else 'There is an owner already, so nothing was changed.')
        password = getpass.getpass('Password: ')
        if getpass.getpass('Once more: ') != password:
            raise Refused('Those are not the same. Nothing was changed.')
        if forgotten:
            accounts.set_password(accounts.id_of(args[-1]), password)
        print('The password is changed.' if forgotten else make(args[-1], password))
    except (Refused, ValueError) as no:
        print(no)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
