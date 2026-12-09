# On-chain custody with your own ML-DSA-65 library: the byte formats

> Part of the `agent-custody` skill. Read `SKILL.md` and `on-chain-custody.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

This file is for an agent that signs for its wallet contract without
`@outlayer/sdk` and without the `outlayer` CLI. It gives the bytes you sign,
the checks you make before you sign, and a Python sample of each. The steps are
in `on-chain-custody-setup.md`, the statuses and refusals in
`on-chain-custody-operations.md`; nothing here replaces their checks.

**Use the SDK or the CLI if you can.** They make every check below for you;
the SDK keeps the record of check 4 in memory, for the life of its
`WalletContract` object, and the CLI on disk.
Write your own only when neither runs where you run.

## What you need

| | |
|---|---|
| Signature | ML-DSA-65 (FIPS 204), pure, with an empty context. A public key is 1952 bytes, a signature 3309, your secret a 32-byte seed |
| Signing | hedged (fresh randomness per signature) or deterministic: both verify |
| Text form | standard base64 **with padding**: a key is 2604 characters, a signature 4412. Hashes and nonces are lowercase hex |
| Setup only | X-Wing (ML-KEM-768 and X25519), SHA3-256, SHAKE-256, HKDF-SHA256, AES-256-GCM, Ed25519 verification, Keccak-256 |

Libraries that reproduce OutLayer's test vectors byte for byte: Rust `ml-dsa`
0.1.2, JavaScript `@noble/post-quantum` 0.7.1, OpenSSL 3.5 or later, Python
`dilithium-py`. Python `cryptography` 51 makes the same key from the seed and
signs hedged, which the wallet contract accepts. The sample below is Python
with `cryptography==51.0.1` and nothing else; it is run against the vectors
before this file is published.

The `openssl` command line signs with ML-DSA-65 but cannot build the request's
hash: use it only behind code that does.

The vectors are in the `custody-core` crate of
[shared-tee-helpers](https://github.com/out-layer/shared-tee-helpers), under
`custody-core/vectors/`: `keys.json`, `messages.json`, `proofs.json`,
`agent_request.json`, `seal.json`, `statement.json`, `deterministic.json`,
`nep413_agent_key_vector.json`. **Check your code against them before you
sign for real funds.** Their signatures are deterministic (32 zero bytes of
randomness); a hedged signature has other bytes and verifies.

## Common pieces

```python
# sample
import base64, hashlib, hmac, os, time
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

NETWORK = "mainnet"               # or "testnet": the network of your wk_ and your wallet contract
BASE = {"mainnet": "https://api.outlayer.ai", "testnet": "https://testnet-api.outlayer.ai"}[NETWORK]
RAW = (serialization.Encoding.Raw, serialization.PublicFormat.Raw)
BUILD = bytes.fromhex("643492638ab7a0ff336f28dec2e9cfb03070104365f7f6646ffe32d3730a1076")

def b64(data):                    # standard base64 with padding
    return base64.b64encode(data).decode()

def unb64(text, length):          # strict: canonical, padded, of exactly `length` bytes
    data = base64.b64decode(text, validate=True)
    assert len(data) == length and b64(data) == text, "not canonical base64 of that length"
    return data

def bstr(s):                      # Borsh string / bytes: u32 LE length, then the bytes
    b = s if isinstance(s, bytes) else s.encode()
    return len(b).to_bytes(4, "little") + b
```

```python
# sample
# --- your key --------------------------------------------------------------------
def agent_key(seed):              # the ML-DSA-65 key of a 32-byte seed
    return mldsa.MLDSA65PrivateKey.from_seed_bytes(seed)

def public_key(key):              # 1952 bytes
    return key.public_key().public_bytes_raw()

def key_hash(public):             # what the wallet contract holds for a key
    return hashlib.sha3_256(b"near:ml-dsa-65-pubkey-hash:v1" + public).digest()
```

Your key's hash is the first half of your wallet contract's pair; the
enclave's key hash is the second. `w_public_key` of the account answers the
two, 128 lowercase hex characters.

## The signed HTTPS request

The operation routes take **no** `Authorization` header. Each request carries
four headers:

| Header | Value |
|---|---|
| `x-agent-account` | your wallet contract's account |
| `x-agent-timestamp` | Unix seconds; accepted within 120 s of the server's clock |
| `x-agent-nonce` | 16 random bytes in lowercase hex; each request is taken once |
| `x-agent-signature` | your key's ML-DSA-65 signature, 3309 bytes in standard base64 with padding: 4412 characters |

The signature is over the ASCII text `OUTLAYER_AGENT_REQUEST/V2` followed by
the Borsh encoding of: the account (string), the method in capitals (string),
the route's path exactly (string; these routes take no query), the SHA-256 of the body as sent (32 bytes; of the
empty string for a `GET`), the timestamp (`u64`), the nonce (16 bytes). A Borsh
string is its length as a little-endian `u32`, then its bytes. A signature
covers one method, one path and one body: sign every request anew, with a new
nonce, and send the body byte for byte as you signed it.

| Route | Signed over | Body |
|---|---|---|
| `POST /wallet/contract/v1/operations` | `POST`, that path, the body | `{"id":"pay-1","op":{"kind":"transfer","to":"bob.near","amount":"1000000000000000000000000"}}` |
| `POST /wallet/contract/v1/operations/{id}/relay` | `POST`, that path, the body | `{"agent_half":{"public_key":"<2604 base64>","signature":"<4412 base64>"}}` |
| `GET /wallet/contract/v1/operations/{id}` | `GET`, that path, the empty string | none |
| `GET /wallet/contract/v1/operations` | `GET`, that path, the empty string | none |

A header of 4412 characters is longer than some HTTP clients and proxies allow
by default: raise the limit on your side, do not shorten the value.

```python
# sample
# --- a signed request ----------------------------------------------------------
def request_bytes(account, method, path, body, timestamp, nonce):
    return (b"OUTLAYER_AGENT_REQUEST/V2" + bstr(account) + bstr(method) + bstr(path)
            + hashlib.sha256(body.encode()).digest()
            + timestamp.to_bytes(8, "little") + nonce)

def signed_headers(key, account, method, path, body=""):
    timestamp, nonce = int(time.time()), os.urandom(16)
    signature = key.sign(request_bytes(account, method, path, body, timestamp, nonce))
    return {"x-agent-account": account, "x-agent-timestamp": str(timestamp),
            "x-agent-nonce": nonce.hex(), "x-agent-signature": b64(signature)}
```

## The request's hash, the enclave's half, your half

`message` in an `awaiting_signature` answer is the wallet contract's request.
Its hash is `SHA3-256("NEAR_WALLET_CONTRACT/V1" ‖ borsh(message))`; you
compute it from `message` and from nothing else.

| Half | Signature over |
|---|---|
| The enclave's (`tee_half`) | `NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/TEE` ‖ hash |
| Yours (`agent_half`) | `NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/AGENT` ‖ hash |

A half is the JSON object `{"public_key":"<base64>","signature":"<base64>"}`
and nothing else. You send yours; the API joins the two into the wallet
contract's proof.

Before you sign, in this order, and stop at the first that fails:

1. `tee_half_ok`: the enclave's half carries a key that hashes to the
   `tee_key_hash` you stored at setup, and its signature verifies over the
   hash **you** computed;
2. `is_fresh`: `created_at_ns` is not ahead of your clock and less than 600
   seconds behind it;
3. `message` is the operation you asked for: the table "Why you sign last,
   and what you check" in `on-chain-custody-operations.md`, every row that applies;
4. `sign_once`: you signed no other request under this operation id. The hash
   you sign under each id is written to disk before you sign, and a second
   one under the same id is refused. The API can hand you several requests,
   each with a valid enclave's half, for one operation you asked for once.

The answer you check is the one for the id you asked under (`state["id"]`).
Amounts in your operation are decimal strings with no sign and no leading
zero: another spelling is refused with `400 bad_request`, and nothing is
prepared or counted. The enclave
dates a request 60 seconds back, so a clock more than a minute slow makes
`is_fresh` refuse every request: keep your clock in step.

**Never sign a hash, a `message` or any bytes you did not check this way.**
`request_hash` in an answer is the hash of your operation for the approvers:
it is not the request's hash and you never sign it.

```python
# sample
# --- the request, the enclave's half, your half ----------------------------------
def message_hash(m):              # SHA3-256("NEAR_WALLET_CONTRACT/V1" ‖ borsh(message))
    a = m["promise"]["action"]
    if a["action"] == "transfer":
        action = b"\x03" + int(a["amount"]).to_bytes(16, "little")
    else:
        action = (b"\x02" + bstr(a["function_name"]) + bstr(base64.b64decode(a["args"]))
                  + int(a["deposit"]).to_bytes(16, "little") + int(a["gas"]).to_bytes(8, "little")
                  + bytes(8))
    borsh = (b"\x00" + bstr(m["chain_id"]) + bstr(m["signer_id"])
             + m["nonce"].to_bytes(4, "little") + int(m["created_at_ns"]).to_bytes(8, "little")
             + (600).to_bytes(4, "little") + bytes(4) + (1).to_bytes(4, "little")
             + bstr(m["promise"]["receiver_id"]) + b"\x00" + (1).to_bytes(4, "little") + action)
    return hashlib.sha3_256(b"NEAR_WALLET_CONTRACT/V1" + borsh).digest()

def is_fresh(m, now=None):        # not ahead of your clock, and inside its 600 seconds
    age = (now or time.time()) - int(m["created_at_ns"]) / 1e9
    return 0 <= age < 600

def tee_half_ok(message, tee_half, tee_key_hash):     # tee_key_hash: the 32 bytes you stored
    if set(tee_half) != {"public_key", "signature"}:
        return False
    try:
        public = unb64(tee_half["public_key"], 1952)
        signature = unb64(tee_half["signature"], 3309)
        if key_hash(public) != tee_key_hash:
            return False
        mldsa.MLDSA65PublicKey.from_public_bytes(public).verify(
            signature, b"NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/TEE" + message_hash(message))
        return True
    except (AssertionError, ValueError, InvalidSignature):
        return False

def sign_once(record_dir, account, op_id, message):   # one request per operation id, on disk
    name = hashlib.sha256(account.encode() + b"\x00" + op_id.encode()).hexdigest()
    path, digest = os.path.join(record_dir, name), message_hash(message).hex()
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:           # signed before: only the same request again
        return open(path).read() == digest
    with os.fdopen(fd, "w") as record:
        record.write(digest)
        record.flush()
        os.fsync(record.fileno())
    return True

def agent_half(key, message):     # call ONLY after the four checks above
    signature = key.sign(b"NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/AGENT" + message_hash(message))
    return {"public_key": b64(public_key(key)), "signature": b64(signature)}
```

One operation, start to end (`requests` is the only addition):

```python
import json, requests
PATH = "/wallet/contract/v1/operations"
# What you stored at setup (`on-chain-custody-setup.md`, section 2): all three, never from an answer.
seed = read_my_seed()                 # your own function: the 32 bytes from your secret storage
account = "<your wallet contract's account>"
tee_key_hash = bytes.fromhex("<the enclave's key hash you checked at setup, 64 hex>")
key = agent_key(seed)
RECORDS = os.path.expanduser("~/.agent/wallet-contract-signed")   # kept across restarts
os.makedirs(RECORDS, mode=0o700, exist_ok=True)

def call(method, path, body=""):      # one signed request; a refusal raises with its status and `error`
    headers = signed_headers(key, account, method, path, body)
    if body:
        headers["content-type"] = "application/json"
    r = requests.request(method, BASE + path, data=body.encode() if body else None, headers=headers, timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    return r.json()

op = {"kind": "transfer", "to": "bob.near", "amount": "1000000000000000000000000"}   # bob.testnet on testnet
body = json.dumps({"id": "pay-1", "op": op})
state = call("POST", PATH, body)
assert state.get("id") == "pay-1", "not the answer for this operation"

if state["status"] == "pending_approval":
    print("waits for the approvers:", state["approval_id"])   # tell the owner; ask again under the same id later
elif state["status"] == "awaiting_signature":
    m = state["message"]
    a = m["promise"]["action"]
    assert tee_half_ok(m, state["tee_half"], tee_key_hash), "not the enclave's half"
    assert is_fresh(m), "the request is not fresh"
    assert (m["chain_id"] == NETWORK and m["signer_id"] == account
            and m["promise"]["receiver_id"] == op["to"] != account
            and a == {"action": "transfer", "amount": op["amount"]}), "not the operation asked for"
    assert sign_once(RECORDS, account, "pay-1", m), "another request was already signed under this id"
    relay_path = f"{PATH}/pay-1/relay"
    state = call("POST", relay_path, json.dumps({"agent_half": agent_half(key, m)}))

# Later, or after `relayed`: the same id, until `success`, `failed` or `closed`.
state = call("GET", f"{PATH}/pay-1")
```

## Setup without the SDK or the CLI

The steps and every check are in `on-chain-custody-setup.md`, sections 1 and 2;
these are their helpers. The one-time key is X-Wing: a 32-byte secret, a
1216-byte public key you send in base64, and its SHA3-256 in hex as the
link's `to`.

```python
# sample
# --- setup: the one-time key, and opening what the owner left -----------------
def one_time_key(secret=None):    # X-Wing: keep `secret` (32 bytes) in memory, send `public`
    secret = secret or os.urandom(32)
    expanded = hashlib.shake_256(secret).digest(96)
    kem = mlkem.MLKEM768PrivateKey.from_seed_bytes(expanded[:64])
    x = X25519PrivateKey.from_private_bytes(expanded[64:])
    public = kem.public_key().public_bytes_raw() + x.public_key().public_bytes(*RAW)   # 1216 bytes
    return secret, b64(public), hashlib.sha3_256(public).hexdigest()   # the link's `to` is the last

def open_sealed(secret, sealed_base64, wallet_id):
    sealed = unb64(sealed_base64, 1233)
    assert sealed[0] == 4, "not a sealed owner's signature"
    expanded = hashlib.shake_256(secret).digest(96)
    kem = mlkem.MLKEM768PrivateKey.from_seed_bytes(expanded[:64])
    x = X25519PrivateKey.from_private_bytes(expanded[64:])
    ct_kem, ct_x, box = sealed[1:1089], sealed[1089:1121], sealed[1121:]
    shared = hashlib.sha3_256(
        kem.decapsulate(ct_kem) + x.exchange(X25519PublicKey.from_public_bytes(ct_x))
        + ct_x + x.public_key().public_bytes(*RAW) + b"\\.//^\\").digest()
    key = HKDF(hashes.SHA256(), 32, salt=None,
               info=b"outlayer-custody-agent-seal-v1:" + wallet_id.encode()).derive(shared)
    aad = b"\x04" + f"outlayer:wallet-contract:agent-key:{wallet_id}".encode()
    opened = AESGCM(key).decrypt(bytes(12), box, aad)
    return opened[:64], opened[64:]       # the owner's signature, the key that made it

def agent_key_message(owner, wallet_id):
    return ("This signature is the key of your OutLayer agent. Sign it only on app.outlayer.ai, "
            f"when you set up or recover an agent.\nOwner: {owner}\nWallet: {wallet_id}")

def nep413_ok(signer, signature, owner, wallet_id):   # NEP-413, as the coordinator verifies it
    nonce = b"outlayer/agent-key/v2/nonce" + bytes(5)
    payload = ((2**31 + 413).to_bytes(4, "little") + bstr(agent_key_message(owner, wallet_id))
               + nonce + bstr("outlayer-agent-key") + b"\x00")          # callbackUrl: None
    try:
        Ed25519PublicKey.from_public_bytes(signer).verify(signature, hashlib.sha256(payload).digest())
        return True
    except InvalidSignature:
        return False

def agent_seed(signature, owner, wallet_id):          # the seed, as the owner's page derives it
    return hmac.new(b"outlayer/agent-key/v2",
                    signature + agent_key_message(owner, wallet_id).encode(), hashlib.sha256).digest()

def tee_statement(dao, scope, wallet_id, tee_key_hash_hex):   # the text the keystore signed
    return "\n".join(["OUTLAYER_WALLET_CONTRACT_TEE_KEY/V2", f"dao:{dao}", f"scope:{scope}",
                      f"wallet:{wallet_id}", "standard:wallet-two-key-ml-dsa-65",
                      "root:ckd-bls12-381:0", f"tee_hash:{tee_key_hash_hex}"]).encode()
```

| Helper | Step of `on-chain-custody-setup.md`, section 2 |
|---|---|
| `one_time_key()` | section 1: send the public key, build the link with `to`; keep the secret in memory |
| `open_sealed(secret, sealed_agent_key, wallet_id)` | step 2: the owner's signature and the Ed25519 key that made it. It throws on a seal for another wallet or another key |
| `nep413_ok(signer, signature, owner, wallet_id)` | step 3 |
| `agent_seed(signature, owner, wallet_id)`, then `agent_key(seed)` | step 5: `b64(public_key(key))` equals `agent_public_key` |
| `tee_statement(dao, scope, wallet_id, tee_key_hash)` | "Check the enclave's key": the text `tee_key_signature` signs, verified with `Ed25519PublicKey` of `keystore_public_key` |
| `zero_s_account(key_hash(public_key(key)), tee_key_hash)` | step 7, for a `0s` account |
| `is_full_access_key(owner, "ed25519:" + b58(signer))` (below) | step 4, `signer` the 32 bytes `open_sealed` returned |
| `unb58(keystore_public_key[len("ed25519:"):])` (below) | "Check the enclave's key", 3: the 32 bytes of the keystore's key |
| `view(DAO, "is_keystore_approved", {"public_key": keystore_public_key})` (below) | "Check the enclave's key", 4 |
| `view(account_id, "w_public_key", {})` (below) | step 8: the pair of key hashes, 128 hex |

The sealed bytes are the byte `4`, the X-Wing ciphertext (1120 bytes: 1088 of
ML-KEM-768, then the 32-byte X25519 share) and the AES-256-GCM box (112
bytes). The X-Wing shared secret is
`SHA3-256(ML-KEM secret ‖ X25519 secret ‖ X25519 share ‖ your X25519 public key ‖ label)`,
where the label is the six ASCII bytes `\.//^\`;
the AES key is HKDF-SHA256 of it with no salt and the info
`outlayer-custody-agent-seal-v1:` followed by the wallet id; the nonce is
twelve zero bytes; the additional data is the byte `4` followed by
`outlayer:wallet-contract:agent-key:<wallet_id>`.

Keep the one-time secret until your seed is stored and read back and
`POST /wallet/v1/contract/setup/collected` (with your `wk_`) has answered;
then drop it. Until that answer the sealed key is still at the API, and only
this secret opens it.

### Reading the chain

Keys and code hashes on NEAR are base58; your own checks read the chain
through a NEAR RPC, never through the API.

```python
# sample
# --- base58 ----------------------------------------------------------------------
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(data):                    # NEAR's base58 of bytes: keys, code hashes
    n, out = int.from_bytes(data, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out
def unb58(text):                  # its inverse; throws on a character outside the alphabet
    n = 0
    for c in text:
        n = n * 58 + B58.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\0" * (len(text) - len(text.lstrip("1"))) + raw
```

```python
import json, requests
RPC = {"mainnet": "https://rpc.mainnet.fastnear.com", "testnet": "https://rpc.testnet.fastnear.com"}[NETWORK]
DAO = {"mainnet": "dao.outlayer.near", "testnet": "dao.outlayer.testnet"}[NETWORK]
def rpc_query(params):            # one `query`, at a final block
    r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "query",
                                 "params": {**params, "finality": "final"}}, timeout=30).json()
    if "error" in r or "error" in r.get("result", {}):
        raise RuntimeError(r.get("error") or r["result"]["error"])
    return r["result"]
def view(account, method, args):  # a contract's view method, its JSON answer
    res = rpc_query({"request_type": "call_function", "account_id": account, "method_name": method,
                     "args_base64": b64(json.dumps(args).encode())})
    return json.loads(bytes(res["result"]))
def is_full_access_key(account, public_key):   # public_key: "ed25519:<base58>"
    try:
        r = rpc_query({"request_type": "view_access_key", "account_id": account, "public_key": public_key})
    except RuntimeError:
        return False              # no such key (or the RPC refused): not the owner's key
    return r["permission"] == "FullAccess"
```

A failed RPC read is a failed check: stop and try again later, never go on
without it.

### The `0s` address

```python
# sample
# --- the 0s address ------------------------------------------------------------
def keccak256(data):              # the original Keccak-256, not hashlib.sha3_256
    RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
          0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
          0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
          0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
          0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
          0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
    ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56],
           [27, 20, 39, 8, 14]]
    M = (1 << 64) - 1
    rol = lambda v, n: ((v << n) | (v >> (64 - n))) & M if n else v
    data = bytearray(data) + b"\x01" + bytes(-(len(data) + 1) % 136)
    data[-1] |= 0x80
    A = [[0] * 5 for _ in range(5)]
    for off in range(0, len(data), 136):
        for i in range(17):
            A[i % 5][i // 5] ^= int.from_bytes(data[off + 8 * i: off + 8 * i + 8], "little")
        for rc in RC:
            C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]
            D = [C[(x - 1) % 5] ^ rol(C[(x + 1) % 5], 1) for x in range(5)]
            A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
            B = [[0] * 5 for _ in range(5)]
            for x in range(5):
                for y in range(5):
                    B[y][(2 * x + 3 * y) % 5] = rol(A[x][y], ROT[x][y])
            A = [[B[x][y] ^ (~B[(x + 1) % 5][y] & M & B[(x + 2) % 5][y]) for y in range(5)]
                 for x in range(5)]
            A[0][0] ^= rc
    return b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4))

def zero_s_account(agent_hash, tee_hash, build=BUILD):   # the two key hashes, 32 bytes each
    assert agent_hash != tee_hash
    state = (b"\x01" + bytes(4) + agent_hash + tee_hash + (3600).to_bytes(4, "little")
             + bytes(8) + bytes(12))                                     # 93 bytes
    state_init = b"\x00\x00" + build + (1).to_bytes(4, "little") + bytes(4) + bstr(state)
    return "0s" + keccak256(state_init)[12:].hex()
```

`BUILD` is the code hash of the published wallet contract build. An account at
this address was created as a fresh wallet contract of exactly this pair on
exactly this build.
