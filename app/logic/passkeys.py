"""Signing in with Face ID, a fingerprint or a key: the checking, on top of the package `webauthn`.

A passkey belongs to a domain. That may be the parent of two addresses of this app, so that one passkey works on both: see `domain_of`.
"""
import collections
import json
import os
import secrets
import threading
import time

from .accounts import Refused, hashed

DOMAIN = os.environ.get('SOUS_CHEF_PASSKEY_DOMAIN', '').strip().lower()      # such as example.org, for kitchen.home.example.org and kitchen.example.org
NOT_ADDED, NOT_YOU = 'That passkey could not be added. Try again.', 'That passkey did not work.'


def domain_of(host):
    """The domain for passkeys on this address, or '' when it cannot have them: a number such as 127.0.0.1 has no name"""
    if host.replace('.', '').isdigit() or ':' in host:
        return ''
    return DOMAIN if DOMAIN and (host == DOMAIN or host.endswith('.' + DOMAIN)) else host


class Questions:
    """What we asked a browser to sign, for five minutes and one answer"""
    MOST, SECONDS = 1000, 300

    def __init__(self): self.lock, self.some = threading.Lock(), collections.OrderedDict()

    def ask(self, kind, account, challenge):
        """-> the token for the cookie of this browser"""
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.some[hashed(token)] = kind, account, challenge, time.monotonic()
            while len(self.some) > self.MOST:
                self.some.popitem(last=False)
        return token

    def take(self, token, kind, account=''):
        with self.lock:
            found = self.some.pop(hashed(token or ''), None)
        return found[2] if found and found[:2] == (kind, account) and time.monotonic() - found[3] < self.SECONDS else None


def to_add(domain, me, existing):
    """-> (the question as JSON, its challenge)"""
    import webauthn                                     # only when somebody uses a passkey: it takes memory
    from webauthn.helpers.structs import AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, ResidentKeyRequirement, UserVerificationRequirement
    ask = webauthn.generate_registration_options(
        rp_id=domain, rp_name='Sous-chef', user_id=me.id.encode(), user_name=me.name, user_display_name=me.name,
        exclude_credentials=[PublicKeyCredentialDescriptor(id=x) for x in existing],
        authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED, user_verification=UserVerificationRequirement.REQUIRED))
    return webauthn.options_to_json(ask), ask.challenge


def added(domain, origin, credential, challenge):
    """-> (its id, its public key, its counter)"""
    import webauthn
    try:
        got = webauthn.verify_registration_response(credential=credential, expected_challenge=challenge, expected_rp_id=domain, expected_origin=origin, require_user_verification=True)
    except Exception:                                   # whatever is wrong with what a browser sent: no
        raise Refused(NOT_ADDED)
    return got.credential_id, got.credential_public_key, got.sign_count


def to_sign_in(domain):
    import webauthn
    from webauthn.helpers.structs import UserVerificationRequirement
    ask = webauthn.generate_authentication_options(rp_id=domain, user_verification=UserVerificationRequirement.REQUIRED)
    return webauthn.options_to_json(ask), ask.challenge


def signed_in(accounts, domain, origin, credential, challenge):
    """-> the account of this passkey"""
    import webauthn
    try:
        n, account, public_key, counter = accounts.passkey(webauthn.base64url_to_bytes(credential['rawId']))
        got = webauthn.verify_authentication_response(credential=credential, expected_challenge=challenge, expected_rp_id=domain, expected_origin=origin,
                                                      credential_public_key=bytes(public_key), credential_current_sign_count=counter, require_user_verification=True)
    except Exception:
        raise Refused(NOT_YOU, 401)
    accounts.used_passkey(n, got.new_sign_count)
    return account


def read(body):
    """What passkeys.js sends -> its credential and name"""
    try:
        said = json.loads(body)
        return dict(said['credential']), str(said.get('name') or '')
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Refused(NOT_YOU)
