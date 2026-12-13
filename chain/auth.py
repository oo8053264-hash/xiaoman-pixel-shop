"""btauth/1 verifier for ordinary Sr25519 hotkeys; server-owned scheme pinning."""
import hashlib, re, time
import sr25519
from scalecodec.utils.ss58 import ss58_decode

class AuthError(ValueError):pass
def payload(method,target,body,nonce,sender,receiver):
    return '\n'.join(['btauth/1','sr25519',method.upper(),target,hashlib.sha256(body).hexdigest(),nonce,sender,receiver]).encode()
def verify(headers,body,method,target,receiver,trusted,connection,clock_ns=None):
    h={k.lower():v for k,v in headers.items()}
    sender=h.get('x-bittensor-hotkey','');nonce=h.get('x-bittensor-nonce','');signature=h.get('x-bittensor-signature','')
    if h.get('x-bittensor-version')!='1' or sender not in trusted or trusted[sender]!='sr25519' or h.get('x-bittensor-crypto') is not None:raise AuthError('Untrusted sender or crypto scheme')
    if h.get('x-bittensor-receiver')!=receiver:raise AuthError('Wrong receiver')
    if not re.fullmatch(r'[0-9]{1,22}',nonce) or not re.fullmatch(r'0x[0-9a-f]{128}',signature):raise AuthError('Malformed nonce or signature')
    now=time.time_ns() if clock_ns is None else clock_ns
    if not now-10_000_000_000<=int(nonce)<=now+2_000_000_000:raise AuthError('Stale request')
    message=payload(method,target,body,nonce,sender,receiver)
    try:valid=sr25519.verify(bytes.fromhex(signature[2:]),message,bytes.fromhex(ss58_decode(sender,valid_ss58_format=42)))
    except Exception:valid=False
    if not valid:raise AuthError('Bad signature')
    # Persisted uniqueness is checked only after signature verification.
    if connection.execute('SELECT 1 FROM accepted_nonces WHERE sender=? AND nonce=?',(sender,nonce)).fetchone():raise AuthError('Replayed request')
    connection.execute('INSERT INTO accepted_nonces VALUES(?,?,?,?)',(sender,nonce,hashlib.sha256(message).hexdigest(),hashlib.sha256(body).hexdigest()))
    return sender,message
