#!/usr/bin/python3
"""Set phpBB admin password and email

Option:
    --pass=     unless provided, will ask interactively
    --email=    unless provided, will ask interactively
    --domain=   unless provided, will ask interactively
                DEFAULT=www.example.com

"""

import sys
import getopt
from libinithooks import inithooks_cache
import subprocess

from libinithooks.dialog_wrapper import Dialog
from mysqlconf import MySQL

def usage(s=None):
    if s:
        print("Error:", s, file=sys.stderr)
    print("Syntax: %s [options]" % sys.argv[0], file=sys.stderr)
    print(__doc__, file=sys.stderr)
    sys.exit(1)

DEFAULT_DOMAIN="www.example.com"

def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h",
                                       ['help', 'pass=', 'email=', 'domain='])
    except getopt.GetoptError as e:
        usage(e)

    password = ""
    email = ""
    domain = ""
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()
        elif opt == '--pass':
            password = val
        elif opt == '--email':
            email = val
        elif opt == '--domain':
            domain = val

    if not password:
        d = Dialog('TurnKey Linux - First boot configuration')
        password = d.get_password(
            "phpBB Password",
            "Enter new password for the phpBB 'admin' account.")

    m = None
    current_email = 'admin@example.com'
    current_domain = DEFAULT_DOMAIN
    if not email or not domain:
        subprocess.run(['systemctl', 'start', 'mariadb'], check=True)
        m = MySQL()
        admins = m.execute(
            'SELECT user_email FROM phpbb.phpbb_users WHERE username="admin"',
            output=True,
        )
        sites = m.execute(
            'SELECT config_value FROM phpbb.phpbb_config WHERE config_name="server_name"',
            output=True,
        )
        if admins and admins[0]['user_email']:
            current_email = admins[0]['user_email']
        if sites and sites[0]['config_value']:
            current_domain = sites[0]['config_value']

    if not email:
        if 'd' not in locals():
            d = Dialog('TurnKey Linux - First boot configuration')

        email = d.get_email(
            "phpBB Email",
            "Enter email address for the phpBB 'admin' account.",
            current_email)

    inithooks_cache.write('APP_EMAIL', email)

    if not domain:
        if 'd' not in locals():
            d = Dialog('Turnkey Linux - First boot configuration')

        domain = d.get_input(
            "phpBB Domain",
            "Enter the domain to serve phpBB.",
            current_domain)

    if domain == "DEFAULT":
        domain = DEFAULT_DOMAIN

    inithooks_cache.write('APP_DOMAIN', domain)

    if m is None:
        subprocess.run(['systemctl', 'start', 'mariadb'], check=True)
        m = MySQL()
    cookie_domain = domain[4:] if domain.lower().startswith('www.') else domain
    for name, value in (
            ('server_name', domain),
            ('cookie_domain', cookie_domain)):
        subprocess.run(
            ['php', '/var/www/phpBB/bin/phpbbcli.php', 'config:set',
             name, value],
            check=True,
        )
    hashpass = subprocess.run(
        ['php', '-r',
         'echo password_hash(stream_get_contents(STDIN), PASSWORD_DEFAULT);'],
        input=password,
        text=True,
        check=True,
        capture_output=True,
    ).stdout
    if not hashpass:
        raise RuntimeError('phpBB password hashing returned an empty value')

    # Update untouched board defaults while preserving independently set values.
    m.execute(
        'UPDATE phpbb.phpbb_config SET config_value=%s '
        'WHERE config_name IN ("board_email", "board_contact") '
        'AND (config_value=%s OR config_value=(SELECT user_email FROM '
        'phpbb.phpbb_users WHERE username="admin"))',
        (email, 'admin@example.com'),
    )
    m.execute('UPDATE phpbb.phpbb_users SET user_email=%s WHERE username=\"admin\";', (email,))
    m.execute('UPDATE phpbb.phpbb_users SET user_password=%s WHERE username=\"admin\";', (hashpass,))



if __name__ == "__main__":
    main()
